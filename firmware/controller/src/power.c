#include "power.h"

#include "config.h"
#include "hal.h"
#include "slots.h"

static void enter(struct power *power, enum power_phase phase, uint32_t now_ms)
{
    power->phase = phase;
    power->phase_start_ms = now_ms;
}

static uint8_t write_boards(const uint8_t *frame, uint8_t stride)
{
    uint8_t present = 0u;
    uint8_t board;

    for (board = 0u; board < BOARD_DRIVER_COUNT; board++) {
        if (hal_bus_write((uint8_t)(BOARD_I2C_ADDRESS_BASE + board), frame + (uint16_t)board * stride)) {
            present |= (uint8_t)(1u << board);
        }
    }
    return present;
}

static uint8_t write_zeros(void)
{
    static const uint8_t zeros[BOARD_SLOTS_PER_DRIVER] = { 0 };

    return write_boards(zeros, 0u);
}

static void switch_off(struct power *power, enum power_phase phase, uint32_t now_ms)
{
    hal_bus_release();
    hal_set_rail_switch(false);
    enter(power, phase, now_ms);
}

static void start_rising(struct power *power, uint32_t now_ms)
{
    hal_set_rail_switch(true);
    enter(power, POWER_RISING, now_ms);
}

static void step_rising(struct power *power, uint32_t now_ms)
{
    uint16_t rail = hal_read_rail();
    bool timed_out = now_ms - power->phase_start_ms >= CONFIG_RAIL_UP_TIMEOUT_MS;

    if (!power->wanted) {
        switch_off(power, POWER_DISCHARGING, now_ms);
    } else if (rail >= CONFIG_RAIL_UP_READING || (timed_out && rail >= CONFIG_RAIL_FAULT_READING)) {
        hal_bus_attach();
        enter(power, POWER_BOOTING, now_ms);
        power->last_poll_ms = now_ms - CONFIG_BOOT_POLL_MS;
    } else if (timed_out) {
        switch_off(power, POWER_FAULT, now_ms);
    }
}

static void step_booting(struct power *power, uint32_t now_ms)
{
    if (!power->wanted) {
        /* Nothing has been lit yet, so there is nothing to blank. */
        switch_off(power, POWER_DISCHARGING, now_ms);
        return;
    }
    if (now_ms - power->last_poll_ms < CONFIG_BOOT_POLL_MS) {
        return;
    }
    power->last_poll_ms = now_ms;
    power->present = write_zeros();
    if (power->present == POWER_ALL_BOARDS || now_ms - power->phase_start_ms >= CONFIG_BOOT_TIMEOUT_MS) {
        enter(power, POWER_ON, now_ms);
    }
}

static void step_discharging(struct power *power, uint32_t now_ms)
{
    uint16_t rail = hal_read_rail();

    if (power->wanted && rail >= CONFIG_RAIL_UP_READING) {
        /* The driver boards have seen no dip yet, so they can be used again at once. */
        start_rising(power, now_ms);
    } else if (rail <= CONFIG_RAIL_OFF_READING || now_ms - power->phase_start_ms >= CONFIG_RAIL_OFF_TIMEOUT_MS) {
        /* A rail that has started to fall is let fall all the way, so that the driver boards reset cleanly. */
        enter(power, POWER_OFF, now_ms);
    }
}

void power_init(struct power *power, uint32_t now_ms)
{
    power->wanted = false;
    power->present = 0u;
    power->last_poll_ms = now_ms;
    switch_off(power, POWER_DISCHARGING, now_ms);
}

void power_request(struct power *power, bool on)
{
    power->wanted = on;
}

void power_step(struct power *power, uint32_t now_ms)
{
    switch (power->phase) {
    case POWER_OFF:
        if (power->wanted) {
            start_rising(power, now_ms);
        }
        break;
    case POWER_RISING:
        step_rising(power, now_ms);
        break;
    case POWER_BOOTING:
        step_booting(power, now_ms);
        break;
    case POWER_ON:
        if (!power->wanted) {
            (void)write_zeros();
            enter(power, POWER_BLANKING, now_ms);
        }
        break;
    case POWER_BLANKING:
        if (power->wanted) {
            enter(power, POWER_ON, now_ms);
        } else if (now_ms - power->phase_start_ms >= CONFIG_BLANK_MS) {
            switch_off(power, POWER_DISCHARGING, now_ms);
        }
        break;
    case POWER_DISCHARGING:
        step_discharging(power, now_ms);
        break;
    case POWER_FAULT:
        if (!power->wanted) {
            enter(power, POWER_DISCHARGING, now_ms);
        }
        break;
    }
}

bool power_is_ready(const struct power *power)
{
    return power->wanted && (power->phase == POWER_ON || power->phase == POWER_FAULT);
}

void power_write_frame(struct power *power, const uint8_t frame[BOARD_SLOT_COUNT])
{
    if (power->phase == POWER_ON) {
        power->present = write_boards(frame, BOARD_SLOTS_PER_DRIVER);
    }
}
