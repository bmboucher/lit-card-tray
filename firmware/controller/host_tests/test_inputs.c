/* Button classification and the light filter. */
#include "button.h"
#include "check.h"
#include "config.h"
#include "light.h"

struct tally {
    unsigned press;
    unsigned short_press;
    unsigned long_press;
    uint32_t long_at;
};

static void run(struct button *button, struct tally *tally, bool level, uint32_t from, uint32_t to)
{
    uint32_t now;

    for (now = from; now < to; now++) {
        enum button_event event = button_step(button, level, now);
        tally->press += event == BUTTON_PRESS;
        tally->short_press += event == BUTTON_SHORT;
        if (event == BUTTON_LONG) {
            tally->long_press++;
            tally->long_at = now;
        }
    }
}

static void test_button(void)
{
    struct button button;
    struct tally tally = { 0, 0, 0, 0 };

    button_init(&button);
    /* Shorter than the debounce time: nothing. */
    run(&button, &tally, true, 0, 29);
    run(&button, &tally, false, 29, 200);
    CHECK_EQ(tally.press, 0);
    CHECK(!button_busy(&button));

    run(&button, &tally, true, 200, 400);
    CHECK_EQ(tally.press, 1);
    CHECK_EQ(tally.short_press, 0);
    CHECK(button_busy(&button));
    run(&button, &tally, false, 400, 500);
    CHECK_EQ(tally.short_press, 1);
    CHECK_EQ(tally.long_press, 0);

    /* Long: reported while still held, exactly at the hold time, and not also as short. */
    run(&button, &tally, true, 1000, 3000);
    CHECK_EQ(tally.long_press, 1);
    CHECK_EQ(tally.long_at, 1000 + CONFIG_LONG_PRESS_MS);
    CHECK(!button_busy(&button));
    run(&button, &tally, false, 3000, 3100);
    CHECK_EQ(tally.short_press, 1);
    CHECK_EQ(tally.long_press, 1);

    /* A bounce on release of a short press gives one SHORT. */
    run(&button, &tally, true, 4000, 4100);
    run(&button, &tally, false, 4100, 4105);
    run(&button, &tally, true, 4105, 4110);
    run(&button, &tally, false, 4110, 4200);
    CHECK_EQ(tally.press, 3);
    CHECK_EQ(tally.short_press, 2);

    /* Across the wrap of the millisecond counter. */
    run(&button, &tally, true, 0xFFFFFF00u, 0xFFFFFFFFu);
    run(&button, &tally, true, 0, 1000);
    CHECK_EQ(tally.long_press, 2);
}

static void test_light(void)
{
    struct light light;
    uint32_t now;

    light_init(&light);
    light_add_sample(&light, CONFIG_LIGHT_DARK_READING - 1, 0);
    CHECK(!light.dark);
    light_add_sample(&light, CONFIG_LIGHT_DARK_READING, 0);
    CHECK(light.dark);
    light_add_sample(&light, CONFIG_LIGHT_LIGHT_READING + 1, 0);
    CHECK(light.dark);
    light_add_sample(&light, CONFIG_LIGHT_LIGHT_READING, 0);
    CHECK(!light.dark);
    light_add_sample(&light, CONFIG_LIGHT_DARK_READING - 1, 0);
    CHECK(!light.dark);

    /* No sample since the restart: not held, however long ago. */
    light_add_sample(&light, 1023, 1000);
    light_restart_hold(&light, 2000);
    CHECK(!light_dark_held(&light, 500000));
    for (now = 3000; now < 2000 + CONFIG_DARK_HOLD_MS; now += 1000) {
        light_add_sample(&light, 1023, now);
        CHECK(!light_dark_held(&light, now));
    }
    CHECK(light_dark_held(&light, 2000 + CONFIG_DARK_HOLD_MS));
    /* One light sample starts the hold again. */
    light_add_sample(&light, 0, 100000);
    light_add_sample(&light, 1023, 101000);
    CHECK(!light_dark_held(&light, 100000 + CONFIG_DARK_HOLD_MS - 1));
    CHECK(light_dark_held(&light, 100000 + CONFIG_DARK_HOLD_MS));
}

int main(void)
{
    test_button();
    test_light();
    CHECK_FINISH();
}
