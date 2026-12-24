import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

import copykitten
from tests.clipboard import (
    ReadClipboard,
    ReadClipboardFileList,
    ReadClipboardImage,
    WriteClipboard,
    WriteClipboardFileList,
    WriteClipboardImage,
)
from tests.conftest import ITERATIONS
from tests.helpers import is_wayland, wait_for_error, wait_for_value


@pytest.mark.repeat(ITERATIONS)
def test_copy_text(read_clipboard: ReadClipboard):
    copykitten.copy("text")

    actual = wait_for_value(read_clipboard, "text")

    assert actual == "text"


@pytest.mark.repeat(ITERATIONS)
@pytest.mark.skipif(sys.platform == "linux", reason="Linux needs a dedicated test case")
def test_clear(read_clipboard: ReadClipboard, write_clipboard: WriteClipboard):
    write_clipboard("text")
    wait_for_value(read_clipboard, "text")
    copykitten.clear()

    actual = wait_for_value(read_clipboard, "")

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
    wait_for_value(read_clipboard, "text")
    copykitten.clear()
    wait_for_error(read_clipboard)

    # Drain the error output produced by the polling reads above,
    # so only the output of the read below is asserted.
    capfd.readouterr()

    with pytest.raises(subprocess.CalledProcessError) as exc:
        read_clipboard()

    assert exc.value.returncode == 1
    assert capfd.readouterr().err == err_message


@pytest.mark.repeat(ITERATIONS)
def test_paste_text(read_clipboard: ReadClipboard, write_clipboard: WriteClipboard):
    write_clipboard("text")
    wait_for_value(read_clipboard, "text")

    actual = copykitten.paste()

    assert actual == "text"


def test_copy_image(test_image: Image.Image, read_clipboard_image: ReadClipboardImage):
    test_image_bytes = test_image.tobytes()

    def read_image_bytes() -> bytes:
        return read_clipboard_image().tobytes()

    copykitten.copy_image(test_image_bytes, test_image.width, test_image.height)

    actual = wait_for_value(read_image_bytes, test_image_bytes)

    assert actual == test_image_bytes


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

    actual = wait_for_value(read_clipboard_file_list, paths)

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

    actual = wait_for_value(read_clipboard_file_list, [str(file1), str(file2)])

    assert actual == [str(file1), str(file2)]


def test_paste_image(
    test_image: Image.Image,
    read_clipboard_image: ReadClipboardImage,
    write_clipboard_image: WriteClipboardImage,
):
    test_image_bytes = test_image.tobytes()

    def read_image_bytes() -> bytes:
        return read_clipboard_image().tobytes()

    write_clipboard_image(test_image)
    wait_for_value(read_image_bytes, test_image_bytes)

    pasted_image, width, height = copykitten.paste_image()

    assert test_image.tobytes() == pasted_image
    assert width == test_image.width
    assert height == test_image.height


def test_paste_paths(
    tmp_path: Path,
    read_clipboard_file_list: ReadClipboardFileList,
    write_clipboard_file_list: WriteClipboardFileList,
):
    file1 = tmp_path / "file1.txt"
    file2 = tmp_path / "file2.txt"
    file1.touch()
    file2.touch()
    paths = [str(file1), str(file2)]
    write_clipboard_file_list(paths)
    wait_for_value(read_clipboard_file_list, paths)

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

    actual = wait_for_value(read_clipboard, "text")

    assert actual == "text"


@pytest.mark.skipif(sys.platform != "linux", reason="Detach is supported only on Linux")
def test_copy_detach_twice(read_clipboard: ReadClipboard):
    code = """\
import copykitten

copykitten.copy('text', detach=True)
copykitten.copy('another text', detach=True)
    """
    subprocess.check_call(["python", "-c", code])

    actual = wait_for_value(read_clipboard, "another text")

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

    def read_image_bytes() -> bytes:
        return read_clipboard_image().tobytes()

    actual = wait_for_value(read_image_bytes, test_image.tobytes())

    assert actual == test_image.tobytes()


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

    actual = wait_for_value(read_clipboard_file_list, file_list)

    assert actual == file_list


@pytest.mark.skipif(
    sys.platform == "linux", reason="Check that detach doesn't break things on Win/Mac"
)
def test_copy_detach_not_linux(read_clipboard: ReadClipboard):
    copykitten.copy("text", detach=True)

    actual = wait_for_value(read_clipboard, "text")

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

    actual = wait_for_value(read_clipboard_file_list, file_list)

    assert actual == file_list
