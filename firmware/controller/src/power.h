/*
 * Sequencer of the driver rail and the I2C bus. It never blocks: power_step is called again and again and
 * moves on when the measured rail voltage or a time limit says so. A request can be reversed at any time.
 * Portable C.
 */
#ifndef POWER_H
#define POWER_H

#include <stdbool.h>
#include <stdint.h>

#include "board.h"

/* All driver boards answered, as a bit mask. */
#define POWER_ALL_BOARDS ((uint8_t)((1u << BOARD_DRIVER_COUNT) - 1u))

enum power_phase {
    POWER_OFF,         /* switch off, bus released, rail decayed */
    POWER_RISING,      /* switch on, waiting for the rail */
    POWER_BOOTING,     /* bus attached, waiting for the driver boards to answer */
    POWER_ON,          /* ready for writes */
    POWER_BLANKING,    /* all zeros written, short wait */
    POWER_DISCHARGING, /* bus released, switch off, waiting for the rail to decay */
    POWER_FAULT        /* the rail did not come up; switch off, bus released */
};

struct power {
    enum power_phase phase;
    bool wanted;
    uint32_t phase_start_ms;
    uint32_t last_poll_ms;
    uint8_t present; /* bit n: the board at address base + n took the last write */
};

/* Releases the bus, switches the rail off and waits for it to decay. */
void power_init(struct power *power, uint32_t now_ms);

void power_request(struct power *power, bool on);

void power_step(struct power *power, uint32_t now_ms);

/* The frame can be written (or, after a fault, the caller should carry on without LEDs). */
bool power_is_ready(const struct power *power);

/* Writes a whole frame to all six boards and records which of them took it. Does nothing unless POWER_ON. */
void power_write_frame(struct power *power, const uint8_t frame[BOARD_SLOT_COUNT]);

#endif /* POWER_H */
