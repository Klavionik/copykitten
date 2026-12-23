use crate::event::Event;
use crate::platform::Listener;
use log::debug;
use std::fmt::{Debug, Formatter};
use wl_clipboard_rs::paste::Seat;
use wl_clipboard_rs::watch::{ClipboardEvent, ClipboardType, Watcher};

pub struct Wayland {
    wl_watcher: Watcher,
}

impl Wayland {
    pub fn new() -> Result<Self, anyhow::Error> {
        let watcher = Watcher::new(ClipboardType::Regular, Seat::Unspecified)?;

        Ok(Self {
            wl_watcher: watcher,
        })
    }

    pub fn setup(&mut self) -> Result<(), anyhow::Error> {
        // The first call reports the current selection state, skip it.
        let _ = self.wl_watcher.next_event()?;

        Ok(())
    }
}

impl Listener for Wayland {
    fn next_event(&mut self) -> Result<Option<Event>, anyhow::Error> {
        loop {
            // Propagate compositor/protocol errors instead of silently
            // ending the event loop; `Ok(None)` means the watcher was
            // canceled, so stop gracefully.
            let Some(event) = self.wl_watcher.next_event()? else {
                return Ok(None);
            };

            match event {
                ClipboardEvent::Changed { .. } => return Ok(Some(Event::change())),
                _ => debug!("Ignoring unexpected event."),
            }
        }
    }
}

impl Debug for Wayland {
    fn fmt(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        write!(f, "Wayland {{ wl_watcher: Watcher {{ .. }} }}",)
    }
}
