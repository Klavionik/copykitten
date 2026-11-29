import sys
from time import sleep

import pytest

import copykitten
from copykitten import ClipboardEvent
from tests.clipboard import (
    WriteClipboard,
)
from tests.conftest import ITERATIONS, SLEEP_TIME


@pytest.mark.repeat(ITERATIONS)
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
    sleep(SLEEP_TIME)

    write_clipboard("text")
    sleep(SLEEP_TIME)

    assert all(isinstance(event, ClipboardEvent) for event in events)
    assert len(events) == expected_len


@pytest.mark.repeat(ITERATIONS)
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
    sleep(SLEEP_TIME)

    write_clipboard("text")
    sleep(SLEEP_TIME)

    assert len(listener.events) == expected_len
    assert all(isinstance(event, ClipboardEvent) for event in listener.events)


@pytest.mark.repeat(ITERATIONS)
def test_callback_error_issues_unraisable_exc(
    write_clipboard: WriteClipboard, monkeypatch: pytest.MonkeyPatch
):
    unraisables = []

    def record_unraisable(unrsbl: "sys.UnraisableHookArgs") -> None:
        unraisables.append(unrsbl)

    monkeypatch.setattr(sys, "unraisablehook", record_unraisable)

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 3 if sys.platform == "win32" else 1

    def cb(event: ClipboardEvent) -> None:
        raise ValueError("boom")

    copykitten.listen(cb)
    sleep(SLEEP_TIME)

    write_clipboard("text")
    sleep(SLEEP_TIME)

    assert len(unraisables) == expected_len
    unraisable = unraisables.pop()

    assert unraisable.exc_type is ValueError
    assert str(unraisable.exc_value) == "boom"


@pytest.mark.repeat(ITERATIONS)
def test_listen_handle_unregisters_callback(write_clipboard: WriteClipboard):
    events = []

    def cb(event: ClipboardEvent) -> None:
        events.append(event)

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 3 if sys.platform == "win32" else 1

    handle = copykitten.listen(cb)
    sleep(SLEEP_TIME)

    write_clipboard("text")
    sleep(SLEEP_TIME)
    cancelled = handle.cancel()

    assert cancelled
    assert len(events) == expected_len

    write_clipboard("text")
    sleep(SLEEP_TIME)

    assert len(events) == expected_len  # No new event after cancelling.


@pytest.mark.repeat(ITERATIONS)
def test_listen_handle_double_cancelling_returns_false(write_clipboard: WriteClipboard):
    def cb(event: ClipboardEvent) -> None:
        pass

    handle = copykitten.listen(cb)

    assert handle.cancel()
    assert not handle.cancel()


@pytest.mark.repeat(ITERATIONS)
def test_listen_handle_inactive_if_unregistered(write_clipboard: WriteClipboard):
    def cb(event: ClipboardEvent) -> None:
        pass

    handle = copykitten.listen(cb)

    assert handle.is_active

    handle.cancel()

    assert not handle.is_active


@pytest.mark.repeat(ITERATIONS)
def test_clear_listen_removes_all_callbacks(write_clipboard: WriteClipboard):
    events = []

    def cb(event: ClipboardEvent) -> None:
        events.append(event)

    def cb_2(event: ClipboardEvent) -> None:
        events.append(event)

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 6 if sys.platform == "win32" else 2

    copykitten.listen(cb)
    copykitten.listen(cb_2)
    sleep(SLEEP_TIME)

    write_clipboard("text")
    sleep(SLEEP_TIME)

    copykitten.clear_listen()

    assert len(events) == expected_len

    write_clipboard("text")
    sleep(SLEEP_TIME)

    assert len(events) == expected_len  # No new events after clearing.
