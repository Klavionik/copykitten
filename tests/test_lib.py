import os
import subprocess
import sys
from pathlib import Path
from time import sleep

import pytest
from PIL import Image

import copykitten
from copykitten import ClipboardEvent
from tests.clipboard import (
    ReadClipboard,
    ReadClipboardFileList,
    ReadClipboardImage,
    WriteClipboard,
    WriteClipboardFileList,
    WriteClipboardImage,
    is_wayland,
)

DEFAULT_ITERATIONS = 20
DEFAULT_SLEEP_TIME = 0.1


try:
    ITERATIONS = int(os.getenv("COPYKITTEN_TEST_ITERATIONS", DEFAULT_ITERATIONS))
except Exception:
    ITERATIONS = DEFAULT_ITERATIONS

# Why sleep in tests?
# It may take a bit for the OS to finish the clipboard operation,
# so there have to be a short delay before asserting the result.
# Otherwise, tests may randomly fail.
try:
    SLEEP_TIME = float(os.getenv("COPYKITTEN_TEST_SLEEP_TIME", DEFAULT_SLEEP_TIME))
except Exception:
    SLEEP_TIME = DEFAULT_SLEEP_TIME


@pytest.mark.repeat(ITERATIONS)
def test_copy_text(read_clipboard: ReadClipboard):
    copykitten.copy("text")
    sleep(SLEEP_TIME)

    actual = read_clipboard()

    assert actual == "text"


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(sys.platform == "linux", reason="Linux needs a dedicated test case")
def test_clear(read_clipboard: ReadClipboard, write_clipboard: WriteClipboard):
    write_clipboard("text")
    sleep(SLEEP_TIME)
    copykitten.clear()
    sleep(SLEEP_TIME)

    actual = read_clipboard()

    assert actual == ""


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(sys.platform != "linux", reason="Different behavior on Linux")
def test_clear_linux(
    capfd: pytest.CaptureFixture[str],
    read_clipboard: ReadClipboard,
    write_clipboard: WriteClipboard,
):
    err_message = "Nothing is copied\n" if is_wayland() else "Error: target STRING not available\n"
    write_clipboard("text")
    sleep(SLEEP_TIME)
    copykitten.clear()
    sleep(SLEEP_TIME)

    with pytest.raises(subprocess.CalledProcessError) as exc:
        read_clipboard()

    assert exc.value.returncode == 1
    assert capfd.readouterr().err == err_message


@pytest.mark.repeat(ITERATIONS)
def test_paste_text(write_clipboard: WriteClipboard):
    write_clipboard("text")
    sleep(SLEEP_TIME)

    actual = copykitten.paste()

    assert actual == "text"


def test_copy_image(test_image: Image.Image, read_clipboard_image: ReadClipboardImage):
    test_image_bytes = test_image.tobytes()
    copykitten.copy_image(test_image_bytes, test_image.width, test_image.height)
    sleep(SLEEP_TIME)

    pasted_image = read_clipboard_image()

    assert test_image_bytes == pasted_image.tobytes()


def test_copy_paths(
    tmp_path: Path,
    read_clipboard_file_list: ReadClipboardFileList,
):
    file1 = tmp_path / "file1.txt"
    file2 = tmp_path / "file2.txt"
    file1.touch()
    file2.touch()
    paths = [str(file1), str(file2)]
    copykitten.copy_paths(*paths)
    sleep(SLEEP_TIME)

    actual = read_clipboard_file_list()

    assert actual == paths


def test_copy_file_list_pathlike(
    tmp_path: Path,
    read_clipboard_file_list: ReadClipboardFileList,
):
    file1 = tmp_path / "file1.txt"
    file2 = tmp_path / "file2.txt"
    file1.touch()
    file2.touch()
    copykitten.copy_paths(*[file1, file2])
    sleep(SLEEP_TIME)

    actual = read_clipboard_file_list()

    assert actual == [str(file1), str(file2)]


def test_paste_image(test_image: Image.Image, write_clipboard_image: WriteClipboardImage):
    write_clipboard_image(test_image)
    sleep(SLEEP_TIME)

    pasted_image, width, height = copykitten.paste_image()

    assert test_image.tobytes() == pasted_image
    assert width == test_image.width
    assert height == test_image.height


def test_paste_paths(
    tmp_path: Path,
    write_clipboard_file_list: WriteClipboardFileList,
):
    file1 = tmp_path / "file1.txt"
    file2 = tmp_path / "file2.txt"
    file1.touch()
    file2.touch()
    paths = [str(file1), str(file2)]
    write_clipboard_file_list(paths)
    sleep(SLEEP_TIME)

    actual = copykitten.paste_paths()

    assert actual == [Path(file1), Path(file2)]


@pytest.mark.skipif(sys.platform != "linux", reason="Detach is supported only on Linux")
def test_copy_no_detach(capfd: pytest.CaptureFixture[str], read_clipboard: ReadClipboard):
    err_message = "Nothing is copied\n" if is_wayland() else "Error: target STRING not available\n"
    subprocess.check_call(
        ["python", "-c", "import copykitten; copykitten.copy('text', detach=False)"]
    )

    # The clipboard content becomes unavailable due to the responsible process exiting.
    # In this case xclip/wl-paste returns an error. Also, disable pytest's stderr capturing
    # to properly check the exception.
    with pytest.raises(subprocess.CalledProcessError) as exc:
        read_clipboard()

    assert exc.value.returncode == 1
    assert capfd.readouterr().err == err_message


@pytest.mark.skipif(sys.platform != "linux", reason="Detach is supported only on Linux")
def test_copy_detach(read_clipboard: ReadClipboard):
    subprocess.check_call(
        ["python", "-c", "import copykitten; copykitten.copy('text', detach=True)"]
    )

    actual = read_clipboard()

    assert actual == "text"


@pytest.mark.skipif(sys.platform != "linux", reason="Detach is supported only on Linux")
def test_copy_detach_twice(read_clipboard: ReadClipboard):
    code = """\
import copykitten

copykitten.copy('text', detach=True)
copykitten.copy('another text', detach=True)
    """
    subprocess.check_call(["python", "-c", code])

    actual = read_clipboard()

    assert actual == "another text"


@pytest.mark.skipif(sys.platform != "linux", reason="Detach is supported only on Linux")
def test_copy_image_detach(test_image: Image.Image, read_clipboard_image: ReadClipboardImage):
    code = f"""\
import copykitten
from PIL import Image

image = {test_image.tobytes()}
copykitten.copy_image(image, {test_image.width}, {test_image.height}, detach=True)
    """
    subprocess.check_call(["python", "-c", code])

    pasted_image = read_clipboard_image()

    assert pasted_image.tobytes() == test_image.tobytes()


@pytest.mark.skipif(sys.platform != "linux", reason="Detach is supported only on Linux")
def test_copy_file_list_detach(
    tmp_path: Path,
    read_clipboard_file_list: ReadClipboardFileList,
):
    file1 = tmp_path / "file1.txt"
    file2 = tmp_path / "file2.txt"
    file1.touch()
    file2.touch()
    file_list = [str(file1), str(file2)]
    code = f"""\
import copykitten
file_list = {file_list}
copykitten.copy_paths(*file_list, detach=True)
    """
    subprocess.check_call(["python", "-c", code])

    actual = read_clipboard_file_list()

    assert actual == file_list


@pytest.mark.skipif(
    sys.platform == "linux", reason="Check that detach doesn't break things on Win/Mac"
)
def test_copy_detach_not_linux(read_clipboard: ReadClipboard):
    copykitten.copy("text", detach=True)

    actual = read_clipboard()

    assert actual == "text"


@pytest.mark.skipif(
    sys.platform == "linux", reason="Check that detach doesn't break things on Win/Mac"
)
def test_copy_file_list_detach_not_linux(
    tmp_path: Path,
    read_clipboard_file_list: ReadClipboardFileList,
):
    file1 = tmp_path / "file1.txt"
    file2 = tmp_path / "file2.txt"
    file1.touch()
    file2.touch()
    file_list = [str(file1), str(file2)]
    copykitten.copy_paths(*file_list, detach=True)
    sleep(SLEEP_TIME)

    actual = read_clipboard_file_list()

    assert actual == file_list


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(is_wayland(), reason="No support for clipboard listening on Wayland")
def test_clipboard_listen_calls_callback(write_clipboard: WriteClipboard):
    box = []

    def cb(event: ClipboardEvent) -> None:
        try:
            box.append(event)
        except Exception as e:
            box.append(e)

    # Set-Clipboard commandlet used by WriteClipboard on Windows
    # sends three events per one copy operation. ¯\_(ツ)_/¯
    expected_len = 6 if sys.platform == "win32" else 2

    handle = copykitten.listen(cb)
    sleep(0.3)

    write_clipboard("text")
    sleep(0.3)

    write_clipboard("'text 2'")
    sleep(0.3)

    cancelled = handle.cancel()
    sleep(0.3)

    write_clipboard("text3")
    sleep(0.3)

    assert not any(isinstance(item, Exception) for item in box)
    assert len(box) == expected_len
    assert cancelled


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(is_wayland(), reason="No support for clipboard listening on Wayland")
def test_clipboard_listen_calls_bound_method(write_clipboard: WriteClipboard):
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
    sleep(0.3)

    write_clipboard("text")
    sleep(0.3)

    cancelled = handle.cancel()
    sleep(0.3)

    write_clipboard("text3")
    sleep(0.3)

    assert cancelled
    assert len(listener.events) == expected_len
    assert all(isinstance(event, ClipboardEvent) for event in listener.events)
