/* The rail sequencer: order of the steps, reversal, time limits and missing boards. */
#include "check.h"
#include "config.h"
#include "fake_hal.h"
#include "power.h"

static struct power power;

static void run(uint32_t milliseconds)
{
    uint32_t index;

    for (index = 0; index < milliseconds; index++) {
        fake_tick_ms();
        power_step(&power, fake.now_ms);
    }
}

static void start(void)
{
    fake_reset();
    power_init(&power, 0);
    run(5);
    fake.step_count = 0;
}

static void check_steps(const uint8_t *expected, unsigned count)
{
    unsigned index;

    CHECK_EQ(fake.step_count, count);
    for (index = 0; index < count && index < fake.step_count; index++) {
        CHECK_EQ(fake.steps[index], expected[index]);
    }
}

static void test_on_and_off(void)
{
    static const uint8_t up[] = { FAKE_SWITCH_ON, FAKE_ATTACH, FAKE_WRITE_ZEROS };
    static const uint8_t down[] = { FAKE_WRITE_ZEROS, FAKE_RELEASE, FAKE_SWITCH_OFF };

    start();
    CHECK_EQ(power.phase, POWER_OFF);
    power_request(&power, true);
    run(400);
    CHECK(power_is_ready(&power));
    CHECK_EQ(power.present, POWER_ALL_BOARDS);
    check_steps(up, 3);

    fake.step_count = 0;
    power_request(&power, false);
    run(10);
    CHECK_EQ(power.phase, POWER_BLANKING);
    CHECK(fake.rail_switch);
    run(20);
    CHECK_EQ(power.phase, POWER_DISCHARGING);
    check_steps(down, 3);
    run(2000);
    CHECK_EQ(power.phase, POWER_OFF);
    CHECK_EQ(fake.violations, 0);
}

static void test_reversal(void)
{
    start();
    power_request(&power, true);
    run(400);

    /* During blanking: straight back on. */
    power_request(&power, false);
    run(5);
    power_request(&power, true);
    run(1);
    CHECK_EQ(power.phase, POWER_ON);

    /* Just after switching off, rail still up: on again at once. */
    power_request(&power, false);
    run(30);
    power_request(&power, true);
    run(100);
    CHECK_EQ(power.phase, POWER_ON);

    /* Rail part way down: the discharge completes, then it comes up again. The request is not lost. */
    power_request(&power, false);
    run(600);
    CHECK_EQ(power.phase, POWER_DISCHARGING);
    power_request(&power, true);
    run(1);
    CHECK_EQ(power.phase, POWER_DISCHARGING);
    run(2000);
    CHECK_EQ(power.phase, POWER_ON);
    CHECK_EQ(power.present, POWER_ALL_BOARDS);

    /* Dropped while rising and while booting. */
    power_request(&power, false);
    run(3000);
    power_request(&power, true);
    run(5);
    power_request(&power, false);
    run(3000);
    CHECK_EQ(power.phase, POWER_OFF);
    power_request(&power, true);
    run(100);
    CHECK_EQ(power.phase, POWER_BOOTING);
    power_request(&power, false);
    run(3000);
    CHECK_EQ(power.phase, POWER_OFF);
    CHECK_EQ(fake.violations, 0);
}

static void test_missing_board(void)
{
    uint8_t frame[BOARD_SLOT_COUNT];
    unsigned index;

    start();
    fake.missing_boards = 1u << 2;
    power_request(&power, true);
    run(400);
    CHECK_EQ(power.phase, POWER_BOOTING);
    run(CONFIG_BOOT_TIMEOUT_MS);
    CHECK_EQ(power.phase, POWER_ON);
    CHECK_EQ(power.present, POWER_ALL_BOARDS & ~(1u << 2));
    for (index = 0; index < BOARD_SLOT_COUNT; index++) {
        frame[index] = 1;
    }
    power_write_frame(&power, frame);
    CHECK_EQ(fake_lit_slots(), BOARD_SLOT_COUNT - BOARD_SLOTS_PER_DRIVER);
}

static void test_rail_faults(void)
{
    start();
    fake.rail_broken = true;
    power_request(&power, true);
    run(400);
    CHECK_EQ(power.phase, POWER_FAULT);
    CHECK(power_is_ready(&power));
    CHECK(!fake.rail_switch);
    CHECK(!fake.bus_attached);
    power_request(&power, false);
    run(10);
    CHECK_EQ(power.phase, POWER_OFF);

    /* A rail that never decays does not block for ever. */
    fake.rail_broken = false;
    fake.fall_ms = 1000000;
    power_request(&power, true);
    run(400);
    power_request(&power, false);
    run(CONFIG_RAIL_OFF_TIMEOUT_MS + 100);
    CHECK_EQ(power.phase, POWER_OFF);
    CHECK_EQ(fake.violations, 0);
}

int main(void)
{
    test_on_and_off();
    test_reversal();
    test_missing_board();
    test_rail_faults();
    CHECK_FINISH();
}
