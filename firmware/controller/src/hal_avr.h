/*
 * Pins, ADC, debug UART and EEPROM of the board. AVR only. Most functions of hal.h are implemented in hal_avr.c.
 */
#ifndef HAL_AVR_H
#define HAL_AVR_H

#include <stdbool.h>
#include <stdint.h>

/* TCB0 count at the last edge of the button pin, written by the pin interrupt. */
extern volatile uint16_t hal_avr_edge_count;

/* Puts every pin in its starting state: rail off, bus driven low, button pull-up and interrupt on. */
void hal_avr_init_pins(void);

/* Sets up the ADC and the debug UART for this CPU clock. */
void hal_avr_init_peripherals(uint32_t clock_hz);

/* The generator state saved in EEPROM. */
uint32_t hal_avr_load_random(void);

bool hal_avr_button_pressed(void);

/* Waits until the debug UART has sent everything; needed before power-down, which stops it. */
void hal_avr_flush_log(void);

#endif /* HAL_AVR_H */
