/*
 * The battery and the charger, from raw readings of BAT_SENSE and USB_SENSE: whether there is a cell, whether
 * it is too low to light LEDs, whether it is charging, and the value for the gauge. Portable C.
 */
#ifndef BATTERY_H
#define BATTERY_H

#include <stdbool.h>
#include <stdint.h>

#include "config.h"

struct battery {
    bool present;  /* the last sample was not below the absent limit */
    bool low;      /* set and cleared only after a run of samples */
    bool charging; /* the charger is plugged in */
    uint8_t low_count;
    uint8_t ok_count;
    uint8_t charger_count; /* samples in a row that disagree with `charging` */
    uint16_t last_reading;
    /* The last readings taken with the rail off, so without the load of the LEDs. */
    uint16_t readings[CONFIG_BATTERY_FILTER_SAMPLES];
    uint8_t reading_count; /* how many of them are filled */
    uint8_t next_reading;
};

/* No battery, not charging. */
void battery_init(struct battery *battery);

/*
 * Takes one raw reading of each input (0 to 1023); rail_off says that the driver rail was off. True when
 * present, low or charging has changed.
 */
bool battery_add_sample(struct battery *battery, uint16_t battery_reading, uint16_t charger_reading,
                        bool rail_off);

/*
 * After the first sample, at power-up: takes it as the answer without waiting for a run of samples, so that a low
 * battery does not light the LEDs after each restart.
 */
void battery_trust_first_sample(struct battery *battery, uint16_t charger_reading);

/* The LEDs must stay off: a battery that is low and not charging. */
bool battery_blocks(const struct battery *battery);

/*
 * Battery voltage: the average of the last readings with the rail off, of as many as there are yet; before the
 * first of them, the last reading. 0 without a battery.
 */
uint16_t battery_millivolts(const struct battery *battery);

/* Charge left, 0 to 100, estimated from the voltage. 0 without a battery. */
uint8_t battery_percent(const struct battery *battery);

/* Slots of one driver board to light for the gauge, 1 to 24; 0 without a battery. */
uint8_t battery_gauge_slots(const struct battery *battery);

#endif /* BATTERY_H */
