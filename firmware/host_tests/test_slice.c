#include "check.h"
#include "slice.h"

static const uint16_t slice_lengths[] = { 5556u, 6944u };
#define SLICE_LENGTH_COUNT (sizeof slice_lengths / sizeof slice_lengths[0])

static void test_slice_ticks_for_clock(void)
{
    CHECK_EQ(slice_ticks_for_clock(8000000u), 5556);
    CHECK_EQ(slice_ticks_for_clock(10000000u), 6944);
}

static void test_on_ticks(void)
{
    size_t index;
    for (index = 0; index < SLICE_LENGTH_COUNT; index++) {
        uint16_t slice_ticks = slice_lengths[index];
        uint16_t previous = 0;
        unsigned brightness;

        CHECK_EQ(slice_on_ticks(0, slice_ticks), 0);
        CHECK_EQ(slice_on_ticks(255, slice_ticks), slice_ticks);
        for (brightness = 0; brightness <= 255u; brightness++) {
            uint16_t on_ticks = slice_on_ticks((uint8_t)brightness, slice_ticks);
            /* Within half a tick of brightness * slice_ticks / 255, compared in integers scaled by 255. */
            long scaled_error = (long)on_ticks * 255 - (long)brightness * slice_ticks;
            CHECK(on_ticks >= previous);
            CHECK(2 * (scaled_error < 0 ? -scaled_error : scaled_error) <= 255);
            previous = on_ticks;
        }
    }
}

static void check_plan(uint16_t on_ticks, uint16_t slice_ticks, enum slice_kind kind, uint16_t ticks)
{
    struct slice_plan plan = slice_plan_for(on_ticks, slice_ticks);
    CHECK_EQ(plan.kind, kind);
    CHECK_EQ(plan.ticks, ticks);
}

static void test_plan_rules_for_every_brightness(void)
{
    size_t index;
    for (index = 0; index < SLICE_LENGTH_COUNT; index++) {
        uint16_t slice_ticks = slice_lengths[index];
        unsigned brightness;
        for (brightness = 0; brightness <= 255u; brightness++) {
            uint16_t on_ticks = slice_on_ticks((uint8_t)brightness, slice_ticks);
            uint16_t gap = (uint16_t)(slice_ticks - on_ticks);
            if (on_ticks == 0) {
                check_plan(on_ticks, slice_ticks, SLICE_DARK, 0);
            } else if (gap == 0) {
                check_plan(on_ticks, slice_ticks, SLICE_FULL, 0);
            } else if (on_ticks < SCAN_MIN_EVENT_TICKS) {
                check_plan(on_ticks, slice_ticks, SLICE_SHORT_PULSE, on_ticks);
            } else if (gap < SCAN_MIN_EVENT_TICKS) {
                check_plan(on_ticks, slice_ticks, SLICE_SHORT_GAP, gap);
            } else {
                check_plan(on_ticks, slice_ticks, SLICE_TIMED_PULSE, on_ticks);
            }
        }
    }
}

static void test_plan_boundaries(void)
{
    size_t index;
    for (index = 0; index < SLICE_LENGTH_COUNT; index++) {
        uint16_t slice_ticks = slice_lengths[index];
        check_plan(0, slice_ticks, SLICE_DARK, 0);
        check_plan(1, slice_ticks, SLICE_SHORT_PULSE, 1);
        check_plan(SCAN_MIN_EVENT_TICKS - 1u, slice_ticks, SLICE_SHORT_PULSE, SCAN_MIN_EVENT_TICKS - 1u);
        check_plan(SCAN_MIN_EVENT_TICKS, slice_ticks, SLICE_TIMED_PULSE, SCAN_MIN_EVENT_TICKS);
        check_plan((uint16_t)(slice_ticks - SCAN_MIN_EVENT_TICKS), slice_ticks, SLICE_TIMED_PULSE,
                   (uint16_t)(slice_ticks - SCAN_MIN_EVENT_TICKS));
        check_plan((uint16_t)(slice_ticks - SCAN_MIN_EVENT_TICKS + 1u), slice_ticks, SLICE_SHORT_GAP,
                   SCAN_MIN_EVENT_TICKS - 1u);
        check_plan((uint16_t)(slice_ticks - 1u), slice_ticks, SLICE_SHORT_GAP, 1);
        check_plan(slice_ticks, slice_ticks, SLICE_FULL, 0);
    }
}

struct literal_case {
    uint16_t slice_ticks;
    uint8_t brightness;
    uint16_t on_ticks;
    enum slice_kind kind;
    uint16_t ticks;
};

/* Values computed by hand, independent of the implementation. */
static const struct literal_case literal_cases[] = {
    { 5556u, 0, 0, SLICE_DARK, 0 },
    { 5556u, 1, 22, SLICE_SHORT_PULSE, 22 },
    { 5556u, 29, 632, SLICE_SHORT_PULSE, 632 },
    { 5556u, 30, 654, SLICE_TIMED_PULSE, 654 },
    { 5556u, 225, 4902, SLICE_TIMED_PULSE, 4902 },
    { 5556u, 226, 4924, SLICE_SHORT_GAP, 632 },
    { 5556u, 254, 5534, SLICE_SHORT_GAP, 22 },
    { 5556u, 255, 5556, SLICE_FULL, 0 },
    { 6944u, 0, 0, SLICE_DARK, 0 },
    { 6944u, 1, 27, SLICE_SHORT_PULSE, 27 },
    { 6944u, 23, 626, SLICE_SHORT_PULSE, 626 },
    { 6944u, 24, 654, SLICE_TIMED_PULSE, 654 },
    { 6944u, 231, 6290, SLICE_TIMED_PULSE, 6290 },
    { 6944u, 232, 6318, SLICE_SHORT_GAP, 626 },
    { 6944u, 254, 6917, SLICE_SHORT_GAP, 27 },
    { 6944u, 255, 6944, SLICE_FULL, 0 },
};

static void test_literal_values(void)
{
    size_t index;
    for (index = 0; index < sizeof literal_cases / sizeof literal_cases[0]; index++) {
        const struct literal_case *literal = &literal_cases[index];
        uint16_t on_ticks = slice_on_ticks(literal->brightness, literal->slice_ticks);
        struct slice_plan plan = slice_plan_for(on_ticks, literal->slice_ticks);
        if (on_ticks != literal->on_ticks || plan.kind != literal->kind || plan.ticks != literal->ticks) {
            printf("literal case %u (slice %u, brightness %u): got on %u kind %d ticks %u\n", (unsigned)index,
                   (unsigned)literal->slice_ticks, (unsigned)literal->brightness, (unsigned)on_ticks, (int)plan.kind,
                   (unsigned)plan.ticks);
        }
        CHECK_EQ(on_ticks, literal->on_ticks);
        CHECK_EQ(plan.kind, literal->kind);
        CHECK_EQ(plan.ticks, literal->ticks);
    }
}

static void test_loops(void)
{
    /* Round to nearest: (ticks - overhead + 2) / 4, at least 1, no underflow. */
    CHECK_EQ(slice_loops_for(0, 5), 1);
    CHECK_EQ(slice_loops_for(3, 5), 1);
    CHECK_EQ(slice_loops_for(5, 5), 1);
    CHECK_EQ(slice_loops_for(9, 5), 1);
    CHECK_EQ(slice_loops_for(10, 5), 1);
    CHECK_EQ(slice_loops_for(11, 5), 2);
    CHECK_EQ(slice_loops_for(14, 5), 2);
    CHECK_EQ(slice_loops_for(15, 5), 3);
    CHECK_EQ(slice_loops_for(18, 5), 3);
    CHECK_EQ(slice_loops_for(19, 5), 4);
    CHECK_EQ(slice_loops_for(22, 5), 4);
    CHECK_EQ(slice_loops_for(23, 5), 5);
    CHECK_EQ(slice_loops_for(1, 9), 1);
    CHECK_EQ(slice_loops_for(13, 9), 1);
    CHECK_EQ(slice_loops_for(14, 9), 1);
    CHECK_EQ(slice_loops_for(15, 9), 2);
    CHECK_EQ(slice_loops_for(18, 9), 2);
    CHECK_EQ(slice_loops_for(19, 9), 3);
    CHECK_EQ(slice_loops_for(22, 9), 3);
    CHECK_EQ(slice_loops_for(23, 9), 4);
    CHECK_EQ(slice_loops_for(SCAN_MIN_EVENT_TICKS - 1u, SCAN_PULSE_OVERHEAD_TICKS), 159);
    CHECK_EQ(slice_loops_for(SCAN_MIN_EVENT_TICKS - 1u, SCAN_GAP_OVERHEAD_TICKS), 158);
}

int main(void)
{
    test_slice_ticks_for_clock();
    test_on_ticks();
    test_plan_rules_for_every_brightness();
    test_plan_boundaries();
    test_literal_values();
    test_loops();
    CHECK_FINISH();
}
