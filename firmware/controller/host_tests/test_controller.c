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

#define LIGHT_ROOM 100
#define DARK_BOX 900
#define RESET_FLAGS 0x21

/* Readings of BAT_SENSE and USB_SENSE. */
#define CELL_LOW 500     /* 3.23 V */
#define CELL_BETWEEN 530 /* 3.42 V */
#define CELL_OK 543      /* 3.50 V */
#define CELL_GOOD 589    /* 3.80 V, 40 %, 10 slots */
#define CELL_FULL 660    /* 4.26 V, 24 slots */
#define CHARGER_IN 775   /* 5 V */
#define GAUGE_LIT (10 * BOARD_DRIVER_COUNT)
/* Long enough for the eight samples that lock or release, and for the two that see the charger. */
#define RUN_OF_EIGHT_MS 4600
#define CHARGER_MS 1200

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
enum need { NEED_WAKE, NEED_DRAW, NEED_RISING, NEED_BOOTING, NEED_BLANKING, NEED_PRESS, NEED_GAUGE, NEED_COUNT };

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
    needs[NEED_GAUGE] = controller.box.state == STATE_BATTERY;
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

static void start_with(uint16_t battery_reading, uint16_t charger_reading)
{
    fake_reset();
    fake.battery_reading = battery_reading;
    fake.charger_reading = charger_reading;
    fake.light_reading = LIGHT_ROOM;
    button_down = false;
    memset(&mcu, 0, sizeof mcu);
    controller_init(&controller, 12345u, 0, RESET_FLAGS);
}

static void start(void)
{
    start_with(0, 0);
}

/*
 * The firmware's number of slots in use is a constant of the build; here it is replaced after the start.
 * test_slot_setting.c tests a build with another constant.
 */
static void use_slots(uint8_t count)
{
    controller.count = count;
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

    start();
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

    start();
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

    /* Light rising wakes it. */
    fake.light_reading = LIGHT_ROOM;
    run(700);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    CHECK_EQ(fake.violations, 0);
}

static void test_dark_hold(void)
{
    start();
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
    start();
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
        start();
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
    start();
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
    start();
    fake.missing_boards = POWER_ALL_BOARDS;
    run(CONFIG_WAKE_TIMEOUT_MS + 2000);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    start();
    fake.rail_broken = true;
    run(CONFIG_WAKE_TIMEOUT_MS + 2000);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    CHECK(!fake.status_led);
    CHECK_EQ(fake.violations, 0);
}

/* A press that spans a state change, through the whole controller. */
static void test_press_across_states(void)
{
    start();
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
    static const uint8_t counts[] = { 1, 9, 10, 11, 143, 144 };
    unsigned index;

    for (index = 0; index < sizeof counts; index++) {
        uint8_t count = counts[index];
        unsigned outside = 0;
        unsigned step;
        unsigned slot;

        start();
        use_slots(count);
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

static void test_boot_report(void)
{
    start();
    CHECK_EQ(controller.count, CONFIG_SLOTS_IN_USE);
    CHECK_EQ(fake.boot_logs, 1);
    CHECK_EQ(fake.boot_version, CONFIG_FIRMWARE_VERSION);
    CHECK_EQ(fake.boot_count, CONFIG_SLOTS_IN_USE);
    CHECK_EQ(fake.boot_reset_flags, RESET_FLAGS);
    CHECK_EQ(fake.state_logs, 1);
    CHECK_EQ(fake.last_state, STATE_WAKE);
    CHECK_EQ(fake.last_count, CONFIG_SLOTS_IN_USE);
    run(1000);
    CHECK_EQ(fake.boot_logs, 1);
}

static void check_button_log(unsigned index, uint8_t number, bool pressed)
{
    CHECK_EQ(fake.buttons[index].number, number);
    CHECK_EQ(fake.buttons[index].pressed, pressed);
}

static void test_button_reports(void)
{
    start();
    run(500);
    press(100);
    CHECK_EQ(fake.button_logs, 2);
    check_button_log(0, 1, true);
    check_button_log(1, 1, false);

    /* A long press: its release makes no event but is still reported. */
    press(CONFIG_LONG_PRESS_MS + 200);
    CHECK_EQ(fake.button_logs, 4);
    check_button_log(2, 1, true);
    check_button_log(3, 1, false);
}

/* The situations to start from. IDLE_SELECTED has ten slots picked and dark. */
enum place { AT_WAKE, AT_IDLE, AT_IDLE_SELECTED, AT_DRAW, AT_SHOW, AT_GAUGE, AT_CLOSED };

static void double_tap(void)
{
    press(100);
    press(100);
}

/* Brings a freshly started box with a good battery into the given situation and lets the rail settle. */
static void reach(enum place place)
{
    start_with(CELL_GOOD, 0);
    run(1000);
    if (place == AT_WAKE) {
        return;
    }
    press(100); /* IDLE */
    run(3000);
    if (place == AT_DRAW || place == AT_SHOW || place == AT_IDLE_SELECTED) {
        press(100);
        run(place == AT_DRAW ? 1000 : CONFIG_DRAW_MS + 1000);
    }
    if (place == AT_IDLE_SELECTED) {
        press(100);
        run(3000);
    }
    if (place == AT_GAUGE) {
        double_tap();
        run(1000);
    }
    if (place == AT_CLOSED) {
        close_lid();
    }
}

static void test_gauge(void)
{
    static const struct {
        enum place from;
        enum box_state back;
        bool selection;
    } table[] = {
        { AT_WAKE, STATE_IDLE, false },
        { AT_IDLE, STATE_IDLE, false }, /* the selection that the first tap drew is dropped */
        { AT_IDLE_SELECTED, STATE_IDLE, true },
        { AT_SHOW, STATE_SHOW, true },
    };
    unsigned index;

    for (index = 0; index < sizeof table / sizeof table[0]; index++) {
        uint8_t picks[BOARD_PICK_COUNT];
        bool had_picks;

        reach(table[index].from);
        had_picks = controller.box.has_selection;
        memcpy(picks, controller.picks, sizeof picks);
        double_tap();
        CHECK_EQ(controller.box.state, STATE_BATTERY);
        run(1000);
        CHECK_EQ(fake_lit_slots(), GAUGE_LIT);
        CHECK_EQ(fake.registers[0][9], CONFIG_BATTERY_BRIGHTNESS);
        CHECK_EQ(fake.registers[5][9], CONFIG_BATTERY_BRIGHTNESS);
        CHECK_EQ(fake.registers[5][10], 0);
        CHECK_EQ(controller.box.has_selection, table[index].selection);

        /* It stays for its time and then goes back. */
        run(CONFIG_BATTERY_SHOW_MS - 1500);
        CHECK_EQ(controller.box.state, STATE_BATTERY);
        run(1500);
        CHECK_EQ(controller.box.state, table[index].back);
        run(3000);
        if (table[index].back == STATE_SHOW) {
            CHECK_EQ(fake_lit_slots(), 10);
        } else {
            CHECK_EQ(fake_lit_slots(), 0);
            CHECK_EQ(controller.power.phase, POWER_OFF);
            CHECK_EQ(step(), CONTROLLER_SLEEP_DOWN);
        }
        if (had_picks) {
            CHECK(memcmp(picks, controller.picks, sizeof picks) == 0);
        } else {
            CHECK_EQ(controller.pick_count, 0);
        }
        CHECK_EQ(fake.violations, 0);
    }
}

/* With the rail up, the LEDs go dark at the first release and the gauge is there as soon as the second press. */
static void test_gauge_at_once(void)
{
    static const enum place from[] = { AT_WAKE, AT_SHOW };
    unsigned index;

    for (index = 0; index < sizeof from / sizeof from[0]; index++) {
        reach(from[index]);
        press(100);
        CHECK_EQ(controller.box.state, STATE_IDLE);
        run(CONFIG_DOUBLE_TAP_MS - 100);
        CHECK_EQ(fake_lit_slots(), 0);
        CHECK(fake.rail_switch);
        CHECK_EQ(controller.power.phase, POWER_ON);
        button_down = true;
        run(CONFIG_DEBOUNCE_MS + 2);
        CHECK_EQ(controller.box.state, STATE_BATTERY);
        CHECK_EQ(fake_lit_slots(), GAUGE_LIT);
        /* Held, the second press does nothing more. */
        run(CONFIG_LONG_PRESS_MS + 500);
        CHECK_EQ(controller.box.state, STATE_BATTERY);
        button_down = false;
        run(100);
        CHECK_EQ(controller.box.state, STATE_BATTERY);
        CHECK_EQ(fake.violations, 0);
    }

    /* A second press that comes too late is an ordinary one. */
    reach(AT_WAKE);
    press(100);
    run(CONFIG_DOUBLE_TAP_MS);
    press(100);
    CHECK_EQ(controller.box.state, STATE_DRAW);
}

static void test_presses_on_the_gauge(void)
{
    reach(AT_GAUGE);
    press(100);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    /* The next tap follows closely: it does not bring the gauge back, and does nothing else. */
    press(100);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    run(3000);
    CHECK_EQ(fake_lit_slots(), 0);
    CHECK_EQ(controller.power.phase, POWER_OFF);

    reach(AT_GAUGE);
    press(CONFIG_LONG_PRESS_MS + 100);
    CHECK_EQ(controller.box.state, STATE_DRAW);
    run(CONFIG_DRAW_MS + 1000);
    CHECK_EQ(controller.box.state, STATE_SHOW);
    CHECK_EQ(fake_lit_slots(), 10);

    /* The press that wakes a closed box is not the first half of a double tap. */
    reach(AT_CLOSED);
    double_tap();
    CHECK_EQ(controller.box.state, STATE_WAKE);
    CHECK_EQ(fake.violations, 0);
}

static void test_gauge_value(void)
{
    /* The value is the one from before the LEDs loaded the battery, and it is fixed while shown. */
    reach(AT_SHOW);
    fake.battery_reading = CELL_BETWEEN;
    run(2000);
    double_tap();
    run(500);
    CHECK_EQ(fake_lit_slots(), GAUGE_LIT);
    fake.battery_reading = CELL_FULL;
    fake.charger_reading = CHARGER_IN; /* would take 100 mV off a value worked out now */
    run(2000);
    CHECK(controller.battery.charging);
    CHECK_EQ(controller.gauge_slots, 10);
    CHECK(fake_lit_slots() == GAUGE_LIT || fake_lit_slots() == GAUGE_LIT - BOARD_DRIVER_COUNT);

    /* All 24 registers of each board when full, also with few slots in use. */
    start_with(CELL_FULL, 0);
    use_slots(5);
    run(1000);
    double_tap();
    run(1000);
    CHECK_EQ(fake_lit_slots(), BOARD_SLOT_COUNT);

    /* While charging, the top slot of the gauge blinks. */
    start_with(CELL_GOOD, CHARGER_IN);
    run(2000);
    double_tap();
    run(200);
    CHECK_EQ(controller.box.state, STATE_BATTERY);
    {
        unsigned most = controller.gauge_slots * BOARD_DRIVER_COUNT;
        unsigned on = 0;
        unsigned off = 0;
        unsigned step_index;

        CHECK(controller.gauge_slots > 1 && controller.gauge_slots < 10); /* 100 mV less than resting */
        for (step_index = 0; step_index < 40; step_index++) {
            run(100);
            on += fake_lit_slots() == most;
            off += fake_lit_slots() == most - BOARD_DRIVER_COUNT;
        }
        CHECK_EQ(on + off, 40);
        CHECK(on >= 15 && off >= 15);
    }
    CHECK_EQ(fake.violations, 0);
}

/* Without a battery a double tap is two ordinary presses, and the box sleeps as soon as before. */
static void test_no_battery(void)
{
    static const uint16_t open_readings[] = { 0, 1, 2 };
    unsigned index;

    for (index = 0; index < sizeof open_readings / sizeof open_readings[0]; index++) {
        start_with(open_readings[index], 0);
        run(1000);
        button_down = true;
        run(100);
        button_down = false;
        /* Just past the debouncing of the release, the switch-off has started. */
        run(CONFIG_DEBOUNCE_MS + 2);
        CHECK(!button_busy(&controller.button));
        CHECK_EQ(controller.power.phase, POWER_BLANKING);
        run(30);
        press(100);
        CHECK_EQ(controller.box.state, STATE_DRAW);
        run(CONFIG_DRAW_MS + 20000);
        CHECK_EQ(controller.box.state, STATE_SHOW);
        CHECK_EQ(fake_lit_slots(), 10);
    }
}

static void check_locked(void)
{
    CHECK_EQ(controller.box.state, STATE_LOCKOUT);
    CHECK_EQ(fake.last_state, STATE_LOCKOUT);
    CHECK(!controller.box.has_selection);
    CHECK_EQ(controller.pick_count, 0);
    CHECK_EQ(fake_lit_slots(), 0);
    CHECK_EQ(controller.power.phase, POWER_OFF);
    CHECK(!fake.rail_switch && !fake.light_power && !fake.status_led);
    CHECK_EQ(step(), CONTROLLER_SLEEP_DOWN);
}

static void test_lockout(void)
{
    /*
     * The situation to start from, what is done just before the sample that locks, and the state that the lock
     * then finds. The animations are shorter than the run of samples, so they are started after seven of them.
     */
    static const struct {
        enum place from;
        unsigned taps;
        enum box_state found;
    } table[] = {
        { AT_WAKE, 0, STATE_WAKE },  { AT_IDLE, 1, STATE_DRAW },     { AT_SHOW, 0, STATE_SHOW },
        { AT_WAKE, 2, STATE_BATTERY }, { AT_IDLE_SELECTED, 0, STATE_IDLE }, { AT_CLOSED, 0, STATE_CLOSED },
    };
    unsigned index;

    for (index = 0; index < sizeof table / sizeof table[0]; index++) {
        enum box_state found;
        unsigned reads;
        unsigned states;
        unsigned tap;

        reach(table[index].from);
        fake.battery_reading = CELL_LOW;
        while (controller.battery.low_count < CONFIG_BATTERY_FILTER_SAMPLES - 1u) {
            run(10);
        }
        for (tap = 0; tap < table[index].taps; tap++) {
            press(100);
        }
        do {
            found = controller.box.state;
            run(1);
        } while (controller.box.state != STATE_LOCKOUT);
        CHECK_EQ(found, table[index].found);
        run(3000);
        check_locked();

        /* Neither light and dark nor any press leaves it, and the sensor is not read. */
        reads = fake.light_reads;
        states = fake.state_logs;
        fake.light_reading = DARK_BOX;
        run(2000);
        press(100);
        fake.light_reading = LIGHT_ROOM;
        run(1000);
        double_tap();
        press(CONFIG_LONG_PRESS_MS + 500);
        run(CONFIG_SHOW_TIMEOUT_MS);
        check_locked();
        CHECK_EQ(fake.light_reads, reads);
        CHECK_EQ(fake.state_logs, states);
        CHECK_EQ(fake.violations, 0);
    }
}

static void test_lockout_release(void)
{
    /* The charger releases it: with the lid open the box wakes. */
    reach(AT_SHOW);
    fake.battery_reading = CELL_LOW;
    run(RUN_OF_EIGHT_MS + 3000);
    check_locked();
    fake.charger_reading = CHARGER_IN;
    run(CHARGER_MS);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    run(1000);
    CHECK(fake_lit_slots() > 0);

    /* Unplugged, it locks again at once. */
    fake.charger_reading = 0;
    run(CHARGER_MS);
    CHECK_EQ(controller.box.state, STATE_LOCKOUT);
    run(3000);
    check_locked();

    /* With the lid closed it stays dark. */
    fake.light_reading = DARK_BOX;
    fake.charger_reading = CHARGER_IN;
    run(CHARGER_MS + 2000);
    CHECK_EQ(controller.box.state, STATE_CLOSED);
    CHECK_EQ(fake_lit_slots(), 0);
    CHECK_EQ(controller.power.phase, POWER_OFF);
    fake.charger_reading = 0;
    run(CHARGER_MS);
    check_locked();

    /* Without the charger it takes 3.5 V. */
    fake.light_reading = LIGHT_ROOM;
    fake.battery_reading = CELL_BETWEEN;
    run(60000);
    check_locked();
    fake.battery_reading = CELL_OK;
    run(3000);
    CHECK_EQ(controller.box.state, STATE_LOCKOUT);
    run(RUN_OF_EIGHT_MS - 3000);
    CHECK_EQ(controller.box.state, STATE_WAKE);

    /* Taking the battery out releases it too. */
    fake.battery_reading = CELL_LOW;
    run(RUN_OF_EIGHT_MS + 3000);
    check_locked();
    fake.battery_reading = 0;
    run(CHARGER_MS);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    CHECK_EQ(fake.violations, 0);
}

/* A press begun in the lockout has no effect after it, released or held. */
static void test_press_out_of_lockout(void)
{
    static const uint32_t holds_after[] = { 0, CONFIG_LONG_PRESS_MS + 500 };
    unsigned index;

    for (index = 0; index < sizeof holds_after / sizeof holds_after[0]; index++) {
        start_with(CELL_LOW, 0);
        run(RUN_OF_EIGHT_MS + 3000);
        check_locked();
        fake.charger_reading = CHARGER_IN;
        run(100);
        button_down = true;
        while (controller.box.state == STATE_LOCKOUT) {
            run(10);
        }
        run(holds_after[index]);
        button_down = false;
        run(500);
        CHECK_EQ(controller.box.state, STATE_WAKE);
        CHECK_EQ(fake.saves, 0);
    }
}

static void test_boot_low(void)
{
    /* Locked from the first moment: the rail never comes on. */
    start_with(CELL_LOW, 0);
    CHECK_EQ(controller.box.state, STATE_LOCKOUT);
    for (unsigned index = 0; index < 1000; index++) {
        run(10);
        CHECK_EQ(controller.power.phase, POWER_OFF);
    }
    check_locked();
    /* The charger frees it. */
    fake.charger_reading = CHARGER_IN;
    run(CHARGER_MS + 1000);
    CHECK_EQ(controller.box.state, STATE_WAKE);

    /* A low battery on the charger starts as usual, and locks soon after the charger goes. */
    start_with(CELL_LOW, CHARGER_IN);
    CHECK_EQ(controller.box.state, STATE_WAKE);
    run(20000);
    CHECK_EQ(controller.box.state, STATE_IDLE);
    fake.charger_reading = 0;
    run(CHARGER_MS);
    CHECK_EQ(controller.box.state, STATE_LOCKOUT);

    /* A cell between the limits starts as usual. */
    start_with(CELL_BETWEEN, 0);
    run(20000);
    CHECK_EQ(controller.box.state, STATE_IDLE);

    /* An open input, and an empty one, never lock. */
    start_with(2, 0);
    run(20000);
    CHECK_EQ(controller.box.state, STATE_IDLE);
}

static void test_battery_reports(void)
{
    /* One line at boot, between the boot line and the first state line. */
    start_with(CELL_GOOD, 7);
    CHECK_EQ(fake.line_count, 3);
    CHECK(memcmp(fake.lines, "FVS", 3) == 0);
    CHECK_EQ(fake.battery_logs, 1);
    CHECK_EQ(fake.logged_battery, CELL_GOOD);
    CHECK_EQ(fake.logged_charger, 7);

    /* Then every 16th sample, which is every 8 seconds, in every state. */
    run(7900);
    CHECK_EQ(fake.battery_logs, 1);
    run(200);
    CHECK_EQ(fake.battery_logs, 2);
    run(80000);
    CHECK_EQ(fake.battery_logs, 12);

    /* And at the sample that sees a change: the charger, taken out battery, low. */
    fake.charger_reading = CHARGER_IN;
    run(CHARGER_MS);
    CHECK_EQ(fake.battery_logs, 13);
    CHECK_EQ(fake.logged_charger, CHARGER_IN);
    fake.charger_reading = 0;
    run(CHARGER_MS);
    CHECK_EQ(fake.battery_logs, 14);
    fake.battery_reading = 0;
    run(600);
    CHECK_EQ(fake.battery_logs, 15);
    CHECK_EQ(fake.logged_battery, 0);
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
    test_boot_report();
    test_button_reports();
    test_gauge();
    test_gauge_at_once();
    test_presses_on_the_gauge();
    test_gauge_value();
    test_no_battery();
    test_lockout();
    test_lockout_release();
    test_press_out_of_lockout();
    test_boot_low();
    test_battery_reports();
    check_sleep_results();
    CHECK_FINISH();
}
