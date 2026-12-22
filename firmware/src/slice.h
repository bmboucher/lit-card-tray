/*
 * Timing of one slot slice: how long the slot is lit and which kind of edge
 * sequence produces it. Portable C (no AVR headers).
 *
 * One brightness step is about 22 timer ticks at 8 MHz, shorter than the entry
 * time of an interrupt, so the shortest pulses and gaps cannot be made with
 * separate compare matches. Each slice therefore has one of five kinds.
 */
#ifndef SLICE_H
#define SLICE_H

#include <stdint.h>

#define SLICE_FRAMES_PER_SECOND 60u
#define SLICE_SLOTS_PER_FRAME 24u
#define SLICE_BRIGHTNESS_MAX 255u

/* Smallest spacing between two compare-match edges; the timer handler must finish well inside it. */
#define SCAN_MIN_EVENT_TICKS 640u

/*
 * Cycle accounting for the edge routine in scan_edges.S (AVRxt: out 1, movw 1, sbiw 2, breq 1 not taken,
 * brne 2 taken / 1 not taken). The four outs of the first edge are at cycles 0..3, movw at 4, sbiw at 5-6,
 * breq at 7 and the loop at 8..4*loops+6 (4*loops-1 cycles), so the four outs of the second edge are at
 * cycles 4*loops+7 .. 4*loops+10. A pattern is lit when the later of its pin writes has happened and ends at
 * the first clearing write of the next edge (port A at its cycle 0 or 4*loops+7, port D one cycle later):
 *   - lit first, pins on one port: lit 4*loops+5 cycles; on two ports: 4*loops+4.
 *   - dark first: dark from the first clearing write until the lit pattern is complete,
 *     4*loops+9 cycles (one port) or 4*loops+10 (two ports).
 * The constants below use 5 and 9; the error is at most one tick.
 */
#define SCAN_PULSE_OVERHEAD_TICKS 5u
#define SCAN_GAP_OVERHEAD_TICKS 9u

/*
 * In scan_apply_edge the lit pattern is complete at the 3rd/4th out while the
 * next edge starts clearing at its 1st/2nd out, so the lit time is two ticks
 * shorter than the spacing of the two compare matches. The dark edge of a
 * timed pulse is therefore scheduled this much later.
 */
#define SCAN_TIMED_EDGE_SKEW_TICKS 2u

enum slice_kind {
    SLICE_DARK,        /* on_ticks == 0: write dark at slice start. */
    SLICE_FULL,        /* gap == 0: write lit at slice start and leave it. */
    SLICE_SHORT_PULSE, /* on_ticks < MIN: one interrupt writes lit, waits, writes dark. */
    SLICE_SHORT_GAP,   /* gap < MIN: one interrupt writes dark, waits, writes lit. */
    SLICE_TIMED_PULSE  /* two compare matches. */
};

struct slice_plan {
    enum slice_kind kind;
    /* SHORT_PULSE and TIMED_PULSE: on ticks. SHORT_GAP: gap ticks. DARK and FULL: 0. */
    uint16_t ticks;
};

/* Number of timer ticks in one slice for a given CPU clock. */
static inline uint32_t slice_ticks_for_clock(uint32_t clock_hz)
{
    uint32_t slices_per_second = SLICE_FRAMES_PER_SECOND * SLICE_SLOTS_PER_FRAME;
    return (clock_hz + slices_per_second / 2u) / slices_per_second;
}

/* On time in ticks for a brightness byte: 0 gives 0 and 255 gives slice_ticks. */
static inline uint16_t slice_on_ticks(uint8_t brightness, uint16_t slice_ticks)
{
    uint32_t scaled = (uint32_t)brightness * slice_ticks + SLICE_BRIGHTNESS_MAX / 2u;
    return (uint16_t)(scaled / SLICE_BRIGHTNESS_MAX);
}

/* Which edge sequence a slice with this on time uses. */
static inline struct slice_plan slice_plan_for(uint16_t on_ticks, uint16_t slice_ticks)
{
    struct slice_plan plan = { SLICE_TIMED_PULSE, on_ticks };
    uint16_t gap_ticks = (uint16_t)(slice_ticks - on_ticks);

    if (on_ticks == 0u) {
        plan.kind = SLICE_DARK;
        plan.ticks = 0u;
    } else if (gap_ticks == 0u) {
        plan.kind = SLICE_FULL;
        plan.ticks = 0u;
    } else if (on_ticks < SCAN_MIN_EVENT_TICKS) {
        plan.kind = SLICE_SHORT_PULSE;
    } else if (gap_ticks < SCAN_MIN_EVENT_TICKS) {
        plan.kind = SLICE_SHORT_GAP;
        plan.ticks = gap_ticks;
    }
    return plan;
}

/* Loop count for a wait of `ticks` after subtracting the routine's overhead; never below 1. */
static inline uint16_t slice_loops_for(uint16_t ticks, uint16_t overhead_ticks)
{
    /* Add 2 to round to nearest of the 4-tick loop; the check avoids unsigned underflow. */
    if (ticks + 2u <= overhead_ticks + 4u) {
        return 1u;
    }
    return (uint16_t)((ticks - overhead_ticks + 2u) / 4u);
}

#endif /* SLICE_H */
