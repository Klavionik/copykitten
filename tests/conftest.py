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
from tests.helpers import wait_for_value

DEFAULT_ITERATIONS = 5

try:
    ITERATIONS = int(os.getenv("COPYKITTEN_TEST_ITERATIONS", DEFAULT_ITERATIONS))
except Exception:
    ITERATIONS = DEFAULT_ITERATIONS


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
    """
    Clear the clipboard after each test so the tests don't affect each other.

    A short sleep is needed to make sure the event emitted by this clipboard operation
    won't be captured later in the tests.
    """
    yield

    clipboard.write("")
    wait_for_value(clipboard.read, expected="")

    sleep(0.20 + 0.05)  # macOS watcher poll time + a leeway.
