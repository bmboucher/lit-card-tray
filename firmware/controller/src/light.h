/*
 * Light / dark decision with hysteresis and the dark hold time. Portable C.
 */
#ifndef LIGHT_H
#define LIGHT_H

#include <stdbool.h>
#include <stdint.h>

struct light {
    bool dark;              /* answer of the hysteresis */
    bool sampled;           /* a sample has arrived since the hold was restarted */
    uint32_t hold_start_ms; /* dark since, at the earliest */
};

void light_init(struct light *light);

/* Restarts the dark hold time; the light / dark answer is kept. */
void light_restart_hold(struct light *light, uint32_t now_ms);

/* Takes one reading (0 .. 1023, more dark = higher). */
void light_add_sample(struct light *light, uint16_t reading, uint32_t now_ms);

/* True when it has been dark, by at least one sample, since the restart and for the hold time. */
bool light_dark_held(const struct light *light, uint32_t now_ms);

#endif /* LIGHT_H */
