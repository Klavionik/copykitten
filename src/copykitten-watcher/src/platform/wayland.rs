use crate::event::Event;
use crate::platform::Listener;

#[derive(Debug)]
pub struct Wayland {}

impl Wayland {
    pub(crate) fn new() -> Result<Self, anyhow::Error> {
        Ok(Self {})
    }
}

impl Listener for Wayland {
    fn next_event(&mut self) -> Option<Event> {
        None
    }
}
