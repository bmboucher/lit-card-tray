"""The bench tester's constants and its bus access against simulated boards."""

import pytest

from jig_firmware import driver_client
from tester_firmware import config, trays
from tests import bench_tester_fakes as fakes


def test_protocol_constants_match_the_jig() -> None:
    assert config.ADDRESSES == driver_client.ADDRESSES
    assert config.REGISTER_COUNT == driver_client.REGISTER_COUNT
    assert config.ALL_BOARDS_ADDRESS == driver_client.ALL_BOARDS_ADDRESS
    assert config.MASK_COMMAND == driver_client.MASK_COMMAND
    assert config.FILL_COMMAND == driver_client.FILL_COMMAND


def test_scan_write_read_and_blank() -> None:
    bus = fakes.FakeBus(0x23, 0x21)
    boards = trays.Trays(bus)
    assert boards.scan() == [0x21, 0x23]
    frame = bytes(range(24))
    boards.write_frame(1, frame)
    assert bus.boards[0x23].registers == frame
    assert bus.writes[-1] == (0x23, b"\x00" + frame)
    assert boards.read_registers(1) == frame
    boards.blank_all()
    assert bus.writes[-1] == (0x30, b"\x81\x00")
    assert boards.read_registers(1) == bytes(24)


def test_nacked_and_unanswered_writes_raise() -> None:
    bus = fakes.FakeBus(0x20)
    boards = trays.Trays(bus)
    boards.scan()
    bus.boards[0x20].acknowledged_limit = 10
    with pytest.raises(OSError, match="NACK after 10 of 25"):
        boards.write_frame(0, bytes(24))
    bus.boards[0x20].present = False
    with pytest.raises(OSError):
        boards.write_frame(0, bytes(24))
    with pytest.raises(OSError):
        boards.blank_all()
    with pytest.raises(ValueError):
        boards.write_frame(0, bytes(3))
