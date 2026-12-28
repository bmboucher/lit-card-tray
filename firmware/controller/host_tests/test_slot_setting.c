/*
 * A build with another number of slots in use than the default: CMakeLists.txt compiles this test and the
 * controller with -DCONFIG_SLOTS_IN_USE. The number is below ten, so the selection is all of the slots in use.
 */
#include "check.h"
#include "config.h"
#include "controller.h"
#include "fake_hal.h"

#if CONFIG_SLOTS_IN_USE >= BOARD_PICK_COUNT
#error "build this test with fewer than BOARD_PICK_COUNT slots in use"
#endif

static struct controller controller;

/* Steps once a millisecond; a press lasts from press_at_ms for 100 ms. */
static void run(uint32_t from_ms, uint32_t to_ms, uint32_t press_at_ms)
{
    uint32_t now_ms;

    for (now_ms = from_ms; now_ms < to_ms; now_ms++) {
        struct controller_inputs inputs;

        inputs.now_ms = now_ms;
        inputs.ticks = (uint8_t)(now_ms / 62u);
        inputs.button_pressed = now_ms >= press_at_ms && now_ms < press_at_ms + 100u;
        fake_tick_ms();
        (void)controller_step(&controller, &inputs);
    }
}

int main(void)
{
    unsigned slot;
    unsigned lit_in_use = 0;

    fake_reset();
    controller_init(&controller, 12345u, 0, 1);
    CHECK_EQ(controller.count, CONFIG_SLOTS_IN_USE);
    CHECK_EQ(fake.boot_count, CONFIG_SLOTS_IN_USE);
    CHECK_EQ(fake.last_count, CONFIG_SLOTS_IN_USE);

    /* A press ends the awake animation, the next one draws. */
    run(1, 2000, 500);
    run(2000, 3000 + CONFIG_DRAW_MS, 2000);
    CHECK_EQ(controller.box.state, STATE_SHOW);
    for (slot = 0; slot < CONFIG_SLOTS_IN_USE; slot++) {
        lit_in_use += fake.registers[0][slot] != 0;
    }
    CHECK_EQ(lit_in_use, CONFIG_SLOTS_IN_USE);
    CHECK_EQ(fake_lit_slots(), CONFIG_SLOTS_IN_USE);
    CHECK_EQ(fake.violations, 0);
    CHECK_FINISH();
}
