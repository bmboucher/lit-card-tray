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

/* The events of one level over a span of time, with the time of each. */
struct seen {
    unsigned press;
    unsigned short_press;
    unsigned long_press;
    unsigned double_press;
    uint32_t last_at;
};

static void watch(struct button *button, struct seen *seen, bool level, uint32_t from, uint32_t to)
{
    uint32_t now;

    for (now = from; now != to; now++) {
        enum button_event event = button_step(button, level, now);
        seen->press += event == BUTTON_PRESS;
        seen->short_press += event == BUTTON_SHORT;
        seen->long_press += event == BUTTON_LONG;
        seen->double_press += event == BUTTON_DOUBLE;
        if (event != BUTTON_NONE) {
            seen->last_at = now;
        }
    }
}

/* A short press from 0 to 100 (plus start), then a second one from 100 + gap, held for `held`. */
static struct seen two_taps(struct button *button, bool enabled, uint32_t start, uint32_t gap, uint32_t held)
{
    struct seen seen = { 0, 0, 0, 0, 0 };
    uint32_t second = start + 100u + gap;

    button_init(button);
    button_set_double_tap(button, enabled);
    watch(button, &seen, true, start, start + 100u);
    watch(button, &seen, false, start + 100u, second);
    watch(button, &seen, true, second, second + held);
    watch(button, &seen, false, second + held, second + held + 100u);
    return seen;
}

static void test_double_tap(void)
{
    /* start of the second press after the release, how long it is held, and what comes of it */
    static const struct {
        bool enabled;
        uint32_t gap;
        uint32_t held;
        unsigned press, short_press, long_press, double_press;
    } table[] = {
        { true, 50, 100, 1, 1, 0, 1 },
        { true, CONFIG_DOUBLE_TAP_MS, 100, 1, 1, 0, 1 },
        { true, CONFIG_DOUBLE_TAP_MS + 1, 100, 2, 2, 0, 0 },
        /* A double tap that is held reports nothing more, also past the long press time. */
        { true, 100, CONFIG_LONG_PRESS_MS + 500, 1, 1, 0, 1 },
        { false, 50, 100, 2, 2, 0, 0 },
        { false, 100, CONFIG_LONG_PRESS_MS + 500, 2, 1, 1, 0 },
    };
    /* The second start time is across the wrap of the millisecond counter. */
    static const uint32_t starts[] = { 1000u, 0xFFFFFF00u };
    struct button button;
    struct seen seen;
    unsigned index;
    unsigned start;

    for (start = 0; start < sizeof starts / sizeof starts[0]; start++) {
        for (index = 0; index < sizeof table / sizeof table[0]; index++) {
            seen = two_taps(&button, table[index].enabled, starts[start], table[index].gap, table[index].held);
            CHECK_EQ(seen.press, table[index].press);
            CHECK_EQ(seen.short_press, table[index].short_press);
            CHECK_EQ(seen.long_press, table[index].long_press);
            CHECK_EQ(seen.double_press, table[index].double_press);
        }
    }

    /* The window keeps the button busy until it has passed; the short press is reported at the release. */
    button_init(&button);
    button_set_double_tap(&button, true);
    seen = (struct seen) { 0, 0, 0, 0, 0 };
    watch(&button, &seen, true, 0, 100);
    watch(&button, &seen, false, 100, 131);
    CHECK_EQ(seen.short_press, 1);
    CHECK_EQ(seen.last_at, 100 + CONFIG_DEBOUNCE_MS);
    CHECK(button_tap_pending(&button) && button_busy(&button));
    watch(&button, &seen, false, 131, 100 + CONFIG_DOUBLE_TAP_MS + 1);
    CHECK(button_tap_pending(&button) && button_busy(&button));
    watch(&button, &seen, false, 100 + CONFIG_DOUBLE_TAP_MS + 1, 100 + CONFIG_DOUBLE_TAP_MS + 2);
    CHECK(!button_tap_pending(&button) && !button_busy(&button));

    /* No third tap: the press after a double tap is ordinary. */
    seen = two_taps(&button, true, 0, 100, 100);
    watch(&button, &seen, true, 400, 500);
    watch(&button, &seen, false, 500, 600);
    CHECK_EQ(seen.press, 2);
    CHECK_EQ(seen.double_press, 1);

    /* Without double taps there is no window, so the button is idle right after a release. */
    button_init(&button);
    seen = (struct seen) { 0, 0, 0, 0, 0 };
    watch(&button, &seen, true, 0, 100);
    watch(&button, &seen, false, 100, 131);
    CHECK_EQ(seen.short_press, 1);
    CHECK(!button_tap_pending(&button) && !button_busy(&button));

    /* Switching them off ends an open window. */
    button_set_double_tap(&button, true);
    watch(&button, &seen, true, 200, 300);
    watch(&button, &seen, false, 300, 340);
    CHECK(button_tap_pending(&button));
    button_set_double_tap(&button, false);
    CHECK(!button_busy(&button));
    watch(&button, &seen, true, 350, 450);
    CHECK_EQ(seen.double_press, 0);

    /* A long press opens no window. */
    button_init(&button);
    button_set_double_tap(&button, true);
    seen = (struct seen) { 0, 0, 0, 0, 0 };
    watch(&button, &seen, true, 0, CONFIG_LONG_PRESS_MS + 100);
    watch(&button, &seen, false, CONFIG_LONG_PRESS_MS + 100, CONFIG_LONG_PRESS_MS + 140);
    CHECK(!button_tap_pending(&button));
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
    test_double_tap();
    test_light();
    CHECK_FINISH();
}
