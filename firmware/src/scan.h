/*
 * Timer interrupt that drives the line pins. AVR only.
 */
#ifndef SCAN_H
#define SCAN_H

#include <stdbool.h>
#include <stdint.h>

/* Distance from the compare value to the counter below which the compare is moved later. */
#define SCAN_ARM_MARGIN_TICKS 32

/* Configures TCA0 (free-running, clock = CPU clock) and the scheduler. Returns false for an unusable clock. */
bool scan_init(uint32_t clock_hz);

/* Arms the first edge and enables the compare interrupt. Call after scan_init and the level 1 vector setup. */
void scan_start(void);

#endif /* SCAN_H */
