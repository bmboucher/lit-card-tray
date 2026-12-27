#include "fake_hal.h"

#include <string.h>

#include "hal.h"

#define SUPPLY_MV 5000u
#define BOARD_DEAD_BELOW_MV 1500u

struct fake fake;

static void record_line(char first)
{
    if (fake.line_count < FAKE_LINE_LOG_SIZE) {
        fake.lines[fake.line_count++] = first;
    }
}

static void record(uint8_t step)
{
    /* Repeated steps (the boot polls) are recorded once. */
    if (fake.step_count > 0 && fake.steps[fake.step_count - 1] == step) {
        return;
    }
    if (fake.step_count < FAKE_LOG_SIZE) {
        fake.steps[fake.step_count++] = step;
    }
}

void fake_reset(void)
{
    memset(&fake, 0, sizeof fake);
    fake.rise_ms = 30;
    fake.fall_ms = 1500;
    fake.board_boot_ms = 270;
}

void fake_tick_ms(void)
{
    uint32_t up_step = SUPPLY_MV / fake.rise_ms + 1u;
    uint32_t down_step = SUPPLY_MV / fake.fall_ms + 1u;

    fake.now_ms++;
    if (fake.rail_switch && !fake.rail_broken) {
        fake.rail_mv = fake.rail_mv + up_step > SUPPLY_MV ? SUPPLY_MV : fake.rail_mv + up_step;
    } else {
        fake.rail_mv = fake.rail_mv > down_step ? fake.rail_mv - down_step : 0u;
    }
    if (fake.rail_mv < 4000u) {
        fake.rail_up_since_ms = fake.now_ms;
    }
    if (fake.rail_mv < BOARD_DEAD_BELOW_MV) {
        memset(fake.registers, 0, sizeof fake.registers);
    }
}

unsigned fake_lit_slots(void)
{
    unsigned lit = 0;
    unsigned board;
    unsigned index;

    for (board = 0; board < BOARD_DRIVER_COUNT; board++) {
        for (index = 0; index < BOARD_SLOTS_PER_DRIVER; index++) {
            lit += fake.registers[board][index] != 0;
        }
    }
    return lit;
}

void hal_set_rail_switch(bool on)
{
    if (!on && fake.bus_attached) {
        fake.violations++; /* the bus must be released first */
    }
    fake.rail_switch = on;
    record(on ? FAKE_SWITCH_ON : FAKE_SWITCH_OFF);
}

uint16_t hal_read_rail(void)
{
    return (uint16_t)((uint32_t)fake.rail_mv / 2u * 1023u / 3300u);
}

void hal_bus_attach(void)
{
    if (!fake.rail_switch) {
        fake.violations++;
    }
    fake.bus_attached = true;
    record(FAKE_ATTACH);
}

void hal_bus_release(void)
{
    fake.bus_attached = false;
    record(FAKE_RELEASE);
}

bool hal_bus_write(uint8_t address, const uint8_t values[BOARD_SLOTS_PER_DRIVER])
{
    unsigned board = (unsigned)(address - BOARD_I2C_ADDRESS_BASE);
    unsigned index;
    bool zeros = true;

    if (!fake.bus_attached || !fake.rail_switch || board >= BOARD_DRIVER_COUNT) {
        fake.violations++;
        return false;
    }
    for (index = 0; index < BOARD_SLOTS_PER_DRIVER; index++) {
        zeros = zeros && values[index] == 0;
    }
    if (zeros) {
        record(FAKE_WRITE_ZEROS);
    }
    if ((fake.missing_boards & (1u << board)) || fake.now_ms - fake.rail_up_since_ms < fake.board_boot_ms) {
        return false;
    }
    memcpy(fake.registers[board], values, BOARD_SLOTS_PER_DRIVER);
    fake.frames++;
    return true;
}

void hal_set_light_power(bool on)
{
    if (on && !fake.light_power) {
        fake.light_power_since_ms = fake.now_ms;
    }
    fake.light_power = on;
}

uint16_t hal_read_light(void)
{
    /* Powered long enough, and with the rail off and decayed. */
    if (!fake.light_power || fake.now_ms - fake.light_power_since_ms < 50u || fake.rail_switch
        || fake.rail_mv > 300u) {
        fake.violations++;
    }
    fake.light_reads++;
    return fake.light_reading;
}

uint16_t hal_read_battery(void)
{
    return fake.battery_reading;
}

uint16_t hal_read_charger(void)
{
    return fake.charger_reading;
}

uint8_t hal_read_jumpers(void)
{
    return fake.jumpers;
}

void hal_set_status_led(bool on)
{
    fake.status_led = on;
}

uint16_t hal_timer_count(void)
{
    return (uint16_t)(fake.now_ms * 7919u);
}

void hal_save_random(uint32_t state)
{
    fake.saved_random = state;
    fake.saves++;
}

void hal_log_light(uint16_t reading, bool dark)
{
    (void)reading;
    (void)dark;
    record_line('L');
}

void hal_log_state(uint8_t state, uint8_t count)
{
    record_line('S');
    fake.state_logs++;
    fake.last_state = state;
    fake.last_count = count;
}

void hal_log_boot(uint8_t version, uint8_t jumpers, uint8_t reset_flags)
{
    record_line('F');
    fake.boot_logs++;
    fake.boot_version = version;
    fake.boot_jumpers = jumpers;
    fake.boot_reset_flags = reset_flags;
}

void hal_log_button(uint8_t number, bool pressed)
{
    unsigned index = fake.button_logs;

    record_line('B');
    if (index >= FAKE_BUTTON_LOG_SIZE) {
        index = FAKE_BUTTON_LOG_SIZE - 1;
        memmove(fake.buttons, fake.buttons + 1, index * sizeof fake.buttons[0]);
    }
    fake.buttons[index].number = number;
    fake.buttons[index].pressed = pressed;
    fake.button_logs++;
}

void hal_log_battery(uint16_t battery_reading, uint16_t charger_reading)
{
    record_line('V');
    fake.battery_logs++;
    fake.logged_battery = battery_reading;
    fake.logged_charger = charger_reading;
}
