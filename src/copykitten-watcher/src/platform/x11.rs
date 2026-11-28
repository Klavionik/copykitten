/// X11 backend for copykitten-watcher.
///
/// On construction, connects to the X Server and sets up a dummy GUI window.
/// On ``setup``, subscribes this window to the clipboard change notifications.
/// On ``next_event`` blocks, waiting for a notification.
///
/// **Note**: out of the three available X11 selections (clipboard, primary, secondary)
/// it only listens to the clipboard selection, which is your Ctrl+C.
use crate::{Event as OutEvent, platform::Listener};
use log::debug;
use std::fmt::{Debug, Formatter};
use x11rb::connection::Connection;
use x11rb::protocol::xfixes::{ConnectionExt as _, SelectionEventMask};
use x11rb::protocol::xproto::{Atom, ConnectionExt as _, CreateWindowAux, WindowClass};
use x11rb::protocol::{Event, xfixes};
use x11rb::{COPY_DEPTH_FROM_PARENT, connect};

use x11rb::rust_connection::RustConnection;

pub struct X11 {
    conn: RustConnection,
    window_id: u32,
}

impl Listener for X11 {
    fn next_event(&mut self) -> Option<OutEvent> {
        loop {
            let event = self.conn.wait_for_event().ok()?;

            match event {
                Event::XfixesSelectionNotify(event) => {
                    debug!(
                        "Received SelectionNotify: {:?} {:?}",
                        event.timestamp, event.selection_timestamp
                    );
                    return Some(OutEvent::change());
                }
                // Skip unexpected events: returning None would end the listening loop,
                // and there is no event kind worth crashing the watcher thread for.
                _ => debug!("Ignoring unexpected event: {event:?}"),
            }
        }
    }
}

impl X11 {
    pub fn new() -> Result<Self, anyhow::Error> {
        let (conn, screen_num) = connect(None)?;
        let screen = conn
            .setup()
            .roots
            .get(screen_num)
            .ok_or_else(|| anyhow::Error::msg("Could not get the screen."))?;
        let win_id = conn.generate_id()?;
        conn.create_window(
            COPY_DEPTH_FROM_PARENT,
            win_id,
            screen.root,
            0,
            0,
            1,
            1,
            0,
            WindowClass::INPUT_OUTPUT,
            screen.root_visual,
            &CreateWindowAux::new(),
        )?
        .check()?;

        conn.xfixes_query_version(5, 0)?.reply()?;

        debug!("Acquired X11 connection and created a dummy window");

        Ok(Self {
            window_id: win_id,
            conn,
        })
    }

    pub fn setup(&mut self) -> Result<(), anyhow::Error> {
        debug!("Set up the clipboard selection listener");

        let clipboard = self.get_clipboard_atom()?;

        xfixes::select_selection_input(
            &self.conn,
            self.window_id,
            clipboard,
            SelectionEventMask::SET_SELECTION_OWNER
                | SelectionEventMask::SELECTION_WINDOW_DESTROY
                | SelectionEventMask::SELECTION_CLIENT_CLOSE,
        )?;

        self.conn.flush()?;

        debug!("Listener setup complete.");

        Ok(())
    }

    fn get_clipboard_atom(&self) -> Result<Atom, anyhow::Error> {
        Ok(self.conn.intern_atom(false, b"CLIPBOARD")?.reply()?.atom)
    }
}

impl Debug for X11 {
    fn fmt(&self, f: &mut Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "X11 {{ conn: RustConnection {{ .. }}, window_id: {} }}",
            self.window_id
        )
    }
}

// I guess it's not strictly necessary to have Drop implemented
// when the watcher lives until the Python process exits, where
// it gets dropped anyway.
// Still, let's have it.
impl Drop for X11 {
    fn drop(&mut self) {
        let _ = self.conn.destroy_window(self.window_id);
        let _ = self.conn.flush();
    }
}
