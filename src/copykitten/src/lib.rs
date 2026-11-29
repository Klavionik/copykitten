mod logging;

extern crate core;

#[cfg(target_os = "linux")]
use arboard::SetExtLinux;
use chrono::{DateTime, Utc};
use copykitten_watcher::event::{Event, EventKind};
#[cfg(target_os = "linux")]
use daemonize::{Daemonize, Outcome};
use indexmap::IndexMap;
use log::{debug, error};
use pyo3::create_exception;
use pyo3::prelude::*;
use std::borrow::Cow;
#[cfg(target_os = "linux")]
use std::fs::File;
use std::sync::{LazyLock, Mutex, MutexGuard, OnceLock};
use uuid::Uuid;

create_exception!(copykitten, CopykittenError, pyo3::exceptions::PyException);

static CLIPBOARD: LazyLock<Option<Mutex<arboard::Clipboard>>> = LazyLock::new(initialize_clipboard);
static CALLBACKS: OnceLock<Mutex<IndexMap<Uuid, Py<PyAny>>>> = OnceLock::new();

static WATCHER_RUNNING: OnceLock<bool> = OnceLock::new();

#[pyclass]
struct ClipboardEvent {
    timestamp: DateTime<Utc>,
}

#[pymethods]
impl ClipboardEvent {
    #[getter]
    fn timestamp(&self) -> DateTime<Utc> {
        self.timestamp
    }

    fn __repr__(&self) -> String {
        format!("ClipboardEvent(timestamp={})", self.timestamp.to_rfc3339())
    }
}

fn remove_callback(callback_id: Uuid) -> Option<Py<PyAny>> {
    let removed = match get_callbacks() {
        Ok(mut callbacks) => callbacks.shift_remove(&callback_id),
        Err(_) => None,
    };

    debug!(
        "Removed callback {}, success = {}",
        callback_id,
        removed.is_some()
    );

    removed
}

#[pyclass]
struct ListenHandle {
    callback_id: Option<Uuid>,
}

#[pymethods]
impl ListenHandle {
    #[getter]
    fn is_active(&self) -> bool {
        self.callback_id.is_some()
    }

    fn cancel(&mut self) -> bool {
        match self.callback_id.take() {
            Some(callback_id) => remove_callback(callback_id).is_some(),
            None => false,
        }
    }
}

impl From<&Event> for ClipboardEvent {
    fn from(value: &Event) -> Self {
        match value.kind {
            EventKind::Changed => Self {
                timestamp: value.timestamp,
            },
        }
    }
}

fn run_callback(py: Python, callback: &(Uuid, Py<PyAny>), event: &Event) {
    let (id, func) = callback;

    debug!("Firing callback {}.", id);

    match func.call1(py, (ClipboardEvent::from(event),)) {
        Ok(_) => debug!("Callback complete."),
        Err(e) => {
            error!("Callback error: {:?}.", e);
            e.write_unraisable(py, None);
        }
    }
}

fn initialize_clipboard() -> Option<Mutex<arboard::Clipboard>> {
    let maybe_clipboard = arboard::Clipboard::new().ok();
    maybe_clipboard.map(Mutex::new)
}

fn initialize_callbacks() -> Mutex<IndexMap<Uuid, Py<PyAny>>> {
    Mutex::new(IndexMap::new())
}

fn raise_exc(text: &'static str) -> PyErr {
    CopykittenError::new_err(text)
}

fn to_exc<E: ToString>(err: E) -> PyErr {
    CopykittenError::new_err(err.to_string())
}

fn get_clipboard() -> Result<MutexGuard<'static, arboard::Clipboard>, PyErr> {
    let mutex = CLIPBOARD
        .as_ref()
        .ok_or(raise_exc("Clipboard was never initialized."))?;

    mutex
        .lock()
        .map_err(|_| raise_exc("Cannot acquire a lock on the clipboard, the lock is poisoned."))
}

fn get_callbacks() -> Result<MutexGuard<'static, IndexMap<Uuid, Py<PyAny>>>, PyErr> {
    CALLBACKS
        .get_or_init(initialize_callbacks)
        .lock()
        .map_err(|_| raise_exc("Cannot acquire a lock on callbacks, the lock is poisoned."))
}

fn ensure_watcher_running() -> bool {
    *WATCHER_RUNNING.get_or_init(start_watcher)
}

#[cfg(target_os = "linux")]
fn with_daemon<F: FnOnce()>(func: F) -> PyResult<()> {
    let stderr = File::create("/tmp/copykitten-daemon").map_err(|e| to_exc(e.to_string()))?;
    let daemon = Daemonize::new().stderr(stderr);

    match daemon.execute() {
        Outcome::Child(Ok(_)) => {
            func();
            Ok(())
        }
        Outcome::Parent(Err(e)) => Err(to_exc(e.to_string())),
        Outcome::Child(Err(e)) => Err(to_exc(e.to_string())),
        Outcome::Parent(Ok(_)) => Ok(()),
    }
}

#[pyfunction]
fn copy(content: &str) -> PyResult<()> {
    let mut cb = get_clipboard()?;

    cb.set_text(content).map_err(to_exc)?;
    Ok(())
}

#[cfg(target_os = "linux")]
#[pyfunction]
fn copy_wait(content: &str) -> PyResult<()> {
    with_daemon(|| {
        let mut cb = arboard::Clipboard::new().unwrap();
        cb.set().wait().text(content).unwrap();
    })?;

    Ok(())
}

#[cfg(not(target_os = "linux"))]
#[pyfunction]
fn copy_wait(content: &str) -> PyResult<()> {
    copy(content)
}

#[pyfunction]
fn copy_image(content: Cow<[u8]>, width: usize, height: usize) -> PyResult<()> {
    let mut cb = get_clipboard()?;
    let image = arboard::ImageData {
        bytes: content,
        width,
        height,
    };

    cb.set_image(image).map_err(to_exc)?;
    Ok(())
}

#[cfg(target_os = "linux")]
#[pyfunction]
fn copy_image_wait(content: Cow<[u8]>, width: usize, height: usize) -> PyResult<()> {
    let image = arboard::ImageData {
        bytes: content,
        width,
        height,
    };

    with_daemon(|| {
        let mut cb = arboard::Clipboard::new().unwrap();
        cb.set().wait().image(image).unwrap();
    })?;

    Ok(())
}

#[cfg(not(target_os = "linux"))]
#[pyfunction]
fn copy_image_wait(content: Cow<[u8]>, width: usize, height: usize) -> PyResult<()> {
    copy_image(content, width, height)
}

#[pyfunction]
fn copy_file_list(file_list: Vec<std::path::PathBuf>) -> PyResult<()> {
    let mut cb = get_clipboard()?;

    cb.set().file_list(&file_list).map_err(to_exc)
}

#[cfg(not(target_os = "linux"))]
#[pyfunction]
fn copy_file_list_wait(file_list: Vec<std::path::PathBuf>) -> PyResult<()> {
    copy_file_list(file_list)
}

#[cfg(target_os = "linux")]
#[pyfunction]
fn copy_file_list_wait(file_list: Vec<std::path::PathBuf>) -> PyResult<()> {
    with_daemon(|| {
        let mut cb = arboard::Clipboard::new().unwrap();
        cb.set().wait().file_list(&file_list).unwrap();
    })?;

    Ok(())
}

#[pyfunction]
fn paste() -> PyResult<String> {
    let mut cb = get_clipboard()?;
    let content = cb.get_text().map_err(to_exc)?;

    Ok(content)
}

#[pyfunction]
fn paste_image() -> PyResult<(Cow<'static, [u8]>, usize, usize)> {
    let mut cb = get_clipboard()?;
    let image = cb.get_image().map_err(to_exc)?;

    Ok((image.bytes, image.width, image.height))
}

#[pyfunction]
fn paste_file_list() -> PyResult<Vec<std::path::PathBuf>> {
    let mut cb = get_clipboard()?;
    let file_list = cb.get().file_list().map_err(to_exc)?;

    Ok(file_list)
}

#[pyfunction]
fn clear() -> PyResult<()> {
    let mut cb = get_clipboard()?;

    cb.clear().map_err(to_exc)
}

#[pyfunction]
fn listen(callback: Py<PyAny>) -> PyResult<ListenHandle> {
    if !ensure_watcher_running() {
        return Err(raise_exc("Couldn't spawn the clipboard watcher."));
    }

    let mut callbacks = get_callbacks()?;

    let id = Uuid::new_v4();
    callbacks.insert(id, callback);

    debug!("Added a new callback {}", id);

    Ok(ListenHandle {
        callback_id: Some(id),
    })
}

#[pyfunction]
fn clear_listen() -> PyResult<()> {
    let mut callbacks = get_callbacks()?;
    debug!("Removing {} callbacks.", callbacks.len());

    callbacks.clear();

    Ok(())
}

fn start_watcher() -> bool {
    let cb = |e: &Event| {
        debug!("Received event.");

        Python::try_attach(|py| {
            let callbacks = match get_callbacks() {
                Ok(guard) => {
                    if guard.is_empty() {
                        debug!("No callbacks registered, skip event.");
                        return;
                    }

                    guard
                        .iter()
                        .map(|(id, cb)| (*id, cb.clone_ref(py)))
                        .collect::<Vec<_>>()
                }
                Err(_) => {
                    error!("Callbacks lock is poisoned.");
                    return;
                }
            };

            callbacks.iter().for_each(|cb| run_callback(py, cb, e));
        });
    };

    copykitten_watcher::spawn(cb)
        .map_err(|e| error!("Couldn't spawn the clipboard watcher: {e}"))
        .is_ok()
}

#[pymodule]
fn _copykitten(module: &Bound<'_, PyModule>) -> PyResult<()> {
    logging::init();

    module.add("CopykittenError", module.py().get_type::<CopykittenError>())?;
    module.add_function(wrap_pyfunction!(copy, module)?)?;
    module.add_function(wrap_pyfunction!(copy_wait, module)?)?;
    module.add_function(wrap_pyfunction!(paste, module)?)?;
    module.add_function(wrap_pyfunction!(clear, module)?)?;
    module.add_function(wrap_pyfunction!(copy_image, module)?)?;
    module.add_function(wrap_pyfunction!(copy_image_wait, module)?)?;
    module.add_function(wrap_pyfunction!(copy_file_list, module)?)?;
    module.add_function(wrap_pyfunction!(copy_file_list_wait, module)?)?;
    module.add_function(wrap_pyfunction!(paste_image, module)?)?;
    module.add_function(wrap_pyfunction!(paste_file_list, module)?)?;
    module.add_function(wrap_pyfunction!(listen, module)?)?;
    module.add_function(wrap_pyfunction!(clear_listen, module)?)?;
    module.add_class::<ListenHandle>()?;
    module.add_class::<ClipboardEvent>()?;

    Ok(())
}
