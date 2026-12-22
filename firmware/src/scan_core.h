/*
 * Scheduler of the scan: decides which pin pattern to write at which timer
 * count. Portable C (no AVR headers) so that it runs in host tests against a
 * simulated timer.
 */
#ifndef SCAN_CORE_H
#define SCAN_CORE_H

#include <stdbool.h>
#include <stdint.h>

#include "board.h"
#include "charlieplex.h"
#include "slice.h"

/* One compare-match action: write `first`; if loops != 0, wait that many loops, then write `second`. */
struct scan_edge {
    struct charlieplex_pattern first;
    uint16_t loops;
    struct charlieplex_pattern second;
};

/*
 * Largest accepted slice length in ticks. scan.c compares timer counts as a signed 16-bit difference, which
 * is only correct for spans shorter than 32768 ticks, so the limit stays well below that.
 */
#define SCAN_MAX_SLICE_TICKS 32000u
/* Ticks between scan_core_init and the first edge. */
#define SCAN_FIRST_EDGE_DELAY_TICKS 1000u

struct scan_core {
    /* Fields used on every interrupt come first, so that the AVR can reach them with short offsets. */
    const volatile uint8_t *brightness;
    uint16_t slice_ticks;
    struct scan_edge edge;      /* edge to make at the next compare match */
    uint16_t edge_time;         /* timer count of that compare match */
    bool edge_is_slice_start;   /* the pending edge starts the slice of `slot` */
    uint8_t slot;
    uint16_t slice_start;       /* start time of the slice of `slot` */
    bool slice_has_timed_end;   /* slice of `slot` is TIMED_PULSE and needs a dark edge */
    uint16_t slice_on_ticks;    /* on time of the slice of `slot` */
    struct scan_edge next_start_edge; /* start edge of the following slice, prepared early */
    bool next_has_timed_end;
    uint16_t next_on_ticks;
    struct charlieplex_pattern patterns[BOARD_SLOT_COUNT];
    uint16_t on_ticks[SLICE_BRIGHTNESS_MAX + 1u];
};

/*
 * Prepares the first edge (start of slot 0) at now + SCAN_FIRST_EDGE_DELAY_TICKS.
 * Returns false, and leaves the core unusable, when the clock gives a slice
 * shorter than 3 * SCAN_MIN_EVENT_TICKS or longer than SCAN_MAX_SLICE_TICKS.
 */
bool scan_core_init(struct scan_core *core, uint32_t clock_hz, const volatile uint8_t *brightness, uint16_t now);

/* The edge to make at the next compare match. */
const struct scan_edge *scan_core_edge(const struct scan_core *core);

/* The timer count of that compare match. */
uint16_t scan_core_edge_time(const struct scan_core *core);

/*
 * Call right after making that edge: works out the following edge and its
 * time. Returns true when the edge just made started slot 0 (a new frame).
 */
bool scan_core_advance(struct scan_core *core);

#endif /* SCAN_CORE_H */
