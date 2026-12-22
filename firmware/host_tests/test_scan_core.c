/*
 * Simulates the timer: takes each edge at its compare time, applies it to a model of the two output ports,
 * calls advance, and then measures what every slot did.
 *
 * Output model, from the instruction sequence in scan_edges.S: an edge starting at cycle t writes
 * port A := 0 at t, port D := 0 at t+1, port A := first_a at t+2 and port D := first_d at t+3. An edge with
 * loops != 0 repeats the four writes for `second` starting at t + 4 * loops + 7. A slot is lit exactly while
 * (port A, port D) equals its complete pattern.
 */
#include <stddef.h>
#include <stdlib.h>

#include "check.h"
#include "scan_core.h"

#define SECOND_WRITES_BASE_TICKS 7
#define TICKS_PER_LOOP 4
#define MAX_EVENTS 20000
#define MAX_SLICES 400
#define STEADY_FRAMES 6
#define SWEEP_FRAMES 3
#define CHANGE_FRAMES 5
#define START_TIMES_COUNT 2
/* Lit ticks lost to the writes of a start edge when the lit pattern is on one port. */
#define LIT_DELAY_TICKS 2
/* Ticks after a slice start in which the previous slot's pattern can still be seen. */
#define LIT_TAIL_WINDOW_TICKS 2
#define TIMED_TOLERANCE_TICKS 1
#define FULL_TOLERANCE_TICKS 1
#define SHORT_TOLERANCE_TICKS 3
#define MEAN_TOLERANCE_TICKS 1

struct event {
    long long time;
    struct charlieplex_pattern state; /* port values after the write */
};

struct run_result {
    long long slice_start[MAX_SLICES];
    uint8_t slice_slot[MAX_SLICES];
    int slice_start_edge_index[MAX_SLICES];
    int slice_count;
    long long edge_time[MAX_EVENTS];
    int edge_count;
    struct event events[MAX_EVENTS];
    int event_count;
    struct charlieplex_pattern port_state;
    int frame_flags;
    int frame_flag_errors;
    int change_edge_index; /* edge before which the brightness changed, or -1 */
};

/* Sum and count of signed errors (measured minus wanted on time), to check that a kind has no bias. */
struct bias {
    long long sum;
    long long count;
};

static volatile uint8_t brightness[BOARD_SLOT_COUNT];
static struct scan_core core;
static struct run_result result;

static void write_port_a(long long time, uint8_t value)
{
    result.port_state.port_a = value;
    if (result.event_count < MAX_EVENTS) {
        result.events[result.event_count].time = time;
        result.events[result.event_count].state = result.port_state;
        result.event_count++;
    }
}

static void write_port_d(long long time, uint8_t value)
{
    result.port_state.port_d = value;
    if (result.event_count < MAX_EVENTS) {
        result.events[result.event_count].time = time;
        result.events[result.event_count].state = result.port_state;
        result.event_count++;
    }
}

static void write_pattern(long long start, struct charlieplex_pattern pattern)
{
    write_port_a(start, 0);
    write_port_d(start + 1, 0);
    write_port_a(start + 2, pattern.port_a);
    write_port_d(start + 3, pattern.port_d);
}

static void apply_edge(long long time, const struct scan_edge *edge)
{
    write_pattern(time, edge->first);
    if (edge->loops != 0) {
        write_pattern(time + SECOND_WRITES_BASE_TICKS + (long long)TICKS_PER_LOOP * edge->loops, edge->second);
    }
}

/*
 * Takes edges until `slice_goal` slices have started; when `change_values` is given, copies it into the
 * brightness bytes at the first slice start after `change_after_slices` slices.
 */
static void run(uint32_t clock_hz, uint16_t now, int slice_goal, const uint8_t *change_values, int change_after_slices)
{
    long long absolute_time = 0;
    uint16_t previous_time = 0;
    int first = 1;

    result.slice_count = 0;
    result.edge_count = 0;
    result.event_count = 0;
    result.port_state = charlieplex_dark_pattern();
    result.frame_flags = 0;
    result.frame_flag_errors = 0;
    result.change_edge_index = -1;

    CHECK(scan_core_init(&core, clock_hz, brightness, now));

    while (result.slice_count < slice_goal) {
        uint16_t edge_time = scan_core_edge_time(&core);
        const struct scan_edge *edge = scan_core_edge(&core);
        int is_start = core.edge_is_slice_start;
        uint8_t slot = core.slot;
        bool frame_flag;
        int expect_flag;

        absolute_time = first ? edge_time : absolute_time + (uint16_t)(edge_time - previous_time);
        previous_time = edge_time;
        first = 0;

        if (change_values != NULL && result.change_edge_index < 0 && result.slice_count >= change_after_slices && is_start) {
            int index;
            for (index = 0; index < BOARD_SLOT_COUNT; index++) {
                brightness[index] = change_values[index];
            }
            result.change_edge_index = result.edge_count;
        }

        if (result.edge_count < MAX_EVENTS) {
            result.edge_time[result.edge_count] = absolute_time;
        }
        if (is_start && result.slice_count < MAX_SLICES) {
            result.slice_start[result.slice_count] = absolute_time;
            result.slice_slot[result.slice_count] = slot;
            result.slice_start_edge_index[result.slice_count] = result.edge_count;
            result.slice_count++;
        }
        apply_edge(absolute_time, edge);
        frame_flag = scan_core_advance(&core);
        result.edge_count++;

        expect_flag = is_start && slot == 0;
        if ((frame_flag ? 1 : 0) != expect_flag) {
            result.frame_flag_errors++;
        }
        if (frame_flag) {
            result.frame_flags++;
        }
    }
}

static int find_slot_for_pattern(struct charlieplex_pattern pattern)
{
    int slot;
    for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
        struct charlieplex_pattern candidate = charlieplex_slot_pattern((uint8_t)slot);
        if (candidate.port_a == pattern.port_a && candidate.port_d == pattern.port_d) {
            return slot;
        }
    }
    return -1;
}

/* Fills lit_ticks per slice and checks that nothing is lit outside its own slice. */
static void measure(uint16_t slice_ticks, long long *lit_ticks)
{
    int event_index;
    int slice_index;

    for (slice_index = 0; slice_index < result.slice_count; slice_index++) {
        lit_ticks[slice_index] = 0;
    }
    for (event_index = 0; event_index + 1 < result.event_count; event_index++) {
        long long begin = result.events[event_index].time;
        long long end = result.events[event_index + 1].time;
        int owner = find_slot_for_pattern(result.events[event_index].state);

        CHECK(end >= begin);
        if (owner < 0 || end == begin) {
            continue;
        }
        slice_index = (int)((begin - result.slice_start[0]) / slice_ticks);
        /*
         * Port A is cleared one cycle before port D, so a pattern that is only on port D stays lit for one cycle
         * after the next edge starts. That tail belongs to the previous slice.
         */
        if (slice_index > 0 && slice_index < result.slice_count && owner != result.slice_slot[slice_index]
            && begin < result.slice_start[slice_index] + LIT_TAIL_WINDOW_TICKS) {
            slice_index--;
        }
        CHECK(slice_index >= 0 && slice_index < result.slice_count);
        if (slice_index >= 0 && slice_index < result.slice_count) {
            CHECK_EQ(owner, result.slice_slot[slice_index]);
            CHECK(end <= result.slice_start[slice_index] + slice_ticks + LIT_TAIL_WINDOW_TICKS);
            lit_ticks[slice_index] += end - begin;
        }
    }
}

static void check_slice_timing(uint16_t slice_ticks)
{
    int slice_index;
    int frame_slices = 0;

    for (slice_index = 0; slice_index < result.slice_count; slice_index++) {
        CHECK_EQ(result.slice_slot[slice_index], slice_index % BOARD_SLOT_COUNT);
        if (slice_index > 0) {
            CHECK_EQ(result.slice_start[slice_index] - result.slice_start[slice_index - 1], slice_ticks);
        }
        if (result.slice_slot[slice_index] == 0) {
            frame_slices++;
        }
    }
    CHECK_EQ(result.frame_flags, frame_slices);
    CHECK_EQ(result.frame_flag_errors, 0);
}

static void check_edge_spacing(void)
{
    int edge_index;
    /* The dark edge of a timed pulse is delayed by the skew, so the gap after it is shorter by that much. */
    for (edge_index = 1; edge_index < result.edge_count && edge_index < MAX_EVENTS; edge_index++) {
        CHECK(result.edge_time[edge_index] - result.edge_time[edge_index - 1]
              >= (long long)SCAN_MIN_EVENT_TICKS - SCAN_TIMED_EDGE_SKEW_TICKS);
    }
}

/* Slices that are complete in the model are those that end before the last event. */
static int measurable_slice_count(uint16_t slice_ticks)
{
    long long last_time = result.events[result.event_count - 1].time;
    int count = 0;
    while (count < result.slice_count && result.slice_start[count] + slice_ticks <= last_time) {
        count++;
    }
    return count;
}

/* Tolerance depends on the slice kind; the signed error of SHORT kinds is added to the matching bias. */
static void check_lit_ticks(long long lit, uint8_t value, uint16_t slice_ticks, struct bias *pulse_bias, struct bias *gap_bias)
{
    uint16_t on_ticks = slice_on_ticks(value, slice_ticks);
    struct slice_plan plan = slice_plan_for(on_ticks, slice_ticks);
    long long error = lit - on_ticks;

    switch (plan.kind) {
    case SLICE_DARK:
        CHECK_EQ(lit, 0);
        break;
    case SLICE_FULL:
        CHECK(llabs(lit - (slice_ticks - LIT_DELAY_TICKS)) <= FULL_TOLERANCE_TICKS);
        break;
    case SLICE_TIMED_PULSE:
        CHECK(llabs(error) <= TIMED_TOLERANCE_TICKS);
        break;
    case SLICE_SHORT_PULSE:
    case SLICE_SHORT_GAP:
        CHECK(llabs(error) <= SHORT_TOLERANCE_TICKS);
        {
            struct bias *bias = plan.kind == SLICE_SHORT_PULSE ? pulse_bias : gap_bias;
            if (bias != NULL) {
                bias->sum += error;
                bias->count++;
            }
        }
        break;
    }
}

static void check_mean_error(const struct bias *bias)
{
    /* |sum / count| <= MEAN_TOLERANCE_TICKS, without division. */
    CHECK(llabs(bias->sum) <= MEAN_TOLERANCE_TICKS * bias->count);
}

static void check_steady_state(uint32_t clock_hz, uint16_t now, const uint8_t *values)
{
    static long long lit_ticks[MAX_SLICES];
    uint16_t slice_ticks = (uint16_t)slice_ticks_for_clock(clock_hz);
    int measurable;
    int slice_index;
    int index;

    for (index = 0; index < BOARD_SLOT_COUNT; index++) {
        brightness[index] = values[index];
    }
    run(clock_hz, now, STEADY_FRAMES * BOARD_SLOT_COUNT, NULL, 0);
    check_slice_timing(slice_ticks);
    check_edge_spacing();
    measure(slice_ticks, lit_ticks);

    measurable = measurable_slice_count(slice_ticks);
    CHECK(measurable >= (STEADY_FRAMES - 1) * BOARD_SLOT_COUNT);
    for (slice_index = 0; slice_index < measurable; slice_index++) {
        check_lit_ticks(lit_ticks[slice_index], values[result.slice_slot[slice_index]], slice_ticks, NULL, NULL);
    }
}

static void check_change(uint32_t clock_hz, uint16_t now, const uint8_t *before, const uint8_t *after)
{
    static long long lit_ticks[MAX_SLICES];
    uint16_t slice_ticks = (uint16_t)slice_ticks_for_clock(clock_hz);
    int measurable;
    int slice_index;
    int index;

    for (index = 0; index < BOARD_SLOT_COUNT; index++) {
        brightness[index] = before[index];
    }
    run(clock_hz, now, CHANGE_FRAMES * BOARD_SLOT_COUNT, after, 2 * BOARD_SLOT_COUNT + 7);
    check_slice_timing(slice_ticks);
    check_edge_spacing();
    measure(slice_ticks, lit_ticks);
    CHECK(result.change_edge_index >= 0);

    measurable = measurable_slice_count(slice_ticks);
    for (slice_index = 1; slice_index < measurable; slice_index++) {
        /* The plan of a slice is read in the advance that follows the previous slice start. */
        int read_edge = result.slice_start_edge_index[slice_index - 1];
        const uint8_t *values = read_edge < result.change_edge_index ? before : after;
        check_lit_ticks(lit_ticks[slice_index], values[result.slice_slot[slice_index]], slice_ticks, NULL, NULL);
    }
}

/* One run with `value` on `slot` only; measures that slot in every complete frame. */
static void check_sweep_point(uint32_t clock_hz, uint8_t slot, uint8_t value, struct bias *pulse_bias, struct bias *gap_bias)
{
    static long long lit_ticks[MAX_SLICES];
    uint16_t slice_ticks = (uint16_t)slice_ticks_for_clock(clock_hz);
    int measurable;
    int slice_index;
    int index;

    for (index = 0; index < BOARD_SLOT_COUNT; index++) {
        brightness[index] = (index == slot) ? value : 0;
    }
    run(clock_hz, 100u, SWEEP_FRAMES * BOARD_SLOT_COUNT, NULL, 0);
    measure(slice_ticks, lit_ticks);
    measurable = measurable_slice_count(slice_ticks);
    for (slice_index = 0; slice_index < measurable; slice_index++) {
        if (result.slice_slot[slice_index] == slot) {
            check_lit_ticks(lit_ticks[slice_index], value, slice_ticks, pulse_bias, gap_bias);
        } else {
            CHECK_EQ(lit_ticks[slice_index], 0);
        }
    }
}

static const uint32_t clocks[] = { 8000000u, 10000000u };
#define CLOCK_COUNT (sizeof clocks / sizeof clocks[0])

/* Slot 0 has its pattern on port A only, slot 8 on port D only, slot 1 on both. */
static const uint8_t sweep_slots[] = { 0, 8, 1 };

static void test_brightness_sweep(void)
{
    size_t clock_index;
    size_t slot_index;
    unsigned value;

    for (clock_index = 0; clock_index < CLOCK_COUNT; clock_index++) {
        struct bias pulse_bias = { 0, 0 };
        struct bias gap_bias = { 0, 0 };
        for (slot_index = 0; slot_index < sizeof sweep_slots; slot_index++) {
            for (value = 0; value <= 255u; value++) {
                check_sweep_point(clocks[clock_index], sweep_slots[slot_index], (uint8_t)value, &pulse_bias, &gap_bias);
            }
        }
        CHECK(pulse_bias.count > 0 && gap_bias.count > 0);
        check_mean_error(&pulse_bias);
        check_mean_error(&gap_bias);
    }
}

static void test_steady_state(void)
{
    static const uint8_t single_values[] = { 0, 1, 2, 28, 29, 30, 127, 128, 226, 227, 253, 254, 255 };
    static const uint16_t start_times[START_TIMES_COUNT] = { 100u, 0xF800u };
    uint8_t values[BOARD_SLOT_COUNT];
    size_t clock_index;
    size_t start_index;
    size_t value_index;
    int slot;

    for (clock_index = 0; clock_index < CLOCK_COUNT; clock_index++) {
        for (start_index = 0; start_index < START_TIMES_COUNT; start_index++) {
            uint32_t clock_hz = clocks[clock_index];
            uint16_t now = start_times[start_index];

            for (value_index = 0; value_index < sizeof single_values; value_index++) {
                for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
                    values[slot] = single_values[value_index];
                }
                check_steady_state(clock_hz, now, values);
            }
            for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
                values[slot] = (uint8_t)(slot * 255 / (BOARD_SLOT_COUNT - 1));
            }
            check_steady_state(clock_hz, now, values);
            for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
                values[slot] = single_values[(slot * 5 + 3) % sizeof single_values];
            }
            check_steady_state(clock_hz, now, values);
        }
    }
}

static void test_change_in_the_middle(void)
{
    uint8_t before[BOARD_SLOT_COUNT];
    uint8_t after[BOARD_SLOT_COUNT];
    size_t clock_index;
    int slot;

    for (slot = 0; slot < BOARD_SLOT_COUNT; slot++) {
        before[slot] = (uint8_t)(slot * 11);
        after[slot] = (uint8_t)(255 - slot * 7);
    }
    for (clock_index = 0; clock_index < CLOCK_COUNT; clock_index++) {
        check_change(clocks[clock_index], 5000u, before, after);
        check_change(clocks[clock_index], 0xFFF0u, after, before);
    }
}

static void set_all(uint8_t value)
{
    int index;
    for (index = 0; index < BOARD_SLOT_COUNT; index++) {
        brightness[index] = value;
    }
}

static uint32_t clock_for_slice_ticks(uint32_t slice_ticks)
{
    return slice_ticks * SLICE_FRAMES_PER_SECOND * SLICE_SLOTS_PER_FRAME;
}

static void test_init_limits(void)
{
    set_all(0);
    CHECK(!scan_core_init(&core, 1000000u, brightness, 0));
    CHECK(!scan_core_init(&core, 100000000u, brightness, 0));
    CHECK(scan_core_init(&core, 8000000u, brightness, 0));
    CHECK(scan_core_init(&core, 10000000u, brightness, 0));
    /* Boundaries: 3 * SCAN_MIN_EVENT_TICKS is accepted, one less is not; SCAN_MAX_SLICE_TICKS likewise. */
    CHECK(scan_core_init(&core, clock_for_slice_ticks(3u * SCAN_MIN_EVENT_TICKS), brightness, 0));
    CHECK(!scan_core_init(&core, clock_for_slice_ticks(3u * SCAN_MIN_EVENT_TICKS - 1u), brightness, 0));
    CHECK(scan_core_init(&core, clock_for_slice_ticks(SCAN_MAX_SLICE_TICKS), brightness, 0));
    CHECK(!scan_core_init(&core, clock_for_slice_ticks(SCAN_MAX_SLICE_TICKS + 1u), brightness, 0));
}

static void test_first_edge(void)
{
    set_all(255);
    CHECK(scan_core_init(&core, 10000000u, brightness, 1234u));
    CHECK_EQ(scan_core_edge_time(&core), 1234 + SCAN_FIRST_EDGE_DELAY_TICKS);
    CHECK_EQ(scan_core_edge(&core)->loops, 0);
    CHECK_EQ(scan_core_edge(&core)->first.port_a, charlieplex_slot_pattern(0).port_a);
    CHECK_EQ(scan_core_edge(&core)->first.port_d, charlieplex_slot_pattern(0).port_d);
}

int main(void)
{
    test_init_limits();
    test_first_edge();
    test_brightness_sweep();
    test_steady_state();
    test_change_in_the_middle();
    CHECK_FINISH();
}
