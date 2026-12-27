"""
The PC tools joined to the jig program: ``jig.py`` as a process, over loopback sockets, against the real server, app
and test suite on the simulated driver and controller boards.
"""

import collections.abc
import json
import pathlib
import socket
import threading
import time

import pytest

from jig_firmware import storage
from jig_tools import client
from tests import jig_fakes, jig_pico, jig_sim, jig_sim_controller


@pytest.fixture
def computer(tmp_path: pathlib.Path,
             monkeypatch: pytest.MonkeyPatch) -> collections.abc.Generator[jig_pico.Computer]:
    with jig_fakes.installed(monkeypatch):
        pico = jig_pico.Pico(tmp_path / "pico", monkeypatch, jig_sim.SimulatedJig())
        bench = jig_pico.Computer(tmp_path / "test_jig", pico)
        jig_pico.install(bench.layout, pico.root)
        (pico.root / "images" / "driver.bin").unlink()  # the tests upload it
        pico.power_up()
        try:
            yield bench
        finally:
            pico.stop()


def test_flash_both_boards_and_read_the_reports(computer: jig_pico.Computer, tmp_path: pathlib.Path) -> None:
    pico = computer.pico
    assert computer.run().code == 3

    flashed = computer.run("flash", "driver")
    assert flashed.code == 0, flashed.out + flashed.err
    assert flashed.out.startswith("Run 1, driver board, program and test, finished ")
    assert flashed.out.splitlines()[1:3] == ["Card tray driver board test jig", pico.app.report.summary()]
    assert "driver image stored" in flashed.err and "stored" not in flashed.out
    chip = pico.jig.board.chip
    assert bytes(chip.flash[:len(jig_sim.IMAGE)]) == jig_sim.IMAGE

    pico.jig.insert(jig_sim_controller.SimulatedControllerJig())
    flashed = computer.run("flash", "controller")
    assert flashed.code == 0, flashed.out + flashed.err
    assert flashed.out.startswith("Run 2, controller board, program and test, finished ")
    assert "Card tray controller board test jig\nRESULT: PASS" in flashed.out
    assert bytes(pico.jig.board.chip.flash[:len(jig_sim.CONTROLLER_IMAGE)]) == jig_sim.CONTROLLER_IMAGE

    # Reading, running again and sending what is there already write nothing.
    before, writes = pico.files(), storage.write_count
    assert computer.run().out.startswith("Run 2, ")
    saved = tmp_path / "report.json"
    document = computer.run("--json", "--save", str(saved))
    assert document.code == 0 and saved.read_bytes() == document.out.encode()
    assert json.loads(document.out)["checks"] and json.loads(document.out)["board"] == "controller"
    status = computer.run("status")
    assert status.code == 0 and "board             controller" in status.out and "slot a)" in status.out
    assert json.loads(computer.run("status", "--json").out)["history"][1]["result"] == "PASS"
    assert "run 2 finished: PASS" in computer.run("log").out
    assert computer.run("board").out == "controller\n"
    assert "unchanged" in computer.run("board", "controller").err
    assert computer.run("upload", "controller").out.startswith("controller image unchanged: ")
    again = computer.run("run", "test")
    assert again.code == 0 and again.out.startswith("Run 3, controller board, test only")
    assert computer.run("run", "program").code == 0
    assert pico.files() == before and storage.write_count == writes


def test_failed_checks_and_a_refused_button_press(computer: jig_pico.Computer) -> None:
    computer.pico.jig.pressed = True
    for _ in range(100):
        computer.pico.step()
    computer.pico.jig.pressed = False
    refused = computer.run()
    assert refused.code == 1 and "no board selected" in refused.out and "RESULT: ABORTED" in refused.out
    assert computer.run("run").code == 8

    faults = jig_sim.Faults()
    faults.stuck_low = {"L1"}
    computer.pico.jig.insert(jig_sim.SimulatedJig(faults))
    failed = computer.run("flash", "driver")
    assert failed.code == 1 and "RESULT: FAIL" in failed.out, failed.out + failed.err
    # The wrong board for the selection.
    computer.pico.jig.insert(jig_sim_controller.SimulatedControllerJig())
    wrong = computer.run("run")
    assert wrong.code == 1 and "RESULT: ABORTED" in wrong.out


def test_refusals_and_their_exit_codes(computer: jig_pico.Computer, tmp_path: pathlib.Path) -> None:
    refused = computer.run("run")
    assert refused.code == 8 and "no board is selected" in refused.err and refused.out == ""
    wrong = tmp_path / "other.bin"
    wrong.write_bytes(jig_sim.CONTROLLER_IMAGE)
    assert computer.run("upload", "driver", str(wrong)).code == 11
    assert computer.run("board", "toaster").code == 2

    assert computer.run("board", "driver").code == 0
    assert computer.run("run").code == 8  # no image
    assert computer.run("upload", "driver").code == 0
    assert computer.run("run", "--no-wait", hold=True).out == "run 1 started\n"
    for arguments in (("report",), ("flash", "driver"), ("run",), ("update",)):
        busy = computer.run(*arguments, hold=True)
        if arguments == ("update",):
            assert busy.code == 0, busy.err  # nothing to send
        else:
            assert busy.code == 4 and busy.out == "", busy.err
    waited = computer.run("report", "--wait")
    assert waited.code == 0 and waited.out.startswith("Run 1, "), waited.err


def test_unreachable_and_key_errors(computer: jig_pico.Computer) -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        closed = f"127.0.0.1:{listener.getsockname()[1]}"
    assert computer.run(host=closed).code == 5

    computer.set_key(bytes(32))
    for arguments in (("status",), ("upload", "driver"), ("update",)):
        refused = computer.run(*arguments)
        assert refused.code == 7 and refused.out == "", refused.err
    computer.layout.key_file.unlink()
    assert computer.run().code == 6


def test_a_restart_while_waiting_and_a_forged_answer(computer: jig_pico.Computer,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    pico = computer.pico
    assert computer.run("board", "driver").code == 0
    assert computer.run("upload", "driver").code == 0

    def power_cycle_once_queued() -> None:
        if pico.app.run_count:
            pico.power_up()

    lost = computer.run("run", hold=True, while_running=power_cycle_once_queued)
    assert lost.code == 9 and "restarted" in lost.err and lost.out == "", lost.err

    def forge(*fields: object) -> str:
        return "0" * 64

    monkeypatch.setattr(pico.app.authenticator, "sign_response", forge)
    forged = computer.run()
    assert forged.code == 9 and "do not trust" in forged.err and forged.out == ""


def test_requests_during_a_run(computer: jig_pico.Computer) -> None:
    pico = computer.pico
    pico.jig.insert(jig_sim_controller.SimulatedControllerJig())
    assert computer.run("board", "controller").code == 0
    assert computer.run("upload", "controller").code == 0
    pico.jig.real_s_per_ms = 0.0002
    jig = client.JigClient(f"127.0.0.1:{pico.port}", jig_pico.KEY)
    seen: list[str] = []
    refusals: list[int] = []

    def talk() -> None:
        while (status := jig.status()).run.state != "running":
            time.sleep(0.01)
        seen.append(status.run.state)
        for change in (lambda: jig.upload("controller", jig_sim.CONTROLLER_IMAGE + bytes(30000)),
                       lambda: jig.set_board("driver"), lambda: jig.put_file("jig_firmware/app.py", b"x")):
            try:
                change()
            except client.Refused as error:
                refusals.append(error.status)
        seen.append(jig.status().run.state)

    pico.jig.pressed = True
    before = pico.files()
    thread = threading.Thread(target=talk)
    thread.start()
    deadline = time.monotonic() + 60
    while thread.is_alive() and time.monotonic() < deadline:
        pico.step()
    thread.join(5)
    assert seen == ["running", "running"] and refusals == [409, 409, 409]
    assert pico.app.report.result() == "PASS", pico.app.report.text()
    assert pico.files() == before
