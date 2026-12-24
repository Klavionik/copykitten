import logging
import os
import subprocess
import sys
from time import monotonic, sleep
from typing import Callable, Optional, TypeVar

logger = logging.getLogger(__name__)

WAIT_TIMEOUT = 3.0
WAIT_POLL_INTERVAL = 0.05
EVENT_SETTLE_TIME = 0.25

T = TypeVar("T")


def is_wayland() -> bool:
    return bool(os.getenv("WAYLAND_DISPLAY", default=False))


def is_windows() -> bool:
    return sys.platform == "win32"


def wait_for_events(events: list, expected_len: int) -> None:
    deadline = monotonic() + WAIT_TIMEOUT

    while len(events) < expected_len and monotonic() < deadline:
        sleep(WAIT_POLL_INTERVAL)

    sleep(EVENT_SETTLE_TIME)


def wait_for_value(
    read: Callable[[], T], expected: T, timeout: float = WAIT_TIMEOUT
) -> Optional[T]:
    """
    Waits until read() returns the expected value, as it may take a bit for the OS to
    finish a clipboard operation.

    A subprocess error is considered "clipboard not ready yet".
    """
    deadline = monotonic() + timeout
    value: Optional[T] = None
    last_exc: Optional[Exception] = None

    while True:
        try:
            value = read()
        except subprocess.CalledProcessError as exc:
            last_exc = exc
            pass
        else:
            if value == expected:
                break

        if monotonic() >= deadline:
            if last_exc:
                logger.error(
                    "There was an error while waiting for the value, "
                    "it might be the reason for the operation to time out",
                    exc_info=last_exc,
                )

            break

        sleep(WAIT_POLL_INTERVAL)

    return value


def wait_for_error(read: Callable[[], T], timeout: float = WAIT_TIMEOUT) -> None:
    """Waits until read() fails, e.g. when the clipboard is empty."""
    deadline = monotonic() + timeout

    while monotonic() < deadline:
        try:
            read()
        except subprocess.CalledProcessError:
            break

        sleep(WAIT_POLL_INTERVAL)
