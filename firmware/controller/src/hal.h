/*
 * Everything the portable code asks of the hardware. hal_avr.c and twi.c implement it on the board; the host
 * tests implement it with a model.
 */
#ifndef HAL_H
#define HAL_H

#include <stdbool.h>
#include <stdint.h>

#include "board.h"

/* SW_EN: true switches the driver rail on. */
void hal_set_rail_switch(bool on);

/* ADC reading of VSENSE (half the rail voltage). */
uint16_t hal_read_rail(void);

/* Releases SDA and SCL, powers the pull-ups and enables the TWI host. Only with the rail up. */
void hal_bus_attach(void);

/* Disables the TWI host, then drives the pull-up supply, SDA and SCL low. */
void hal_bus_release(void);

/* Writes all 24 brightness registers of one driver board. False when the board does not take them. */
bool hal_bus_write(uint8_t address, const uint8_t values[BOARD_SLOTS_PER_DRIVER]);

/* LIGHT_PWR, the supply of the light sensor's divider. */
void hal_set_light_power(bool on);

/* ADC reading of the light sensor node (more dark = higher). */
uint16_t hal_read_light(void);

/* ADC reading of BAT_SENSE (half the battery voltage). */
uint16_t hal_read_battery(void);

/* ADC reading of USB_SENSE (half the voltage of the charger pin). */
uint16_t hal_read_charger(void);

/* The eight count jumpers, closed = 1; the pull-ups are on only during the read. */
uint8_t hal_read_jumpers(void);

void hal_set_status_led(bool on);

/* A fast counter's value at the last edge of the button pin. */
uint16_t hal_timer_count(void);

/* Stores the random generator state in EEPROM. */
void hal_save_random(uint32_t state);

/* Debug UART output. */
/* Once at start: the firmware version, the raw jumper value and the reset flags register. */
void hal_log_boot(uint8_t version, uint8_t jumpers, uint8_t reset_flags);
/* A debounced change of the button; its number is always 1. */
void hal_log_button(uint8_t number, bool pressed);
void hal_log_light(uint16_t reading, bool dark);
void hal_log_state(uint8_t state, uint8_t count);
/* The raw readings of the battery and the charger. */
void hal_log_battery(uint16_t battery_reading, uint16_t charger_reading);

#endif /* HAL_H */
