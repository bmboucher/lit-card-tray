/*
 * Model of the board for the host tests: a driver rail that ramps up and down, six driver boards that answer
 * only some time after the rail is up and lose their registers without it, the sensor, the jumpers and the
 * EEPROM. It also counts every breach of the hardware rules.
 */
#ifndef FAKE_HAL_H
#define FAKE_HAL_H

#include <stdbool.h>
#include <stdint.h>

#include "board.h"

#define FAKE_LOG_SIZE 32
#define FAKE_BUTTON_LOG_SIZE 16
#define FAKE_LINE_LOG_SIZE 8

/* Steps recorded in order. */
enum fake_step {
    FAKE_SWITCH_ON = 1,
    FAKE_SWITCH_OFF,
    FAKE_ATTACH,
    FAKE_RELEASE,
    FAKE_WRITE_ZEROS
};

struct fake_button_log {
    uint8_t number;
    bool pressed;
};

struct fake {
    /* settings */
    uint32_t rise_ms;
    uint32_t fall_ms;
    bool rail_broken;
    uint8_t missing_boards; /* bit mask */
    uint32_t board_boot_ms;
    uint16_t light_reading;
    uint16_t battery_reading;
    uint16_t charger_reading;
    uint8_t jumpers;

    /* state */
    uint32_t now_ms;
    uint32_t rail_mv;
    uint32_t rail_up_since_ms;
    bool rail_switch;
    bool bus_attached;
    bool light_power;
    uint32_t light_power_since_ms;
    bool status_led;
    uint8_t registers[BOARD_DRIVER_COUNT][BOARD_SLOTS_PER_DRIVER];
    uint32_t saved_random;

    /* observations */
    unsigned frames;      /* writes accepted by a board */
    unsigned saves;
    unsigned light_reads;
    unsigned violations;  /* bus used without rail, pull-ups without rail, light read with rail, ... */
    unsigned step_count;
    uint8_t steps[FAKE_LOG_SIZE];

    /* debug output */
    unsigned boot_logs;
    uint8_t boot_version;
    uint8_t boot_jumpers;
    uint8_t boot_reset_flags;
    unsigned state_logs;
    uint8_t last_state;
    uint8_t last_count;
    unsigned button_logs;                                  /* all of them */
    struct fake_button_log buttons[FAKE_BUTTON_LOG_SIZE];  /* the last ones, oldest first */
    unsigned battery_logs;
    uint16_t logged_battery;
    uint16_t logged_charger;
    unsigned line_count;
    char lines[FAKE_LINE_LOG_SIZE]; /* the first letters of the first debug lines */
};

extern struct fake fake;

void fake_reset(void);

/* Moves time forward by one millisecond. */
void fake_tick_ms(void);

/* Number of slots whose register is not zero. */
unsigned fake_lit_slots(void);

#endif /* FAKE_HAL_H */
