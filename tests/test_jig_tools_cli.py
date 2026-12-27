"""``jig.py`` and its client against a small server that implements the protocol's signing on its own."""

import collections.abc
import io
import json
import pathlib
import shutil
import socket
import subprocess
import sys

import pytest

import jig
from jig_tools import client, constants, images, keys, models
from tests import jig_fake_server

_KEY = bytes(range(32))
_OTHER_KEY = bytes(32)
_IMAGES = {kind: b"\x01\x02LCTFW:" + kind.encode() + b";\x03" for kind in ("driver", "controller")}


class Bench:
    """A jig folder with a key, the fake jig serving, and a way to run jig.py against it."""

    def __init__(self, folder: pathlib.Path, fake: jig_fake_server.FakeJig, host: str,
                 capsys: pytest.CaptureFixture[str]) -> None:
        self.folder = folder
        self.fake = fake
        self.host = host
        self._capsys = capsys
        self.out = ""
        self.err = ""

    def run(self, *arguments: str, host: str | None = None) -> int:
        code = jig.main([*arguments, "--host", host or self.host])
        captured = self._capsys.readouterr()
        self.out, self.err = captured.out, captured.err
        for secret in (_KEY.hex(), _KEY.decode("latin-1"), repr(_KEY)):
            assert secret not in self.out + self.err
        return code


@pytest.fixture
def bench(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch,
          capsys: pytest.CaptureFixture[str]) -> collections.abc.Generator[Bench]:
    jig_dir = tmp_path / "test_jig"
    (jig_dir / "local").mkdir(parents=True)
    (jig_dir / "local" / "jig_key.txt").write_text(_KEY.hex(), encoding="ascii")
    monkeypatch.setattr(constants, "JIG_DIR", jig_dir)
    monkeypatch.setattr(constants, "RUN_POLL_INTERVAL_S", 0.01)
    monkeypatch.delenv(constants.HOST_ENVIRONMENT_VARIABLE, raising=False)

    def build(layout: models.Layout, board: str) -> bytes:
        print("build output", file=sys.stderr)
        return _IMAGES[board]

    monkeypatch.setattr(images, "build", build)
    fake = jig_fake_server.FakeJig(key=_KEY)
    with jig_fake_server.serving(fake) as host:
        yield Bench(jig_dir, fake, host, capsys)


def _ran(fake: jig_fake_server.FakeJig, result: str = "PASS") -> None:
    fake.board, fake.run_number, fake.run_state, fake.result = "driver", 3, "done", result


@pytest.mark.parametrize(("result", "code"), [("PASS", 0), ("FAIL", 1), ("ABORTED", 1)])
def test_no_arguments_prints_the_last_report(bench: Bench, result: str, code: int) -> None:
    _ran(bench.fake, result)
    assert bench.run() == code
    assert bench.out == (f"Run 3, driver board, program and test, finished 34 s ago\nTitle\nRESULT: {result}\n"
                         "Run 3 since power-up (boot b1), driver\n")
    assert bench.err == ""


def test_json_and_save_give_the_same_bytes(bench: Bench, tmp_path: pathlib.Path) -> None:
    _ran(bench.fake)
    saved = tmp_path / "report.json"
    assert bench.run("--json", "--save", str(saved)) == 0
    assert saved.read_bytes() == bench.out.encode()
    assert json.loads(bench.out) == json.loads(bench.fake.report_document())
    # A file named like a command is not taken for one.
    assert jig._parse_arguments(["--save", "log"]).command == "report"  # pyright: ignore[reportPrivateUsage]


def test_no_run_and_run_in_progress(bench: Bench) -> None:
    assert bench.run() == 3
    assert bench.out == ""
    _ran(bench.fake)
    bench.fake.run_state, bench.fake.polls_left = "running", 2
    assert bench.run() == 4
    assert bench.out == ""
    bench.fake.polls_left = 2
    assert bench.run("report", "--wait") == 0
    assert bench.out.startswith("Run 3, ")


def test_flash_does_everything_and_prints_only_the_report(bench: Bench) -> None:
    assert bench.run("flash", "controller") == 0
    assert bench.out.startswith("Run 1, controller board, program and test, finished")
    assert "build output" in bench.err and "controller image stored" in bench.err
    assert bench.fake.board == "controller" and bench.fake.images == {"controller": _IMAGES["controller"]}
    changes = [request for request in bench.fake.requests if not request.startswith("GET")]
    assert changes == ["PUT /board", "PUT /image/controller", "POST /run"]
    assert bench.fake.refused == 1  # only the request for the first nonce


def test_run_upload_board_status_log_restart(bench: Bench, tmp_path: pathlib.Path) -> None:
    assert bench.run("board") == 0 and bench.out == "none\n"
    assert bench.run("run") == 8 and "no board selected" in bench.err
    assert bench.run("board", "driver") == 0 and bench.out == "driver\n"
    assert bench.run("upload", "driver") == 0 and bench.out.startswith("driver image stored: ")
    assert bench.run("upload", "driver") == 0 and bench.out.startswith("driver image unchanged: ")
    assert "CRC32 00001234" in bench.out

    wrong = tmp_path / "other.bin"
    wrong.write_bytes(_IMAGES["controller"])
    assert bench.run("upload", "driver", str(wrong)) == 11
    assert bench.fake.images["driver"] == _IMAGES["driver"]

    assert bench.run("run", "test", "--no-wait") == 0 and bench.out == "run 1 started\n"
    bench.fake.polls_left = 100
    assert bench.run("flash", "driver") == 4 and bench.out == ""
    bench.fake.run_state = "done"
    assert bench.run("status") == 0
    assert "board             driver" in bench.out and "controller image  none" in bench.out
    assert bench.run("status", "--json") == 0 and json.loads(bench.out)["board"] == "driver"
    assert bench.run("log") == 0 and bench.out == "0.1 started\n"
    assert bench.run("restart") == 0 and bench.out == ""


def test_stale_nonce_and_busy_jig_are_retried(bench: Bench) -> None:
    jig_client = client.JigClient(bench.host, _KEY)
    jig_client.status()
    bench.fake.forget_nonces = 1
    assert jig_client.status().boot == "b1"
    bench.fake.busy_replies = 1
    assert jig_client.status().boot == "b1"


def test_wrong_key(bench: Bench) -> None:
    bench.fake.key = _OTHER_KEY
    assert bench.run() == 7 and bench.out == ""
    assert bench.run("flash", "driver") == 7
    assert bench.fake.requests == []
    for _ in range(5):  # the body of a refused request is not read, so the answer can get lost
        with pytest.raises(client.KeyRefused):
            client.JigClient(bench.host, _KEY).upload("driver", bytes(40_000))


def test_no_key_on_either_side(bench: Bench) -> None:
    bench.fake.no_key = True
    assert bench.run() == 7 and "no key on this jig" in bench.err
    (bench.folder / "local" / "jig_key.txt").unlink()
    assert bench.run() == 6
    (bench.folder / "local" / "jig_key.txt").write_text("not a key", encoding="ascii")
    assert bench.run() == 6 and "not a key" not in bench.err


def test_forged_answers_and_restarts(bench: Bench) -> None:
    _ran(bench.fake)
    bench.fake.bad_response_signature = True
    assert bench.run() == 9 and bench.out == ""
    bench.fake.bad_response_signature = False
    bench.fake.restart_during_run = True
    assert bench.run("run") == 9 and "restarted" in bench.err and bench.out == ""


def test_unreachable(bench: Bench) -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        closed = f"127.0.0.1:{listener.getsockname()[1]}"
    assert bench.run(host=closed) == 5
    assert "--host" in bench.err


def test_host_order(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    layout = models.Layout(jig_dir=bench.folder)

    def host(*arguments: str) -> str:
        options = jig._parse_arguments(list(arguments))  # pyright: ignore[reportPrivateUsage]
        return jig._host(options, layout)  # pyright: ignore[reportPrivateUsage]

    assert host() == "card-tray-jig.local"
    layout.host_file.write_text("10.0.0.7\n", encoding="utf-8")
    assert host() == "10.0.0.7"
    monkeypatch.setenv("JIG_HOST", "from-environment")
    assert host() == "from-environment"
    assert host("--host", "named") == host("report", "--host", "named") == host("--host=named", "status") == "named"


@pytest.mark.parametrize("arguments", [["upload"], ["flash"], ["board", "toaster"], ["run", "everything"]])
def test_wrong_arguments(bench: Bench, arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        jig.main(arguments)
    assert exit_info.value.code == 2


def test_help_names_the_update_command_and_its_exit_code(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        jig.main(["--help"])
    text = capsys.readouterr().out
    assert "jig.py update" in text and "10 update rolled back" in text
    for code in models.ExitCode:
        assert f" {int(code)} " in text, code


def test_key_errors_do_not_quote_the_file(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "jig_key.txt"
    path.write_bytes(_KEY.hex().encode() + b"\xff")
    with pytest.raises(keys.KeyFileError) as failure:
        keys.read_key(path)
    assert _KEY.hex() not in str(failure.value)
    assert failure.value.__cause__ is None and failure.value.__context__ is None


#### A report of an unfinished or another run ####

@pytest.mark.parametrize("arguments", [(), ("--json",)])
def test_a_run_that_began_after_the_status_is_not_printed_as_finished(bench: Bench,
                                                                      arguments: tuple[str, ...]) -> None:
    _ran(bench.fake)
    bench.fake.reports_still_running = 1
    assert bench.run(*arguments) == 4 and bench.out == ""
    bench.fake.reports_still_running = 1
    assert bench.run("report", "--wait", *arguments) == 0
    assert "34" in bench.out


def test_headline_and_text_are_of_one_run(bench: Bench) -> None:
    _ran(bench.fake)
    bench.fake.stale_texts = 1
    assert bench.run() == 0
    assert "Run 3 since power-up" in bench.out and "Run 2" not in bench.out
    bench.fake.stale_texts = 100
    assert bench.run() == 9 and bench.out == ""


def test_the_warning_after_a_reset_is_shown(bench: Bench) -> None:
    bench.fake.no_run_message = "no run since power-up; the Pico was reset: a board may hold a partial image"
    assert bench.run() == 3
    assert "partial image" in bench.err and bench.out == ""


#### Host names, unexpected errors, consoles ####

@pytest.mark.parametrize("content", [
    "10.0.0.7\r\n".encode("utf-16"), "10.0.0.7".encode("utf-8-sig"), b"\xfe\xff" + "10.0.0.7".encode("utf-16-be"),
    b"http://10.0.0.7/\n", b"  HTTP://10.0.0.7  \n"])
def test_the_host_file_of_powershell_is_read(bench: Bench, content: bytes) -> None:
    layout = models.Layout(jig_dir=bench.folder)
    layout.host_file.write_bytes(content)
    options = jig._parse_arguments([])  # pyright: ignore[reportPrivateUsage]
    assert jig._host(options, layout) == "10.0.0.7"  # pyright: ignore[reportPrivateUsage]


@pytest.mark.parametrize("host", ["a b", "jig:port", "jig:99999999", "a..b", "[::1", "http://", "user@jig/x",
                                  "x" * 300])
def test_a_bad_host_is_named(bench: Bench, host: str) -> None:
    assert bench.run(host=host) in (2, 5)
    assert bench.err and "Traceback" not in bench.err and bench.out == ""


def test_a_host_file_that_is_not_text(bench: Bench) -> None:
    (bench.folder / "local" / "jig_host.txt").write_bytes(b"\xc3\x28\x00")
    assert jig.main([]) == 2


def test_an_unexpected_error_is_not_a_failed_check(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(self: object) -> None:
        raise RuntimeError("something unforeseen")

    monkeypatch.setattr(client.JigClient, "status", fail)
    assert bench.run() == 12
    assert "something unforeseen" in bench.err and bench.out == ""


def test_a_missing_library_is_not_a_failed_check(tmp_path: pathlib.Path) -> None:
    tools = tmp_path / "tools"
    shutil.copytree(pathlib.Path(jig.__file__).parent, tools, ignore=shutil.ignore_patterns("__pycache__"))
    completed = subprocess.run([sys.executable, "-I", "-S", "-B", str(tools / "jig.py")], capture_output=True,
                               text=True)
    assert completed.returncode == 12 and "pydantic" in completed.stderr


def test_printing_does_not_fail_on_a_limited_console(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    bench.fake.log_text = "0.1 caf\u00e9 \u2192 \u03a9\n"
    written = io.BytesIO()
    console = io.TextIOWrapper(written, encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", console)
    assert jig.main(["log", "--host", bench.host]) == 0
    console.flush()
    assert written.getvalue().startswith(b"0.1 caf\xe9 ?")


def test_a_timed_out_run_request_says_that_it_may_have_started(bench: Bench, monkeypatch: pytest.MonkeyPatch) -> None:
    bench.fake.board, bench.fake.run_delay_s = "driver", 1.0
    jig_client = client.JigClient(bench.host, _KEY, timeout_s=0.3)
    jig_client.status()
    with pytest.raises(client.Unreachable, match="may have started.*jig.py status"):
        jig_client.run("both", "driver")
