#include "scan_core.h"

static uint8_t slot_after(uint8_t slot)
{
    /* A compare is cheaper than the 16-bit division that % would compile to on the AVR. */
    return (uint8_t)(slot + 1u == BOARD_SLOT_COUNT ? 0u : slot + 1u);
}

static struct scan_edge make_start_edge(const struct scan_core *core, uint8_t slot, struct slice_plan plan)
{
    struct charlieplex_pattern lit = core->patterns[slot];
    struct charlieplex_pattern dark = charlieplex_dark_pattern();
    struct scan_edge edge = { dark, 0u, dark };

    switch (plan.kind) {
    case SLICE_DARK:
        break;
    case SLICE_FULL:
    case SLICE_TIMED_PULSE:
        edge.first = lit;
        break;
    case SLICE_SHORT_PULSE:
        edge.first = lit;
        edge.loops = slice_loops_for(plan.ticks, SCAN_PULSE_OVERHEAD_TICKS);
        edge.second = dark;
        break;
    case SLICE_SHORT_GAP:
        edge.loops = slice_loops_for(plan.ticks, SCAN_GAP_OVERHEAD_TICKS);
        edge.second = lit;
        break;
    }
    return edge;
}

static void prepare_next_slice(struct scan_core *core, uint8_t next_slot)
{
    uint16_t on_ticks = core->on_ticks[core->brightness[next_slot]];
    struct slice_plan plan = slice_plan_for(on_ticks, core->slice_ticks);

    core->next_start_edge = make_start_edge(core, next_slot, plan);
    core->next_has_timed_end = (plan.kind == SLICE_TIMED_PULSE);
    core->next_on_ticks = on_ticks;
}

static void begin_next_slice(struct scan_core *core)
{
    core->slot = slot_after(core->slot);
    core->slice_start = (uint16_t)(core->slice_start + core->slice_ticks);
    core->edge = core->next_start_edge;
    core->edge_time = core->slice_start;
    core->edge_is_slice_start = true;
    core->slice_has_timed_end = core->next_has_timed_end;
    core->slice_on_ticks = core->next_on_ticks;
}

static void begin_timed_end(struct scan_core *core)
{
    struct charlieplex_pattern dark = charlieplex_dark_pattern();

    core->edge.first = dark;
    core->edge.loops = 0u;
    core->edge.second = dark;
    core->edge_time = (uint16_t)(core->slice_start + core->slice_on_ticks + SCAN_TIMED_EDGE_SKEW_TICKS);
    core->edge_is_slice_start = false;
}

bool scan_core_init(struct scan_core *core, uint32_t clock_hz, const volatile uint8_t *brightness, uint16_t now)
{
    uint32_t slice_ticks_wide = slice_ticks_for_clock(clock_hz);
    uint16_t slice_ticks;
    uint16_t brightness_value;
    uint8_t slot;
    struct slice_plan plan;

    if (slice_ticks_wide < 3u * SCAN_MIN_EVENT_TICKS || slice_ticks_wide > SCAN_MAX_SLICE_TICKS) {
        return false;
    }
    slice_ticks = (uint16_t)slice_ticks_wide;
    core->slice_ticks = slice_ticks;
    core->brightness = brightness;
    for (brightness_value = 0u; brightness_value <= SLICE_BRIGHTNESS_MAX; brightness_value++) {
        core->on_ticks[brightness_value] = slice_on_ticks((uint8_t)brightness_value, slice_ticks);
    }
    for (slot = 0u; slot < BOARD_SLOT_COUNT; slot++) {
        core->patterns[slot] = charlieplex_slot_pattern(slot);
    }

    core->slot = 0u;
    core->slice_start = (uint16_t)(now + SCAN_FIRST_EDGE_DELAY_TICKS);
    core->slice_on_ticks = core->on_ticks[brightness[0]];
    plan = slice_plan_for(core->slice_on_ticks, slice_ticks);
    core->slice_has_timed_end = (plan.kind == SLICE_TIMED_PULSE);
    core->edge = make_start_edge(core, 0u, plan);
    core->edge_time = core->slice_start;
    core->edge_is_slice_start = true;
    return true;
}

const struct scan_edge *scan_core_edge(const struct scan_core *core)
{
    return &core->edge;
}

uint16_t scan_core_edge_time(const struct scan_core *core)
{
    return core->edge_time;
}

bool scan_core_advance(struct scan_core *core)
{
    bool started_frame = core->edge_is_slice_start && core->slot == 0u;

    if (core->edge_is_slice_start) {
        /* Reading the brightness here (one slice ahead) keeps the work out of the edge itself. */
        prepare_next_slice(core, slot_after(core->slot));
        if (core->slice_has_timed_end) {
            begin_timed_end(core);
            return started_frame;
        }
    }
    begin_next_slice(core);
    return started_frame;
}
