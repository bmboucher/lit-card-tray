#include "battery.h"

#include <string.h>

#include "board.h"

#define FULL_SCALE_READING 1023u
#define FULL_PERCENT 100u

/* Charge left against the voltage of a resting Li-ion cell; straight lines between the points. */
struct point {
    uint16_t millivolts;
    uint8_t percent;
};

static const struct point curve[] = {
    { 3300u, 0u },  { 3600u, 5u },  { 3700u, 12u }, { 3750u, 25u }, { 3800u, 40u },
    { 3850u, 55u }, { 3950u, 70u }, { 4050u, 85u }, { 4150u, 95u }, { 4200u, 100u },
};

#define CURVE_POINTS (sizeof curve / sizeof curve[0])

static uint16_t to_millivolts(uint16_t reading)
{
    return (uint16_t)((uint32_t)reading * CONFIG_BATTERY_FULL_SCALE_MV / FULL_SCALE_READING);
}

static void forget_readings(struct battery *battery)
{
    battery->reading_count = 0u;
    battery->next_reading = 0u;
}

/* Without a battery nothing is kept, so that the next one starts afresh. */
static void forget_battery(struct battery *battery)
{
    battery->present = false;
    battery->low = false;
    battery->low_count = 0u;
    battery->ok_count = 0u;
    forget_readings(battery);
}

void battery_init(struct battery *battery)
{
    memset(battery, 0, sizeof *battery);
}

/* Two samples in a row change the answer; a reading between the two limits breaks the row. */
static void add_charger_reading(struct battery *battery, uint16_t reading)
{
    bool differs = battery->charging ? reading <= CONFIG_CHARGER_OFF_READING : reading >= CONFIG_CHARGER_ON_READING;

    if (!differs) {
        battery->charger_count = 0u;
    } else if (++battery->charger_count >= 2u) {
        battery->charging = !battery->charging;
        battery->charger_count = 0u;
        /* Charging shifts the cell voltage, so older readings do not fit the new state. */
        forget_readings(battery);
    }
}

static void add_battery_reading(struct battery *battery, uint16_t reading, bool rail_off)
{
    uint16_t millivolts = to_millivolts(reading);

    if (millivolts < CONFIG_BATTERY_ABSENT_MV) {
        forget_battery(battery);
        return;
    }
    battery->present = true;
    battery->last_reading = reading;
    if (rail_off) {
        battery->readings[battery->next_reading] = reading;
        battery->next_reading = (uint8_t)((battery->next_reading + 1u) % CONFIG_BATTERY_FILTER_SAMPLES);
        if (battery->reading_count < CONFIG_BATTERY_FILTER_SAMPLES) {
            battery->reading_count++;
        }
    }

    if (millivolts >= CONFIG_BATTERY_LOW_MV) {
        battery->low_count = 0u;
    } else if (battery->low_count < CONFIG_BATTERY_FILTER_SAMPLES) {
        battery->low_count++;
    }
    if (millivolts < CONFIG_BATTERY_OK_MV) {
        battery->ok_count = 0u;
    } else if (battery->ok_count < CONFIG_BATTERY_FILTER_SAMPLES) {
        battery->ok_count++;
    }
    if (battery->low_count >= CONFIG_BATTERY_FILTER_SAMPLES) {
        battery->low = true;
    } else if (battery->ok_count >= CONFIG_BATTERY_FILTER_SAMPLES) {
        battery->low = false;
    }
}

bool battery_add_sample(struct battery *battery, uint16_t battery_reading, uint16_t charger_reading,
                        bool rail_off)
{
    bool present = battery->present;
    bool low = battery->low;
    bool charging = battery->charging;

    add_charger_reading(battery, charger_reading);
    add_battery_reading(battery, battery_reading, rail_off);
    return battery->present != present || battery->low != low || battery->charging != charging;
}

void battery_trust_first_sample(struct battery *battery, uint16_t charger_reading)
{
    battery->charging = charger_reading >= CONFIG_CHARGER_ON_READING;
    battery->charger_count = 0u;
    battery->low = battery->present && to_millivolts(battery->last_reading) < CONFIG_BATTERY_LOW_MV;
}

bool battery_blocks(const struct battery *battery)
{
    return battery->present && battery->low && !battery->charging;
}

uint16_t battery_millivolts(const struct battery *battery)
{
    uint16_t sum = 0u; /* at most FILTER_SAMPLES * 1023 */
    uint8_t index;

    if (!battery->present) {
        return 0u;
    }
    if (battery->reading_count == 0u) {
        return to_millivolts(battery->last_reading);
    }
    for (index = 0u; index < battery->reading_count; index++) {
        sum = (uint16_t)(sum + battery->readings[index]);
    }
    return to_millivolts((uint16_t)((sum + battery->reading_count / 2u) / battery->reading_count));
}

uint8_t battery_percent(const struct battery *battery)
{
    uint16_t millivolts = battery_millivolts(battery);
    uint8_t index;

    if (battery->charging) {
        millivolts = millivolts > CONFIG_BATTERY_CHARGE_OFFSET_MV
            ? (uint16_t)(millivolts - CONFIG_BATTERY_CHARGE_OFFSET_MV) : 0u;
    }
    if (millivolts <= curve[0].millivolts) {
        return 0u;
    }
    for (index = 1u; index < CURVE_POINTS; index++) {
        if (millivolts <= curve[index].millivolts) {
            const struct point *low = &curve[index - 1u];
            const struct point *high = &curve[index];
            uint32_t rise = (uint32_t)(millivolts - low->millivolts) * (uint8_t)(high->percent - low->percent);

            return (uint8_t)(low->percent + rise / (uint16_t)(high->millivolts - low->millivolts));
        }
    }
    return FULL_PERCENT;
}

uint8_t battery_gauge_slots(const struct battery *battery)
{
    uint8_t slots;

    if (!battery->present) {
        return 0u;
    }
    /* Rounded to the nearest slot. */
    slots = (uint8_t)(((uint16_t)BOARD_SLOTS_PER_DRIVER * battery_percent(battery) + FULL_PERCENT / 2u)
                      / FULL_PERCENT);
    return slots == 0u ? 1u : slots;
}
