"""Flash writes: nothing is written but a changed selection and a changed image, and ``storage`` counts them."""

import collections.abc
import pathlib

import pytest

from jig_firmware import api, storage
from tests import jig_app_harness

_Snapshot = dict[str, tuple[bytes, int]]


@pytest.fixture
def jig(monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path) -> collections.abc.Iterator[jig_app_harness.Harness]:
    with jig_app_harness.harness(monkeypatch, tmp_path) as instance:
        yield instance


def _snapshot(folder: pathlib.Path) -> _Snapshot:
    return {path.relative_to(folder).as_posix():
            (path.read_bytes() if path.is_file() else b"", path.stat().st_mtime_ns if path.is_file() else 0)
            for path in folder.rglob("*")}


def _changed(before: _Snapshot, after: _Snapshot) -> set[str]:
    return {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}


def test_start_writes_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path) -> None:
    (tmp_path / "jig_key.txt").write_bytes(jig_app_harness.KEY.hex().encode())
    before, count = _snapshot(tmp_path), storage.write_count
    with jig_app_harness.harness(monkeypatch, tmp_path) as jig:
        jig.app.step()
        assert _snapshot(tmp_path) == before and storage.write_count == count


def test_each_write_changes_one_file(jig: jig_app_harness.Harness) -> None:
    for request, expected, writes in (
        (("PUT", "/board", b"driver"), {"board.txt"}, 1),
        (("PUT", "/image/driver", jig_app_harness.DRIVER_IMAGE), {"images", "images/driver.bin"}, 2),
        (("PUT", "/image/controller", jig_app_harness.CONTROLLER_IMAGE), {"images/controller.bin"}, 1),
        (("PUT", "/board", b"controller"), {"board.txt"}, 1),
    ):
        before, count = _snapshot(jig.folder), storage.write_count
        assert jig.handle(*request)[0] == 200
        assert _changed(before, _snapshot(jig.folder)) == expected
        assert storage.write_count == count + writes


def test_nothing_else_writes(jig: jig_app_harness.Harness) -> None:
    jig.handle("PUT", "/image/driver", jig_app_harness.DRIVER_IMAGE)
    jig.handle("PUT", "/image/controller", jig_app_harness.CONTROLLER_IMAGE)
    before_runs = _snapshot(jig.folder)
    for board in (b"driver", b"controller"):
        jig.handle("PUT", "/board", board)
        before, count = _snapshot(jig.folder), storage.write_count
        assert jig.handle("POST", "/run", b'{"action": "both"}')[0] == 202
        jig.app.step()
        assert jig.app.report.result() == "PASS"
        assert _snapshot(jig.folder) == before and storage.write_count == count

        # Unchanged content, every GET and refused requests.
        jig.handle("PUT", "/board", board)
        jig.handle("PUT", "/image/driver", jig_app_harness.DRIVER_IMAGE)
        jig.handle("PUT", "/image/controller", jig_app_harness.CONTROLLER_IMAGE)
        jig.handle("PUT", "/image/driver", b"not an image")
        jig.handle("PUT", "/board", b"nothing")
        for method, path, *_ in api.ROUTES:
            if method == "GET":
                assert jig.signed(method, path).status == 200
            assert jig.unsigned(method, path).status == 401
        assert _snapshot(jig.folder) == before and storage.write_count == count
    assert _changed(before_runs, _snapshot(jig.folder)) == {"board.txt"}


def test_write_atomic(tmp_path: pathlib.Path) -> None:
    path = str(tmp_path / "file")
    data = bytes(range(256)) * 20
    assert storage.write_atomic(path, data)
    assert not storage.write_atomic(path, memoryview(data))
    assert storage.write_atomic(path, data[:-1] + b"x")
    assert storage.sha256_of_file(str(tmp_path / "missing")) is None
    assert not (tmp_path / "file.new").exists()
    count = storage.write_count
    storage.remove(path)
    assert storage.write_count == count + 1
    with pytest.raises(storage.StorageError):
        storage.remove(path)
    with pytest.raises(storage.StorageError):
        storage.write_atomic(str(tmp_path / "no" / "folder"), b"x")
