import os
from time import sleep
from typing import Iterator

import pytest
from PIL import Image

from tests.clipboard import (
    Clipboard,
    ReadClipboard,
    ReadClipboardFileList,
    ReadClipboardImage,
    WriteClipboard,
    WriteClipboardFileList,
    WriteClipboardImage,
)

DEFAULT_ITERATIONS = 10
DEFAULT_SLEEP_TIME = 0.25 + 0.05  # The polling time for the macOS event listener plus a leeway.

# Why sleep in tests?
# It may take a bit for the OS to finish the clipboard operation,
# so there have to be a short delay before asserting the result.
# Otherwise, tests may randomly fail.

try:
    ITERATIONS = int(os.getenv("COPYKITTEN_TEST_ITERATIONS", DEFAULT_ITERATIONS))
except Exception:
    ITERATIONS = DEFAULT_ITERATIONS

try:
    SLEEP_TIME = float(os.getenv("COPYKITTEN_TEST_SLEEP_TIME", DEFAULT_SLEEP_TIME))
except Exception:
    SLEEP_TIME = DEFAULT_SLEEP_TIME


@pytest.fixture(scope="session")
def test_image() -> Image.Image:
    return Image.new(mode="RGBA", size=(10, 10), color="red")


@pytest.fixture(scope="session")
def clipboard() -> Clipboard:
    return Clipboard()


@pytest.fixture(scope="session")
def read_clipboard(clipboard) -> ReadClipboard:
    return clipboard.read


@pytest.fixture(scope="session")
def write_clipboard(clipboard) -> WriteClipboard:
    return clipboard.write


@pytest.fixture(scope="session")
def read_clipboard_image(clipboard) -> ReadClipboardImage:
    return clipboard.read_image


@pytest.fixture(scope="session")
def write_clipboard_image(clipboard) -> WriteClipboardImage:
    return clipboard.write_image


@pytest.fixture(scope="session")
def read_clipboard_file_list(clipboard) -> ReadClipboardFileList:
    return clipboard.read_file_list


@pytest.fixture(scope="session")
def write_clipboard_file_list(clipboard) -> WriteClipboardFileList:
    return clipboard.write_file_list


@pytest.fixture(autouse=True)
def clear_clipboard(clipboard) -> Iterator[None]:
    yield

    clipboard.write("")
    sleep(SLEEP_TIME)


@pytest.fixture(autouse=True)
def clear_listen() -> Iterator[None]:
    yield

    import copykitten

    copykitten.clear_listen()
