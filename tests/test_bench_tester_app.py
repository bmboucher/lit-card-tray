"""The bench tester end to end on the fakes."""

from tester_firmware import board_set, config, manual, widgets
from tester_firmware.screens import animate_screen, brightness_row, slots_screen
from tests import bench_tester_fakes as fakes

WAKE, CHASE, STOP = 0, 2, 7


def _slot(number: int) -> tuple[int, int, int, int]:
    state = manual.ManualState()
    return slots_screen.SlotsScreen(state, brightness_row.BrightnessRow(state)).targets()[number]


def _animation_button(index: int) -> tuple[int, int, int, int]:
    row = brightness_row.BrightnessRow(manual.ManualState())
    return animate_screen.AnimateScreen(row).targets()[index]


def test_start_blanks_all_boards() -> None:
    rig = fakes.Rig(0x20)
    assert (0x30, b"\x81\x00") in rig.bus.writes
    assert rig.app.board_set.status_label() == "0x20 OK"


def test_tapping_slots_writes_the_registers() -> None:
    rig = fakes.Rig(0x20)
    rig.tap(_slot(5))
    rig.tap(_slot(17))
    assert rig.registers() == [255 if slot in (5, 17) else 0 for slot in range(24)]
    rig.tap(_slot(5))
    assert rig.registers()[5] == 0


def test_brightness_slider_drag_and_buttons() -> None:
    rig = fakes.Rig(0x20)
    rig.tap(_slot(0))
    left, top, width, _ = config.BRIGHTNESS_SLIDER_RECT
    rig.touch.point = (left + width // 2, top + 5)
    rig.tick()
    assert rig.registers()[0] == 128
    rig.touch.point = (left, 100)  # a drag stays with the slider outside its rectangle
    rig.tick()
    assert rig.registers()[0] == 1
    rig.touch.point = None
    rig.tick(config.RELEASE_TICKS)
    rig.tap(config.BRIGHTNESS_PLUS_RECT)
    assert rig.registers()[0] == 17
    rig.tap(config.BRIGHTNESS_MINUS_RECT)
    assert rig.registers()[0] == 1


def test_all_on_all_off_and_solo() -> None:
    rig = fakes.Rig(0x20)
    rig.tap(config.ALL_ON_RECT)
    assert rig.registers() == [255] * 24
    rig.tap(config.ALL_OFF_RECT)
    assert rig.registers() == [0] * 24
    rig.tap(config.SOLO_RECT)
    rig.tap(_slot(2))
    rig.tap(_slot(3))
    assert rig.registers() == [255 if slot == 3 else 0 for slot in range(24)]


def test_animation_runs_over_both_boards_and_stops_at_slots() -> None:
    rig = fakes.Rig(0x20, 0x21)
    rig.tap(_slot(4))
    rig.tap(config.ANIMATE_TAB_RECT)
    assert rig.registers()[4] == 255
    rig.tap(_animation_button(CHASE))
    rig.bus.writes.clear()
    rig.run_ms(250 * 30)
    assert rig.bus.frames(0x20) and rig.bus.frames(0x21)
    assert any(max(frame) == 255 for frame in rig.bus.frames(0x21))
    rig.tap(config.SLOTS_TAB_RECT)
    assert rig.registers(0x20) == [255 if slot == 4 else 0 for slot in range(24)]
    assert rig.registers(0x21) == [0] * 24
    rig.bus.writes.clear()
    rig.run_ms(3000)
    assert not rig.bus.writes


def test_stop_switches_off_and_brightness_scales_an_animation() -> None:
    rig = fakes.Rig(0x20)
    rig.tap(config.ANIMATE_TAB_RECT)
    rig.tap(_animation_button(WAKE))
    rig.tap(config.BRIGHTNESS_MINUS_RECT)
    assert max(rig.registers()) == 220 * 239 // 255
    rig.tap(_animation_button(STOP))
    assert rig.registers() == [0] * 24 and rig.app.running is None


def test_unchanged_frames_are_not_rewritten() -> None:
    rig = fakes.Rig(0x20)
    rig.tap(_slot(1))
    rig.bus.writes.clear()
    rig.lcd.clear()
    rig.run_ms(5000)
    assert not rig.bus.writes and not rig.lcd.texts and not rig.lcd.rects


def test_board_that_stops_answering_and_comes_back() -> None:
    rig = fakes.Rig(0x20)
    rig.tap(_slot(1))
    board = rig.bus.boards[0x20]
    board.present = False
    rig.run_ms(1100)
    assert rig.app.board_set.status_label() == "0x20 NO ANSWER"
    rig.tap(_slot(2))  # the loop goes on
    rig.run_ms(2000)
    board.present, board.registers = True, bytearray(24)
    rig.run_ms(1100)
    assert rig.registers()[1] == rig.registers()[2] == 255
    rig.run_ms(1000)
    assert rig.app.board_set.status_label() == "0x20 OK"


def test_nacked_frame_shows_no_answer_and_is_sent_again() -> None:
    rig = fakes.Rig(0x20)
    rig.bus.boards[0x20].acknowledged_limit = 3
    rig.tap(_slot(9))
    assert rig.app.board_set.status_label() == "0x20 NO ANSWER"
    rig.bus.boards[0x20].acknowledged_limit = None
    rig.run_ms(1100)
    assert rig.registers()[9] == 255 and rig.app.board_set.status_label() == "0x20 OK"


def test_restarted_board_is_rewritten() -> None:
    rig = fakes.Rig(0x20)
    rig.tap(_slot(7))
    rig.bus.boards[0x20].registers[:] = bytes(24)
    rig.run_ms(1000)
    assert rig.registers()[7] == 255
    assert rig.app.board_set.boards[0].status in (board_set.MISMATCH, board_set.OK)
    rig.run_ms(1100)
    assert rig.app.board_set.boards[0].status == board_set.OK


def test_no_board_then_one_appears() -> None:
    rig = fakes.Rig()
    assert rig.app.board_set.status_label() == "NO BOARD"
    rig.tap(_slot(0))
    rig.tap(config.ANIMATE_TAB_RECT)
    rig.tap(_animation_button(CHASE))
    rig.run_ms(1100)
    rig.bus.boards[0x20] = fakes.FakeBoard()
    rig.run_ms(1100)
    assert rig.app.board_set.status_label() == "0x20 OK" and max(rig.registers()) == 255


def test_rescan_and_selection_with_two_boards() -> None:
    rig = fakes.Rig(0x20)
    rig.bus.boards[0x21] = fakes.FakeBoard()
    rig.tap(config.STATUS_RECT)
    assert rig.app.board_set.status_label() == "0x21 OK 2/2"
    rig.tap(_slot(3))
    assert rig.registers(0x21)[3] == 255 and rig.registers(0x20)[3] == 0
    rig.tap(config.STATUS_RECT)
    assert rig.app.board_set.status_label() == "0x20 OK 1/2"
    rig.bus.boards[0x20].present = False
    rig.run_ms(1100)
    assert rig.app.board_set.status_label() == "0x20 NO ANSWER\n1/2"
    for line in rig.app.board_set.status_label().split("\n"):
        assert len(line) * 16 <= config.STATUS_RECT[2]
    assert widgets.contains(config.STATUS_RECT, 300, 20)
    rig.tap(config.STATUS_RECT)
    assert rig.app.board_set.status_label() == "0x21 OK"


def test_run_blanks_the_boards_when_interrupted() -> None:
    rig = fakes.Rig(0x20)
    rig.tap(config.ALL_ON_RECT)

    def interrupt() -> tuple[int, int] | None:
        raise KeyboardInterrupt

    rig.touch.read = interrupt
    try:
        rig.app.run()
    except KeyboardInterrupt:
        pass
    assert rig.registers() == [0] * 24
