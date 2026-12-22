#include "scan.h"

#include <avr/interrupt.h>
#include <avr/io.h>

#include "board.h"
#include "regmap.h"
#include "scan_core.h"

/* The edge routine in scan_edges.S. */
void scan_apply_edge(uint8_t first_a, uint8_t first_d, uint16_t loops, uint8_t second_a, uint8_t second_d);

_Static_assert(BOARD_PORT_OF_PF3 == BOARD_PORT_ID_F, "TP1 must be on port F");
_Static_assert(BOARD_PORT_OF_PF4 == BOARD_PORT_ID_F, "TP2 must be on port F");

#define TP1_MASK BOARD_MASK_PF3 /* toggles at the start of every frame */
#define TP2_MASK BOARD_MASK_PF4 /* high while the handler body runs */
#define TIMER_PERIOD 0xFFFFu

static struct scan_core core;

bool scan_init(uint32_t clock_hz)
{
    TCA0.SINGLE.CTRLB = TCA_SINGLE_WGMODE_NORMAL_gc;
    TCA0.SINGLE.PER = TIMER_PERIOD;
    TCA0.SINGLE.CNT = 0u;
    /* The counter is stopped until scan_start, so "now" is 0 for the scheduler. */
    return scan_core_init(&core, clock_hz, regmap_brightness, 0u);
}

void scan_start(void)
{
    TCA0.SINGLE.CMP0 = scan_core_edge_time(&core);
    TCA0.SINGLE.INTFLAGS = TCA_SINGLE_CMP0_bm;
    TCA0.SINGLE.INTCTRL = TCA_SINGLE_CMP0_bm;
    TCA0.SINGLE.CTRLA = TCA_SINGLE_CLKSEL_DIV1_gc | TCA_SINGLE_ENABLE_bm;
}

static void make_edge(void)
{
    /* Always load all five arguments: a branch before the first pin write would make some edges later than others. */
    scan_apply_edge(core.edge.first.port_a, core.edge.first.port_d, core.edge.loops,
                    core.edge.second.port_a, core.edge.second.port_d);
}

/*
 * Writes the next compare value. If the handler ran so late that the target is
 * already closer than the margin (or passed), the compare is moved to
 * CNT + margin: a compare value the counter has already passed would not match
 * again until the counter wraps, leaving one slot lit for a whole wrap.
 */
static void arm_next_compare(uint16_t target)
{
    TCA0.SINGLE.CMP0 = target;
    if ((int16_t)(target - TCA0.SINGLE.CNT) < SCAN_ARM_MARGIN_TICKS) {
        TCA0.SINGLE.CMP0 = (uint16_t)(TCA0.SINGLE.CNT + SCAN_ARM_MARGIN_TICKS);
        /* The counter may have matched the old value during the rewrite; that match is not an edge time. */
        TCA0.SINGLE.INTFLAGS = TCA_SINGLE_CMP0_bm;
    }
}

ISR(TCA0_CMP0_vect)
{
    /* TP2 covers the edge and its wait loop. The barrier keeps the compiler from moving loads before this write. */
    VPORTF.OUT |= TP2_MASK;
    __asm__ volatile("" ::: "memory");
    make_edge();
    TCA0.SINGLE.INTFLAGS = TCA_SINGLE_CMP0_bm;
    if (scan_core_advance(&core)) {
        VPORTF.IN = TP1_MASK;
    }
    arm_next_compare(scan_core_edge_time(&core));
    VPORTF.OUT &= (uint8_t)~TP2_MASK;
}
