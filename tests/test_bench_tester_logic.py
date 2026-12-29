"""Animations, manual state, layout and gestures of the bench tester."""

import itertools

import pytest

from tester_firmware import animations, config, gestures, manual, widgets
from tester_firmware.screens import animate_screen, brightness_row, slots_screen, top_bar


def _frame(animation: animations.Animation, elapsed_ms: int, count: int = 24) -> list[int]:
    frame = bytearray(b"\x07" * count)
    animation.render(frame, elapsed_ms)
    return list(frame)


def _lit(frame: list[int]) -> dict[int, int]:
    return {slot: value for slot, value in enumerate(frame) if value}


def _scramble(value: int) -> int:
    """``scramble`` of animation.c."""
    value = ((value ^ (value >> 7)) * 0x2993) % 65536
    value = ((value ^ (value >> 5)) * 0xE877) % 65536
    return value ^ (value >> 9)


@pytest.mark.parametrize("name", config.ANIMATION_NAMES)
@pytest.mark.parametrize("count", [0, 24, 48, 192])
def test_every_animation_fills_exactly_the_frame(name: str, count: int) -> None:
    animation = animations.create(name, 1234)
    for elapsed_ms in range(0, 20_000, 130):
        frame = bytearray(count)
        animation.render(frame, elapsed_ms)
        assert len(frame) == count
        assert count == 0 or name == "BREATHE" or any(frame)


def test_wake_frames_of_the_c_code() -> None:
    wake = animations.create("WAKE", 0)
    assert _lit(_frame(wake, 0)) == {0: 220, 23: 130, 22: 75, 21: 42, 20: 22, 19: 10}
    assert _lit(_frame(wake, 95)) == {3: 220, 2: 130, 1: 75, 0: 42, 23: 22, 22: 10}
    assert _lit(_frame(wake, 30 * 50, 48)) == {2: 220, 1: 130, 0: 75, 47: 42, 46: 22, 45: 10}


def test_draw_frames_of_the_c_code_and_distinct_picks() -> None:
    draw = animations.Draw(77)
    for elapsed_ms, step in ((0, 0), (89, 0), (90, 1), (1799, 19)):
        frame = _frame(draw, elapsed_ms)
        expected = {_scramble((draw.shuffle_seed + step * 10 + index) % 65536) % 24: 90 for index in range(10)}
        assert _lit(frame) == expected
    assert len(set(draw.picks)) == 10 and max(draw.picks) < 24
    assert _lit(_frame(draw, 1800)) == {draw.picks[0]: 180}
    assert _lit(_frame(draw, 2100)) == dict.fromkeys(draw.picks[:3], 180)
    first_picks = list(draw.picks)
    assert _lit(_frame(draw, 6599)) == dict.fromkeys(first_picks, 180)
    _frame(draw, 6600)
    assert draw.picks != first_picks and len(set(draw.picks)) == 10


def test_draw_picks_over_all_slots_and_repeats_with_its_seed() -> None:
    for count in (5, 24, 192):
        draw, again = animations.Draw(3), animations.Draw(3)
        for round_number in range(20):
            _frame(draw, round_number * 6600, count)
            _frame(again, round_number * 6600, count)
            assert draw.picks == again.picks
            assert len(set(draw.picks)) == min(10, count) and max(draw.picks) < count


def test_scramble_vector_worked_by_hand() -> None:
    # 1 -> 0x2993 -> (0x2993 ^ 0x014C) * 0xE877 mod 2**16 = 0x17A9 -> 0x17A9 ^ 0x000B = 0x17A2; slot 0x17A2 % 24 = 2.
    assert _scramble(1) == 0x17A2
    draw = animations.Draw(1)
    frame = bytearray(24)
    draw.render(frame, 0)
    draw.shuffle_seed = 1
    draw.render(frame, 0)
    assert frame[2] == 90


def test_chase_breathe_gradient_odd_even_and_sparkle() -> None:
    chase = animations.create("CHASE", 0)
    assert _lit(_frame(chase, 249)) == {0: 255}
    assert _lit(_frame(chase, 250 * 25)) == {1: 255}

    breathe = animations.create("BREATHE", 0)
    assert [_frame(breathe, elapsed_ms)[5] for elapsed_ms in (0, 1000, 2000, 3000, 4000)] == [0, 127, 255, 127, 0]

    ramp = _frame(animations.create("GRADIENT", 0), 0, 48)
    assert ramp[:24] == ramp[24:] and ramp[0] == 1 and ramp[23] == 255
    assert all(low <= high for low, high in itertools.pairwise(ramp[:24]))

    odd_even = animations.create("ODD/EVEN", 0)
    assert _lit(_frame(odd_even, 0)) == dict.fromkeys(range(0, 24, 2), 255)
    assert _lit(_frame(odd_even, 500)) == dict.fromkeys(range(1, 24, 2), 255)

    sparkle = animations.create("SPARKLE", 9)
    first = _frame(sparkle, 0, 48)
    assert _frame(sparkle, 79, 48) == first and _frame(sparkle, 80, 48) != first
    assert 1 <= len(_lit(first)) <= 8


def test_scaling_keeps_nonzero_values_nonzero() -> None:
    assert animations.scaled(0, 255) == 0
    assert animations.scaled(1, 1) == 1
    assert animations.scaled(200, 128) == 100
    assert animations.scaled(255, 255) == 255


def test_manual_state() -> None:
    state = manual.ManualState()
    frame = bytearray(24)
    state.tap(0x20, 3)
    state.tap(0x20, 5)
    state.tap(0x20, 3)
    state.frame_into(0x20, frame)
    assert _lit(list(frame)) == {5: 255}
    state.tap(0x20, 6)
    state.set_brightness(100)
    state.frame_into(0x20, frame)
    assert _lit(list(frame)) == {5: 100, 6: 100}
    state.set_brightness(0)
    assert state.brightness == 1
    state.set_brightness(900)
    assert state.brightness == 255

    state.all_on(0x21)
    state.toggle_solo()
    state.tap(0x20, 6)
    state.frame_into(0x20, frame)
    assert _lit(list(frame)) == {6: 255}
    assert not any(state.is_lit(0x21, slot) for slot in range(24))
    state.tap(0x20, 7)
    assert state.is_lit(0x20, 7) and not state.is_lit(0x20, 6)
    state.tap(0x20, 7)
    assert not state.is_lit(0x20, 7)

    state.all_on(0x20)
    assert all(state.is_lit(0x20, slot) for slot in range(24))
    state.all_off(0x20)
    assert not any(state.is_lit(0x20, slot) for slot in range(24))


def test_layout_targets_are_large_inside_and_apart() -> None:
    state = manual.ManualState()
    row = brightness_row.BrightnessRow(state)
    top = top_bar.TopBar().targets()
    for screen_targets in (slots_screen.SlotsScreen(state, row).targets(), animate_screen.AnimateScreen(row).targets()):
        targets = top + screen_targets
        for left, upper, width, height in targets:
            assert width >= 36 and height >= 36
            assert left >= 0 and upper >= 0 and left + width <= 480 and upper + height <= 320
        for first, second in itertools.combinations(targets, 2):
            apart_sideways = first[0] + first[2] <= second[0] or second[0] + second[2] <= first[0]
            apart_upright = first[1] + first[3] <= second[1] or second[1] + second[3] <= first[1]
            assert apart_sideways or apart_upright, (first, second)


def test_slider_values() -> None:
    slider = widgets.Slider(config.BRIGHTNESS_SLIDER_RECT)
    left, _, width, _ = config.BRIGHTNESS_SLIDER_RECT
    assert slider.value_at(0) == slider.value_at(left) == 1
    assert slider.value_at(left + width - 1) == slider.value_at(479) == 255


def test_gestures_down_drag_up_and_a_missed_sample() -> None:
    reader = gestures.GestureReader()
    samples = [None, (5, 5), (5, 5), (9, 5), None, (9, 5), None, None, None]
    events = [reader.update(sample) for sample in samples]
    assert [(event.kind, event.x, event.y) if event else None for event in events] == [
        None, ("down", 5, 5), None, ("drag", 9, 5), None, None, None, ("up", 9, 5), None]
