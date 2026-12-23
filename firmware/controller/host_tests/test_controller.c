/*
 * The whole behaviour against the model of the board, with time run the way main.c runs it. The model moves in
 * milliseconds. After CONTROLLER_SLEEP_IDLE the controller is stepped every millisecond; after
 * CONTROLLER_SLEEP_DOWN only on a 62.5 ms tick or a button edge, and its millisecond time advances only on
 * ticks. Every step also checks that the sleep asked for keeps the millisecond timer where one is needed.
 */
#include <string.h>

#include "check.h"
#include "config.h"
#include "controller.h"
#include "fake_hal.h"
#include "slots.h"

#define LIGHT_ROOM 100
#define DARK_BOX 900

static struct controller controller;
static bool button_down;

/* The processor's side of main.c. */
static struct {
    uint32_t now_ms;   /* the firmware's time, which stands still in power-down between ticks */
    uint32_t half_ms;  /* half milliseconds since the last tick */
    uint8_t ticks;
    bool powered_down;
    bool seen_button;
} mcu;

/* Situations in which a millisecond time base is needed, and how often each was met. */
enum need { NEED_WAKE, NEED_DRAW, NEED_RISING, NEED_BOOTING, NEED_BLANKING, NEED_PRESS, NEED_COUNT };

static unsigned need_seen[NEED_COUNT];
static unsigned need_broken[NEED_COUNT];

static void check_sleep(enum controller_sleep sleep)
{
    bool needs[NEED_COUNT];
    unsigned need;

    needs[NEED_WAKE] = controller.box.state == STATE_WAKE;
    needs[NEED_DRAW] = controller.box.state == STATE_DRAW;
    needs[NEED_RISING] = controller.power.phase == POWER_RISING;
    needs[NEED_BOOTING] = controller.power.phase == POWER_BOOTING;
    needs[NEED_BLANKING] = controller.power.phase == POWER_BLANKING;
    needs[NEED_PRESS] = button_busy(&controller.button);
    for (need = 0; need < NEED_COUNT; need++) {
        need_seen[need] += needs[need];
        need_broken[need] += needs[need] && sleep != CONTROLLER_SLEEP_IDLE;
    }
}

/* Steps until the controller asks to sleep and returns the kind of sleep. */
static enum controller_sleep step(void)
{
    struct controller_inputs inputs;
    enum controller_sleep sleep;
    int passes = 0;

    inputs.now_ms = mcu.now_ms;
    inputs.ticks = mcu.ticks;
    inputs.button_pressed = button_down;
    while ((sleep = controller_step(&controller, &inputs)) == CONTROLLER_RUN_AGAIN) {
        if (++passes > 10) {
            CHECK(!"the step never settles");
            break;
        }
    }
    check_sleep(sleep);
    mcu.powered_down = sleep == CONTROLLER_SLEEP_DOWN;
    return sleep;
}

static void run(uint32_t milliseconds)
{
    uint32_t index;

    for (index = 0; index < milliseconds; index++) {
        bool woken = !mcu.powered_down;

        fake_tick_ms();
        if (!mcu.powered_down) {
            mcu.now_ms++;
        }
        mcu.half_ms += 2;
        if (mcu.half_ms >= 125) {
            mcu.half_ms -= 125;
            mcu.ticks++;
            if (mcu.powered_down) {
                mcu.now_ms += 62u + (mcu.ticks & 1u);
            }
            woken = true;
        }
        if (button_down != mcu.seen_button) {
            mcu.seen_button = button_down;
            woken = true;
        }
        if (woken) {
            (void)step();
        }
    }
}

static void check_sleep_results(void)
{
    unsigned need;

    for (need = 0; need < NEED_COUNT; need++) {
        CHECK(need_seen[need] > 0);
        CHECK_EQ(need_broken[need], 0);
    }
}

static void press(uint32_t held_ms)
{
    button_down = true;
    run(held_ms);
    button_down = false;
    run(60);
}

static void start(uint8_t jumpers)
{
    fake_reset();
    fake.light_reading = LIGHT_ROOM;
    fake.jumpers = jumpers;
    button_down = false;
    memset(&mcu, 0, sizeof mcu);
    controller_init(&controller, 12345u, 0);
}

static void close_lid(void)
{
    fake.light_reading = DARK_BOX;
    run(CONFIG_DARK_HOLD_MS + 5000);
}

static void shown_slots(uint8_t lit[BOARD_SLOT_COUNT])
{
    unsigned slot;

    for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
        lit[slot] = fake.registers[slot / 24][slot % 24] != 0;
    }
}

static void test_cycle(void)
{
    uint8_t first[BOARD_SLOT_COUNT];
    uint8_t again[BOARD_SLOT_COUNT];

    start(0);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    run(2000);
    CHECK(fake_lit_slots() > 0);
    run(CONFIG_WAKE_TIMEOUT_MS);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    run(3000);
    CHECK_EQ(controller.power.phase, POWER_OFF);
    CHECK_EQ(fake_lit_slots(), 0);
    CHECK_EQ(step(), CONTROLLER_SLEEP_DOWN);

    press(100);
    CHECK_EQ(controller.box.state, STATE_DRAW);
    run(CONFIG_DRAW_MS + 500);
    CHECK_EQ(controller.box.state, STATE_SHOW);
    CHECK_EQ(fake_lit_slots(), 10);
    CHECK_EQ(fake.saves, 1);
    CHECK_EQ(fake.saved_random, controller.rng.state);
    shown_slots(first);

    /* Short press: dark and asleep, selection kept; the next press shows the same ten. */
    press(100);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    run(3000);
    CHECK_EQ(fake_lit_slots(), 0);
    press(100);
    run(1000);
    CHECK_EQ(controller.box.state, STATE_SHOW);
    shown_slots(again);
    CHECK(memcmp(first, again, sizeof first) == 0);

    /* Ten minutes, then the same ten again. */
    run(CONFIG_SHOW_TIMEOUT_MS);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    press(100);
    run(3000);
    shown_slots(again);
    CHECK(memcmp(first, again, sizeof first) == 0);

    /* Long press: acts while held, and the release does nothing. */
    button_down = true;
    run(CONFIG_LONG_PRESS_MS + 40);
    CHECK_EQ(controller.box.state, STATE_DRAW);
    button_down = false;
    run(100);
    CHECK_EQ(controller.box.state, STATE_DRAW);
    run(CONFIG_DRAW_MS + 100);
    shown_slots(again);
    CHECK_EQ(fake_lit_slots(), 10);
    CHECK(memcmp(first, again, sizeof first) != 0);
    CHECK_EQ(fake.violations, 0);
}

static void test_lid(void)
{
    unsigned reads;

    start(0);
    run(500);
    press(100);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    press(100);
    run(CONFIG_DRAW_MS + 3000);
    CHECK_EQ(controller.box.state, STATE_SHOW);

    /* Lid closed while lit: the sensor is not read until the show times out. */
    fake.light_reading = DARK_BOX;
    reads = fake.light_reads;
    run(60000);
    CHECK_EQ(fake.light_reads, reads);
    CHECK_EQ(controller.box.state, STATE_SHOW);
    run(CONFIG_SHOW_TIMEOUT_MS);
    CHECK_EQ(controller.box.state, STATE_CLOSED);
    CHECK_EQ(controller.pick_count, 0);
    CHECK(!controller.box.has_selection);
    CHECK_EQ(controller.power.phase, POWER_OFF);

    /* Two samples a second while closed. */
    reads = fake.light_reads;
    run(10000);
    CHECK(fake.light_reads - reads >= 19 && fake.light_reads - reads <= 21);
    CHECK_EQ(controller.box.state, STATE_CLOSED);

    /* Light rising wakes it; jumpers are read again. */
    fake.jumpers = 20;
    fake.light_reading = LIGHT_ROOM;
    run(700);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    CHECK_EQ(controller.count, 20);
    CHECK_EQ(fake.violations, 0);
}

static void test_dark_hold(void)
{
    start(0);
    run(500);
    press(100);
    fake.light_reading = DARK_BOX;
    run(CONFIG_DARK_HOLD_MS - 2000);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    /* A press restarts the hold: draw, then back to idle. */
    press(100);
    run(CONFIG_DRAW_MS + 500);
    press(100);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    run(CONFIG_DARK_HOLD_MS - 500);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    run(3000);
    CHECK_EQ(controller.box.state, STATE_CLOSED);
}

/* In a dark room the button wakes the box, and that press does nothing else, however long it is. */
static void test_press_in_closed(void)
{
    start(0);
    run(500);
    press(100);
    close_lid();
    CHECK_EQ(controller.box.state, STATE_CLOSED);
    button_down = true;
    run(2000);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    button_down = false;
    run(200);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    CHECK(fake_lit_slots() > 0);
    run(CONFIG_WAKE_TIMEOUT_MS);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    CHECK_EQ(fake.saves, 0);

    close_lid();
    press(100);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    CHECK_EQ(fake.violations, 0);
}

static void test_press_during_switch_off(void)
{
    static const uint32_t delays[] = { 0, 5, 30, 200, 600, 1200, 1600 };
    unsigned index;

    for (index = 0; index < sizeof delays / sizeof delays[0]; index++) {
        start(0);
        run(500);
        press(100); /* to IDLE, which starts the switch-off */
        run(delays[index]);
        press(100);
        CHECK_EQ(controller.box.state, STATE_DRAW);
        run(3000 + CONFIG_DRAW_MS);
        CHECK_EQ(controller.box.state, STATE_SHOW);
        CHECK_EQ(fake_lit_slots(), 10);
        CHECK_EQ(fake.violations, 0);
    }
}

static void test_missing_driver_board(void)
{
    start(0);
    fake.missing_boards = 1u << 0;
    run(2000);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    CHECK(fake.status_led);
    press(100);
    press(100);
    run(CONFIG_DRAW_MS + 2000);
    CHECK_EQ(controller.box.state, STATE_SHOW);
    CHECK(fake_lit_slots() <= 10);
    CHECK(fake.frames > 0);

    /* No driver board at all, and a rail that does not come up: the states still move on. */
    start(0);
    fake.missing_boards = POWER_ALL_BOARDS;
    run(CONFIG_WAKE_TIMEOUT_MS + 2000);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    start(0);
    fake.rail_broken = true;
    run(CONFIG_WAKE_TIMEOUT_MS + 2000);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    CHECK(!fake.status_led);
    CHECK_EQ(fake.violations, 0);
}

/* A press that spans a state change, through the whole controller. */
static void test_press_across_states(void)
{
    start(0);
    run(500);
    press(100);
    press(100);
    CHECK_EQ(controller.box.state, STATE_DRAW);
    /* Held from the selection animation into SHOW: the slots stay lit. */
    while (!controller.timer_started) {
        run(10);
    }
    run(controller.state_start_ms + CONFIG_DRAW_MS - mcu.now_ms - 200);
    CHECK_EQ(controller.box.state, STATE_DRAW);
    press(500);
    run(500);
    CHECK_EQ(controller.box.state, STATE_SHOW);
    CHECK_EQ(fake_lit_slots(), 10);

    /* Pressed just before the ten minutes end, released after: stays dark. */
    run(controller.state_start_ms + CONFIG_SHOW_TIMEOUT_MS - mcu.now_ms - 200);
    CHECK_EQ(controller.box.state, STATE_SHOW);
    press(400);
    run(2000);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    CHECK_EQ(fake.saves, 1);
}

static void test_counts_in_use(void)
{
    static const uint8_t values[] = { 0, 1, 9, 10, 11, 143, 144, 145, 255 };
    unsigned index;

    for (index = 0; index < sizeof values; index++) {
        uint8_t count = slots_in_use(values[index]);
        unsigned outside = 0;
        unsigned step;
        unsigned slot;

        start(values[index]);
        run(500);
        press(100);
        press(100);
        for (step = 0; step < 100; step++) {
            run(50);
            for (slot = count; slot < BOARD_SLOT_COUNT; slot++) {
                outside += fake.registers[slot / 24][slot % 24] != 0;
            }
        }
        CHECK_EQ(outside, 0);
        CHECK_EQ(fake_lit_slots(), count < 10 ? count : 10);
    }
}

int main(void)
{
    test_cycle();
    test_lid();
    test_dark_hold();
    test_press_in_closed();
    test_press_during_switch_off();
    test_missing_driver_board();
    test_press_across_states();
    test_counts_in_use();
    check_sleep_results();
    CHECK_FINISH();
}
