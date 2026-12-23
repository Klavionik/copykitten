import sys
from time import monotonic, sleep

import pytest

import copykitten
from copykitten import ClipboardEvent
from tests.clipboard import (
    WriteClipboard,
)
from tests.conftest import ITERATIONS, SLEEP_TIME

EVENT_TIMEOUT = 3.0
EVENT_SETTLE_TIME = 0.25
POLL_INTERVAL = 0.05


def wait_for_events(events: list, expected_len: int) -> None:
    deadline = monotonic() + EVENT_TIMEOUT

    while len(events) < expected_len and monotonic() < deadline:
        sleep(POLL_INTERVAL)

    sleep(EVENT_SETTLE_TIME)


@pytest.mark.repeat(ITERATIONS)
def test_registers_function(write_clipboard: WriteClipboard):
    events = []

    def cb(event: ClipboardEvent) -> None:
        events.append(event)

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 3 if sys.platform == "win32" else 1

    handle = copykitten.listen(cb)
    sleep(SLEEP_TIME)

    write_clipboard("text")
    wait_for_events(events, expected_len)

    assert len(events) == expected_len

    handle.cancel()


@pytest.mark.repeat(ITERATIONS)
def test_registers_multiple_callbacks(write_clipboard: WriteClipboard):
    events = []

    def cb(event: ClipboardEvent) -> None:
        events.append("cb")

    def cb_1(event: ClipboardEvent) -> None:
        events.append("cb_1")

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 6 if sys.platform == "win32" else 2

    handle = copykitten.listen(cb)
    handle_1 = copykitten.listen(cb_1)
    sleep(SLEEP_TIME)

    write_clipboard("text")
    wait_for_events(events, expected_len)

    assert len(events) == expected_len
    assert events.count("cb") == expected_len / 2
    assert events.count("cb_1") == expected_len / 2

    handle.cancel()
    handle_1.cancel()


@pytest.mark.repeat(ITERATIONS)
def test_callbacks_called_in_registration_order(write_clipboard: WriteClipboard):
    events = []

    def cb(event: ClipboardEvent) -> None:
        events.append("cb")

    def cb_1(event: ClipboardEvent) -> None:
        events.append("cb_1")

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 6 if sys.platform == "win32" else 2
    expected_events = (
        ["cb", "cb_1", "cb", "cb_1", "cb", "cb_1"] if sys.platform == "win32" else ["cb", "cb_1"]
    )

    handle = copykitten.listen(cb)
    handle_1 = copykitten.listen(cb_1)
    sleep(SLEEP_TIME)

    write_clipboard("text")
    wait_for_events(events, expected_len)

    assert len(events) == expected_len
    assert events == expected_events

    handle.cancel()
    handle_1.cancel()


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

    handle = copykitten.listen(listener.on_change)
    sleep(SLEEP_TIME)

    write_clipboard("text")
    wait_for_events(listener.events, expected_len)

    assert len(listener.events) == expected_len

    handle.cancel()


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
    expected_exc = ValueError("boom")

    def cb(event: ClipboardEvent) -> None:
        raise expected_exc

    handle = copykitten.listen(cb)
    sleep(SLEEP_TIME)

    write_clipboard("text")
    wait_for_events(unraisables, expected_len)

    assert len(unraisables) == expected_len
    assert all([unrsbl.exc_value is expected_exc for unrsbl in unraisables])

    handle.cancel()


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
    wait_for_events(events, expected_len)

    cancelled = handle.cancel()

    assert cancelled
    assert len(events) == expected_len

    write_clipboard("text")
    wait_for_events(events, expected_len)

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
