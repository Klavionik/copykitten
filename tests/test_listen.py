import sys
from time import sleep

import pytest

import copykitten
from copykitten import ClipboardEvent
from tests.clipboard import (
    WriteClipboard,
    is_wayland,
)
from tests.conftest import ITERATIONS


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(is_wayland(), reason="No support for clipboard listening on Wayland")
def test_listen_registers_function(write_clipboard: WriteClipboard):
    events = []

    def cb(event: ClipboardEvent) -> None:
        try:
            events.append(event)
        except Exception as e:
            events.append(e)

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 3 if sys.platform == "win32" else 1

    copykitten.listen(cb)
    sleep(0.3)

    write_clipboard("text")
    sleep(0.3)

    assert all(isinstance(event, ClipboardEvent) for event in events)
    assert len(events) == expected_len


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(is_wayland(), reason="No support for clipboard listening on Wayland")
def test_listen_registers_method(write_clipboard: WriteClipboard):
    class Listener:
        def __init__(self) -> None:
            self.events: list[ClipboardEvent] = []

        def on_change(self, event: ClipboardEvent) -> None:
            self.events.append(event)

    listener = Listener()

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 3 if sys.platform == "win32" else 1

    copykitten.listen(listener.on_change)
    sleep(0.3)

    write_clipboard("text")
    sleep(0.3)

    assert len(listener.events) == expected_len
    assert all(isinstance(event, ClipboardEvent) for event in listener.events)


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(is_wayland(), reason="No support for clipboard listening on Wayland")
@pytest.mark.xfail(reason="This test emits a warning about an unraisable exception.")
def test_callback_error_emits_unraisable_exc(write_clipboard: WriteClipboard):
    def cb(event: ClipboardEvent) -> None:
        raise Exception("boom")

    copykitten.listen(cb)
    sleep(0.3)

    write_clipboard("text")
    sleep(0.3)


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(is_wayland(), reason="No support for clipboard listening on Wayland")
def test_listen_handle_unregisters_callback(write_clipboard: WriteClipboard):
    events = []

    def cb(event: ClipboardEvent) -> None:
        events.append(event)

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 3 if sys.platform == "win32" else 1

    handle = copykitten.listen(cb)
    sleep(0.3)

    write_clipboard("text")
    sleep(0.3)

    assert len(events) == expected_len
    cancelled = handle.cancel()

    assert cancelled

    write_clipboard("text")
    sleep(0.3)

    assert len(events) == expected_len  # No new event after cancelling.


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(is_wayland(), reason="No support for clipboard listening on Wayland")
def test_listen_handle_double_cancelling_returns_false(write_clipboard: WriteClipboard):
    def cb(event: ClipboardEvent) -> None:
        pass

    handle = copykitten.listen(cb)

    assert handle.cancel()
    assert not handle.cancel()


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(is_wayland(), reason="No support for clipboard listening on Wayland")
def test_listen_handle_inactive_if_unregistered(write_clipboard: WriteClipboard):
    def cb(event: ClipboardEvent) -> None:
        pass

    handle = copykitten.listen(cb)

    assert handle.is_active

    handle.cancel()

    assert not handle.is_active
