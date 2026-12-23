pub mod event;
mod platform;

use event::Event;
use log::{debug, error};
pub use platform::Platform;
use std::thread;

pub struct Watcher {
    callback: Box<dyn FnMut(&Event) + Send + 'static>,
    platform: Platform,
}

// TODO: Potential option: ignore operations made by this process.
// TODO: Potential option: deduplicate by the sequence ID.
impl Watcher {
    pub fn new(callback: impl FnMut(&Event) + Send + 'static, platform: Platform) -> Self {
        Self {
            callback: Box::new(callback),
            platform,
        }
    }

    pub fn run(&mut self) -> Result<(), anyhow::Error> {
        self.platform.setup()?;

        debug!("Run clipboard watcher using {:?}", self.platform);

        while let Some(event) = self.platform.next_event()? {
            (self.callback)(&event)
        }

        debug!("Stop clipboard watcher");

        Ok(())
    }

    pub fn spawn(mut self) -> Result<(), anyhow::Error> {
        let _ = thread::Builder::new()
            .name("copykitten-watcher".to_string())
            .spawn(move || {
                if let Err(error) = self.run() {
                    error!("The clipboard watcher stopped with an error: {error}");
                }
            })?;

        Ok(())
    }
}

pub fn spawn(cb: impl FnMut(&Event) + Send + 'static) -> Result<(), anyhow::Error> {
    let platform = Platform::new()?;
    let watcher = Watcher::new(cb, platform);

    watcher.spawn()
}
