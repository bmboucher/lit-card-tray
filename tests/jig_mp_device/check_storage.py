# type: ignore  # runs under MicroPython, whose modules and built-ins differ from those the type checker knows
"""Device-side checks of storage, boards, image and update."""

import os

from jig_firmware import boards, image, storage, update


def _raises(kind, function, *args):
    try:
        function(*args)
    except kind as error:
        return str(error)
    raise AssertionError("nothing raised")


def run():
    first = bytes(range(256)) * 12
    second = bytearray(first)
    second[2000] ^= 1
    chunks = []
    storage.on_chunk = lambda: chunks.append(1)
    assert storage.write_atomic("data.bin", first) is True and len(chunks) == 3
    count = storage.write_count
    assert storage.write_atomic("data.bin", memoryview(first)) is False and storage.write_count == count
    assert storage.write_atomic("data.bin", memoryview(second)) is True
    with open("data.bin", "rb") as source:
        assert source.read() == bytes(second)

    # A failure part way through keeps the old file.
    def fail():
        raise OSError(28)
    storage.on_chunk = fail
    _raises(storage.StorageError, storage.write_atomic, "data.bin", first)
    storage.on_chunk = None
    with open("data.bin", "rb") as source:
        assert source.read() == bytes(second)

    # So does a file that reads back differently.
    original = storage.sha256_of_file
    storage.sha256_of_file = lambda path: "0"
    assert "reads back" in _raises(storage.StorageError, storage.write_atomic, "data.bin", first)
    storage.sha256_of_file = original
    assert storage.sha256_of_file("missing") is None

    storage.make_dirs("a/b/c")
    storage.make_dirs("a/b/c")
    storage.write_atomic("a/b/c/x", b"1")
    storage.write_atomic("a/y", b"2")
    files, folders = storage.walk("a")
    assert sorted(files) == ["a/b/c/x", "a/y"] and folders == ["a/b/c", "a/b"], (files, folders)
    assert storage.walk("missing") == ([], [])
    storage.remove_empty_dir("a/b")
    storage.remove("a/b/c/x")
    storage.remove_empty_dir("a/b/c")
    storage.remove_empty_dir("a/b")
    assert os.listdir("a") == ["y"]
    _raises(storage.StorageError, storage.remove, "a/nothing")
    _raises(storage.StorageError, storage.remove_empty_dir, "nothing")
    _raises(storage.StorageError, storage.make_dirs, "data.bin/x")

    assert boards.load_selection() == "driver"
    assert boards.store_selection("driver") is False and boards.store_selection("controller") is True
    _raises(ValueError, boards.store_selection, "x")
    os.remove("board.txt")
    assert boards.load_selection() is None

    image.refresh()
    assert image.info("driver")["size"] > 0
    buffer = bytearray(image.MAX_SIZE)
    loaded = image.load("driver", buffer)
    assert isinstance(loaded.data, memoryview) and image.kind_of(loaded.data) == "driver"
    assert loaded.crc32 == image.info("driver")["crc32"]
    _raises(image.ImageError, image.load, "driver", bytearray(10))
    assert image.kind_of(bytes(1020) + b"LCTFW:controller;") == "controller"
    assert image.kind_of(b"LCTFW:x;") is None and image.kind_of(b"nothing") is None
    assert "larger" in image.problem(bytes(image.MAX_SIZE + 1), "driver")
    with open("images/driver.bin", "wb") as target:
        target.write(b"no marker")
    _raises(image.ImageError, image.load, "driver", buffer)
    os.remove("images/driver.bin")
    _raises(image.ImageError, image.load, "driver", buffer)
    os.mkdir("images/driver.bin")
    _raises(image.ImageError, image.load, "driver", buffer)

    assert update.listing("b") == {}
    assert update.put_file("b", "jig_firmware/checks/a.py", memoryview(b"A = 1\n")) is True
    assert update.put_file("b", "jig_firmware/checks/a.py", b"A = 1\n") is False
    assert list(update.listing("b")) == ["jig_firmware/checks/a.py"]
    for bad in ("x.py", "jig_firmware/A.py", "jig_firmware/local/a.py", "jig_firmware/a.txt"):
        assert update.path_problem(bad)
    files = {}
    for name, content in (("__init__", b""), ("app", b""), ("version", b'ID = "7"\n')):
        path = "jig_firmware/{}.py".format(name)
        update.put_file("b", path, content)
        files[path] = storage.sha256_of_file("app_b/" + path)
    _raises(update.UpdateError, update.activate, "a", {}, "7")
    _raises(update.UpdateError, update.activate, "a", dict(files, **{"x.py": "0"}), "7")
    _raises(update.UpdateError, update.activate, "a", dict(files, **{"jig_firmware/none.py": "0"}), "7")
    _raises(update.UpdateError, update.activate, "a", files, "8")
    update.activate("a", files, "7")
    # The file that is not listed is gone, and its folder with it.
    assert sorted(update.listing("b")) == sorted(files) and "checks" not in os.listdir("app_b/jig_firmware")
    update.confirm("b")
    with open(update.STATE_FILE) as state:
        assert state.read() == "active=b\n"
    return "done"
