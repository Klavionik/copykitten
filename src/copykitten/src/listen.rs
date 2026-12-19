use crate::raise_exc;
use chrono::{DateTime, Utc};
use copykitten_watcher::event::{Event, EventKind};
use indexmap::IndexMap;
use log::{debug, error};
use pyo3::{Py, PyAny, PyErr, PyResult, Python, pyclass, pyfunction, pymethods};
use std::sync::{Mutex, MutexGuard, OnceLock};
use uuid::Uuid;

static CALLBACKS: OnceLock<Mutex<IndexMap<Uuid, Py<PyAny>>>> = OnceLock::new();
static WATCHER_RUNNING: OnceLock<bool> = OnceLock::new();

#[pyclass]
pub struct ClipboardEvent {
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
pub struct ListenHandle {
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

fn initialize_callbacks() -> Mutex<IndexMap<Uuid, Py<PyAny>>> {
    Mutex::new(IndexMap::new())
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

#[pyfunction]
pub fn listen(callback: Py<PyAny>) -> PyResult<ListenHandle> {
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
pub fn clear_listen() -> PyResult<()> {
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
