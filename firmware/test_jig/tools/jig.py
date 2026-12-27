"""
Command line control of the test jig over the network. With no arguments it prints the last report.

    python firmware/test_jig/tools/jig.py                     the last report
    python firmware/test_jig/tools/jig.py flash controller    build, upload, program and test
    python firmware/test_jig/tools/jig.py update              send the jig program over the network

Only the requested data goes to stdout; messages go to stderr.
"""

import argparse
import codecs
import collections.abc
import io
import os
import re
import sys

# Exit code of an unexpected error (models.ExitCode.UNEXPECTED). Python's own code for one is 1, which here means
# that checks failed; that must hold for a missing library too.
_UNEXPECTED_EXIT = 12

try:
    import pydantic

    from jig_tools import client as jig_client
    from jig_tools import constants, images, keys, models, staging, update
except Exception as error:
    print(f"jig.py cannot start: {type(error).__name__}: {error}", file=sys.stderr)
    sys.exit(_UNEXPECTED_EXIT)

_COMMANDS = ("report", "status", "board", "upload", "run", "flash", "log", "restart", "update")
_OPTIONS_WITH_VALUE = ("--host", "--save")
_HOST_PATTERN = re.compile(r"(\[[0-9A-Fa-f:.]+\]|[\w.-]{1,253})(:(\d{1,5}))?")
_HIGHEST_PORT = 65535
_HOST_FILE_ENCODINGS = ((codecs.BOM_UTF8, "utf-8-sig"), (codecs.BOM_UTF16_LE, "utf-16"),
                        (codecs.BOM_UTF16_BE, "utf-16"))
_ACTION_PHRASES = {"both": "program and test", "program": "program only", "test": "test only"}
_DESCRIPTION = """\
Control the card tray test jig over the network. With no command, the last report is printed.
The key is read from firmware/test_jig/local/jig_key.txt, which deploy.py creates.
The jig's name is taken from --host, the variable JIG_HOST, local/jig_host.txt, or card-tray-jig.local."""
_EPILOG = """\
examples:
  jig.py                              print the last report
  jig.py --wait                       wait for a run in progress, then print its report
  jig.py --json --save report.json    the report as JSON, also written to a file
  jig.py flash controller             select the board, build, upload, program, test, print the report
  jig.py run test                     test the board on the jig again without programming
  jig.py update                       send changed program files over the network and restart into them

exit codes (a printed report gives 0 for PASS, 1 for FAIL or ABORTED):
  0 done       1 checks failed       2 wrong arguments       3 no run since power-up
  4 a run is in progress             5 jig unreachable       6 no key file
  7 key refused                      8 request refused by the jig
  9 jig restarted, run timed out or bad response signature
 10 update rolled back               11 build failed or wrong image
 12 unexpected error
"""


class _Failure(Exception):
    """Ends the command with a message and an exit code."""

    def __init__(self, code: models.ExitCode, message: str) -> None:
        super().__init__(message)
        self.code = code


def main(arguments: list[str] | None = None) -> int:
    """Run one command; returns the exit code."""
    _allow_any_character()
    try:
        return _main(arguments)
    except Exception as error:
        return _report_error(models.ExitCode.UNEXPECTED, f"unexpected error: {type(error).__name__}: {error}")


###### PRIVATE #######

def _allow_any_character() -> None:
    """A console with a limited code page replaces what it cannot show instead of failing."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")


def _main(arguments: list[str] | None) -> int:
    options = _parse_arguments(sys.argv[1:] if arguments is None else arguments)
    layout = models.Layout(jig_dir=constants.JIG_DIR)
    jig: jig_client.JigClient | None = None
    try:
        jig = jig_client.JigClient(_host(options, layout), keys.read_key(layout.key_file))
        return _run_command(options, layout, jig)
    except _Failure as failure:
        return _report_error(failure.code, str(failure))
    except keys.KeyFileError as error:
        return _report_error(models.ExitCode.NO_KEY, str(error))
    except images.ImageError as error:
        return _report_error(models.ExitCode.BAD_IMAGE, str(error))
    except jig_client.Unreachable as error:
        return _report_error(models.ExitCode.UNREACHABLE, f"{error}\nUse --host to name the jig or give its address.")
    except jig_client.KeyRefused as error:
        return _report_error(models.ExitCode.KEY_REFUSED, str(error))
    except jig_client.Refused as error:
        return _report_error(_refusal_code(jig, error), f"refused by the jig ({error.status}): {error}")
    except update.RolledBack as error:
        return _report_error(models.ExitCode.ROLLED_BACK, str(error))
    except (jig_client.FakeServer, jig_client.Restarted, jig_client.TimedOut, update.NotActivated) as error:
        return _report_error(models.ExitCode.RUN_LOST, str(error))
    except pydantic.ValidationError as error:
        return _report_error(models.ExitCode.REFUSED, f"the jig's answer was not understood: {error}")
    except OSError as error:
        return _report_error(models.ExitCode.USAGE, f"file error: {error}")

#### Commands ####

def _run_command(options: models.JigOptions, layout: models.Layout, jig: jig_client.JigClient) -> int:
    match options.command:
        case "report":
            return _print_report(options, jig)
        case "status":
            _print_status(options, jig)
        case "board":
            _show_or_set_board(options, jig)
        case "upload":
            board = _required_kind(options)
            image = images.load(options.file, board) if options.file else images.build(layout, board)
            _upload(jig, board, image, sys.stdout.write)
        case "run":
            status = _idle_status(jig)
            return _start_run(options, jig, status.board)
        case "flash":
            return _flash(options, layout, jig)
        case "log":
            sys.stdout.write(jig.log())
        case "update":
            _update(options, layout, jig)
        case _:
            jig.restart()
            _say("the jig is restarting")
    return models.ExitCode.OK


def _print_report(options: models.JigOptions, jig: jig_client.JigClient) -> int:
    status = jig.status()
    if status.run.in_progress:
        if not options.wait or status.run.number is None:
            raise _Failure(models.ExitCode.RUN_IN_PROGRESS, "a run is in progress; --wait waits for its report")
        jig.wait_for_run(status.run.number, status.boot)
    # Without a run the jig's answer says so, and warns when a reset may have left a board half programmed.
    return _output_report(options, jig)


def _output_report(options: models.JigOptions, jig: jig_client.JigClient,
                   expected: models.RunStarted | None = None) -> int:
    try:
        document, output = _finished_report(options, jig, expected)
    except jig_client.Refused as error:
        if error.status == 404:
            raise _Failure(models.ExitCode.NO_RUN, str(error)) from None
        raise

    sys.stdout.write(output)
    if options.save:
        options.save.write_bytes(output.encode("utf-8"))
    passed = (document.result or "").upper() == "PASS"
    return models.ExitCode.OK if passed else models.ExitCode.CHECKS_FAILED


def _finished_report(options: models.JigOptions, jig: jig_client.JigClient,
                     expected: models.RunStarted | None) -> tuple[models.ReportDocument, str]:
    """
    The last report and what is printed of it, all from one finished run. A run can start at any time (the START
    button), so what was asked about before may have been replaced.
    """
    for _ in range(constants.REPORT_FETCH_ATTEMPTS):
        raw = jig.report_json()
        document = models.ReportDocument.model_validate_json(raw)
        if expected and (document.run != expected.run or str(document.boot) != str(expected.boot)):
            raise _Failure(models.ExitCode.RUN_LOST, f"the report on the jig is not that of run {expected.run}")
        if document.state != "done":
            if not options.wait:
                raise _Failure(models.ExitCode.RUN_IN_PROGRESS, "a run is in progress; --wait waits for its report")
            jig.wait_for_run(document.run, document.boot)
            continue
        if options.json_output:
            return document, raw.decode("utf-8").rstrip("\n") + "\n"
        text = jig.report_text()
        if f"Run {document.run} since power-up (boot {document.boot})" in text:
            return document, f"{_headline(document)}\n{text.rstrip()}\n"
    raise _Failure(models.ExitCode.RUN_LOST, "the report kept changing while it was read; try again")


def _headline(document: models.ReportDocument) -> str:
    board = f"{document.board} board" if document.board in constants.BOARDS else "no board selected"
    action = _ACTION_PHRASES.get(document.action, document.action)
    age = "" if document.age_s is None else f", finished {document.age_s:.0f} s ago"
    return f"Run {document.run}, {board}, {action}{age}"


def _print_status(options: models.JigOptions, jig: jig_client.JigClient) -> None:
    raw = jig.status_json()
    if options.json_output:
        sys.stdout.write(raw.decode("utf-8").rstrip("\n") + "\n")
        return
    status = models.Status.model_validate_json(raw)
    program = status.program
    rows = [
        ("board", status.board or "none"),
        ("program", f"{program.id} (project {program.project}, slot {program.slot}"
                    f"{', not yet confirmed' if program.pending else ''})"),
    ]
    for board in constants.BOARDS:
        image = status.images.get(board)
        rows.append((f"{board} image", f"{image.size} bytes, CRC32 {_crc(image.crc32)}" if image else "none"))
    run = status.run
    last = "none since power-up" if run.state == "none" else " ".join(
        str(part) for part in (run.number, run.state, run.board, run.action, run.result, run.step) if part is not None)
    rows += [
        ("run", last),
        ("uptime", f"{status.uptime_s:.0f} s (boot {status.boot}, {status.restart or 'unknown'} start)"),
        ("wifi", f"{status.wifi.address}, RSSI {status.wifi.rssi}, {status.wifi.reconnects} reconnects"),
        ("memory", f"{status.memory.free} bytes free"),
        ("flash writes", str(status.flash_writes)),
        ("last error", status.last_error or "none"),
    ]
    sys.stdout.write("".join(f"{name:<18}{value}\n" for name, value in rows))


def _show_or_set_board(options: models.JigOptions, jig: jig_client.JigClient) -> None:
    if options.kind is None:
        sys.stdout.write(f"{jig.status().board or 'none'}\n")
        return
    result = jig.set_board(options.kind)
    sys.stdout.write(f"{result.board}\n")
    _say("selection changed" if result.changed else "selection unchanged")


def _upload(jig: jig_client.JigClient, board: str, image: bytes, write: "_Writer") -> None:
    result = jig.upload(board, image)
    write(f"{board} image {result.result}: {result.size} bytes, CRC32 {_crc(result.crc32)}\n")


def _flash(options: models.JigOptions, layout: models.Layout, jig: jig_client.JigClient) -> int:
    board = _required_kind(options)
    image = images.build(layout, board)  # before the jig is changed
    _idle_status(jig)
    jig.set_board(board)
    _upload(jig, board, image, sys.stderr.write)
    return _start_run(options, jig, board)


def _update(options: models.JigOptions, layout: models.Layout, jig: jig_client.JigClient) -> None:
    files = staging.program_files(layout)
    program_id = staging.program_id(files)
    status = jig.status()
    if status.program.id == program_id:
        if status.program.pending:
            update.wait_for_program(jig, program_id, status.boot)
        sys.stdout.write(f"program {program_id} is already running\n")
        return
    if status.run.in_progress:
        raise _Failure(models.ExitCode.RUN_IN_PROGRESS, "a run is in progress; nothing was changed")
    ours = update.boot_stage_version(layout)
    if ours is not None and ours != status.program.boot_stage:
        _say(f"warning: the jig has boot stage {status.program.boot_stage}, this folder has {ours}; "
             "only deploy.py (USB) replaces it")

    changed = update.changed_files(files, jig.update_listing())
    if options.dry_run:
        sys.stdout.write("".join(f"{path}\n" for path in changed))
        _say(f"program {program_id}: {len(changed)} of {len(files)} files would be sent")
        return
    update.install(jig, files, changed, program_id, status.boot, _say)
    sys.stdout.write(f"program {program_id} is running\n")


def _idle_status(jig: jig_client.JigClient) -> models.Status:
    status = jig.status()
    if status.run.in_progress:
        raise _Failure(models.ExitCode.RUN_IN_PROGRESS, "a run is in progress; nothing was changed")
    return status


def _start_run(options: models.JigOptions, jig: jig_client.JigClient, board: str | None) -> int:
    started = jig.run(options.action, board)
    if options.no_wait:
        sys.stdout.write(f"run {started.run} started\n")
        return models.ExitCode.OK
    _say(f"run {started.run} started, waiting")
    jig.wait_for_run(started.run, started.boot)
    return _output_report(options, jig, started)


#### Helpers ####

type _Writer = collections.abc.Callable[[str], object]


def _required_kind(options: models.JigOptions) -> str:
    if options.kind is None:
        raise _Failure(models.ExitCode.USAGE, "name the board: driver or controller")
    return options.kind


def _refusal_code(jig: jig_client.JigClient | None, error: jig_client.Refused) -> models.ExitCode:
    """A conflict because of a run in progress has its own code."""
    if jig is not None and error.status == 409:
        try:
            if jig.status().run.in_progress:
                return models.ExitCode.RUN_IN_PROGRESS
        except jig_client.JigError:
            pass
    return models.ExitCode.REFUSED


def _crc(value: int | str) -> str:
    return f"{value:08X}" if isinstance(value, int) else value


def _host(options: models.JigOptions, layout: models.Layout) -> str:
    """The jig's name or address, without ``http://`` and a trailing ``/``."""
    named = options.host or os.environ.get(constants.HOST_ENVIRONMENT_VARIABLE)
    if not named and layout.host_file.is_file():
        named = _read_host_file(layout)
    if not named:
        return constants.DEFAULT_HOST
    host = named.strip()
    if host.lower().startswith("http://"):
        host = host[len("http://"):]
    host = host.rstrip("/")
    found = _HOST_PATTERN.fullmatch(host)
    if not found or int(found.group(3) or 0) > _HIGHEST_PORT:
        raise _Failure(models.ExitCode.USAGE, f"{named!r} is not a host name or address (name[:port])")
    return host


def _read_host_file(layout: models.Layout) -> str:
    """Windows PowerShell writes text files as UTF-16 or with a byte order mark."""
    content = layout.host_file.read_bytes()
    encoding = next((name for mark, name in _HOST_FILE_ENCODINGS if content.startswith(mark)), "utf-8")
    try:
        return content.decode(encoding).strip()
    except UnicodeError:
        raise _Failure(models.ExitCode.USAGE, f"{layout.host_file} is not a text file with a host name") from None


def _say(message: str) -> None:
    print(message, file=sys.stderr)


def _report_error(code: models.ExitCode, message: str) -> int:
    _say(message)
    return code


#### Arguments ####

def _parse_arguments(arguments: list[str]) -> models.JigOptions:
    """Parse; a command line without a command is a ``report`` command line."""
    words = [word for index, word in enumerate(arguments)
             if not word.startswith("-") and (index == 0 or arguments[index - 1] not in _OPTIONS_WITH_VALUE)]
    if not words and not {"-h", "--help"} & set(arguments):
        arguments = ["report", *arguments]
    return models.JigOptions.model_validate(vars(_parser().parse_args(arguments)))


def _parser() -> argparse.ArgumentParser:
    # SUPPRESS: an option given before the command is not overwritten by the command's default.
    common = argparse.ArgumentParser(add_help=False, argument_default=argparse.SUPPRESS)
    common.add_argument("--host", help="name or address of the jig, optionally with :port")
    parser = argparse.ArgumentParser(
        prog="jig.py", description=_DESCRIPTION, epilog=_EPILOG, parents=[common],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", metavar="command")

    def add(name: str, summary: str) -> argparse.ArgumentParser:
        return commands.add_parser(
            name, help=summary, description=summary, parents=[common], argument_default=argparse.SUPPRESS)

    report = add("report", "print the last report (the default command)")
    report.add_argument("--json", dest="json_output", action="store_true", help="print the JSON document")
    report.add_argument("--save", metavar="FILE", help="also write what is printed to FILE")
    report.add_argument("--wait", action="store_true", help="wait for a run in progress")
    status = add("status", "show what the jig is doing and holds")
    status.add_argument("--json", dest="json_output", action="store_true", help="print the JSON document")
    board = add("board", "print the selected board, or select one (stored on the jig)")
    board.add_argument("kind", nargs="?", choices=constants.BOARDS, default=None)
    upload = add("upload", "build a board's firmware (or take FILE) and store it on the jig")
    upload.add_argument("kind", choices=constants.BOARDS)
    upload.add_argument("file", nargs="?", help=".hex or .bin to send instead of a fresh build")
    run = add("run", "start a run with the selected board, wait and print the report")
    run.add_argument("action", nargs="?", choices=constants.ACTIONS, default="both",
                     help="default: both (program and test)")
    run.add_argument("--no-wait", action="store_true", help="only start the run")
    flash = add("flash", "select the board, build, upload, run, and print the report")
    flash.add_argument("kind", choices=constants.BOARDS)
    flash.add_argument("--action", choices=constants.ACTIONS, help="default: both (program and test)")
    add("log", "print the jig's event log")
    add("restart", "restart the Pico")
    program = add("update", "send the program of this folder to the jig and restart into it")
    program.add_argument("--dry-run", action="store_true", help="only list the files that would be sent")
    assert set(commands.choices) == set(_COMMANDS)
    return parser


if __name__ == "__main__":
    sys.exit(main())
