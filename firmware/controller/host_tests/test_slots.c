/* Slot count, slot map, random generator, draw and animations. */
#include <string.h>

#include "animation.h"
#include "board.h"
#include "check.h"
#include "config.h"
#include "draw.h"
#include "rng.h"
#include "slots.h"
#include "twi_baud.h"

static const uint8_t jumper_values[] = { 0, 1, 9, 10, 11, 143, 144, 145, 255 };
static const uint8_t expected_counts[] = { 144, 1, 9, 10, 11, 143, 144, 144, 144 };

static void test_count_and_map(void)
{
    unsigned index;

    for (index = 0; index < sizeof jumper_values; index++) {
        CHECK_EQ(slots_in_use(jumper_values[index]), expected_counts[index]);
    }
    CHECK_EQ(slots_address(0), 0x20);
    CHECK_EQ(slots_register(0), 0);
    CHECK_EQ(slots_address(23), 0x20);
    CHECK_EQ(slots_register(23), 23);
    CHECK_EQ(slots_address(24), 0x21);
    CHECK_EQ(slots_register(24), 0);
    CHECK_EQ(slots_address(143), 0x25);
    CHECK_EQ(slots_register(143), 23);
}

/* For each jumper value: the right number of picks, no duplicates, all in range, and every slot reachable. */
static void test_draw(void)
{
    struct rng rng;
    unsigned index;

    rng_seed(&rng, 1234u);
    for (index = 0; index < sizeof jumper_values; index++) {
        uint8_t count = slots_in_use(jumper_values[index]);
        unsigned hits[BOARD_SLOT_COUNT] = { 0 };
        unsigned bad = 0;
        unsigned draw;
        unsigned slot;

        for (draw = 0; draw < 3000; draw++) {
            uint8_t picks[BOARD_PICK_COUNT];
            uint8_t seen[BOARD_SLOT_COUNT] = { 0 };
            uint8_t picked = draw_slots(&rng, count, picks);
            uint8_t item;

            bad += picked != (count < 10 ? count : 10);
            for (item = 0; item < picked; item++) {
                if (picks[item] >= count || seen[picks[item]]) {
                    bad++;
                    continue;
                }
                seen[picks[item]] = 1;
                hits[picks[item]]++;
            }
        }
        CHECK_EQ(bad, 0);
        for (slot = 0; slot < count; slot++) {
            unsigned expected = 3000u * (count < 10 ? count : 10) / count;
            CHECK(hits[slot] > expected / 2 && hits[slot] < expected * 3 / 2);
        }
    }
}

static void test_rng(void)
{
    struct rng rng;
    unsigned hits[7] = { 0 };
    unsigned index;

    rng_seed(&rng, 0u);
    CHECK(rng.state != 0u);
    rng_stir(&rng, rng.state); /* would give state 0 */
    CHECK(rng.state != 0u);
    CHECK_EQ(rng_below(&rng, 1), 0);
    for (index = 0; index < 7000; index++) {
        hits[rng_below(&rng, 7)]++;
    }
    for (index = 0; index < 7; index++) {
        CHECK(hits[index] > 850 && hits[index] < 1150);
    }
}

static unsigned lit_outside(const uint8_t *frame, uint8_t count)
{
    unsigned slot;
    unsigned lit = 0;

    for (slot = count; slot < BOARD_SLOT_COUNT; slot++) {
        lit += frame[slot] != 0;
    }
    return lit;
}

static unsigned lit_total(const uint8_t *frame)
{
    unsigned slot;
    unsigned lit = 0;

    for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
        lit += frame[slot] != 0;
    }
    return lit;
}

static void test_animations(void)
{
    uint8_t frame[BOARD_SLOT_COUNT];
    uint8_t picks[BOARD_PICK_COUNT];
    struct rng rng;
    unsigned index;

    rng_seed(&rng, 99u);
    for (index = 0; index < sizeof jumper_values; index++) {
        uint8_t count = slots_in_use(jumper_values[index]);
        uint8_t picked = draw_slots(&rng, count, picks);
        unsigned outside = 0;
        unsigned dark_frames = 0;
        uint32_t elapsed;

        for (elapsed = 0; elapsed < CONFIG_WAKE_TIMEOUT_MS; elapsed += CONFIG_FRAME_MS) {
            animation_wake(frame, elapsed, count);
            outside += lit_outside(frame, count);
            dark_frames += lit_total(frame) == 0;
        }
        for (elapsed = 0; elapsed < CONFIG_DRAW_MS; elapsed += CONFIG_FRAME_MS) {
            animation_draw(frame, elapsed, count, picks, picked, 7u);
            outside += lit_outside(frame, count);
        }
        CHECK_EQ(outside, 0);
        CHECK_EQ(dark_frames, 0);
        /* The selection animation ends on exactly the picked slots, as SHOW holds them. */
        CHECK_EQ(lit_total(frame), picked);
        animation_show(frame, count, picks, picked);
        CHECK_EQ(lit_total(frame), picked);
        CHECK_EQ(lit_outside(frame, count), 0);
    }
}

/* The gauge lights the same registers of all six boards, whatever the number of slots in use. */
static void test_battery_animation(void)
{
    static const uint8_t lengths[] = { 1, 10, 24 };
    uint8_t frame[BOARD_SLOT_COUNT];
    unsigned index;
    unsigned charging;

    for (index = 0; index < sizeof lengths; index++) {
        for (charging = 0; charging < 2; charging++) {
            uint32_t elapsed;

            for (elapsed = 0; elapsed < 2000; elapsed += CONFIG_FRAME_MS) {
                bool top_off = charging && (elapsed / CONFIG_BATTERY_BLINK_MS) % 2 == 1;
                unsigned lit = lengths[index] - top_off;
                unsigned wrong = 0;
                unsigned slot;

                animation_battery(frame, elapsed, lengths[index], charging);
                for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
                    wrong += frame[slot] != (slot % 24 < lit ? CONFIG_BATTERY_BRIGHTNESS : 0);
                }
                CHECK_EQ(wrong, 0);
            }
        }
    }
}

static void test_baud(void)
{
    /* Low time (BAUD + 5) / f must be at least t_low + t_fall: 1.4 us fast, 4.8 us standard. */
    CHECK_EQ(twi_baud(10000000UL, 400000UL, 200UL), 9);
    CHECK_EQ(twi_baud(10000000UL, 100000UL, 200UL), 44);
    CHECK_EQ(twi_baud(8000000UL, 400000UL, 200UL), 7);
    CHECK_EQ(twi_baud(8000000UL, 100000UL, 200UL), 35);
}

int main(void)
{
    test_count_and_map();
    test_rng();
    test_draw();
    test_animations();
    test_battery_animation();
    test_baud();
    CHECK_FINISH();
}
