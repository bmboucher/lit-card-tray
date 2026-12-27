/*
 * Pins, ADC, debug UART and EEPROM of the board. AVR only. Most functions of hal.h are implemented in hal_avr.c.
 */
#ifndef HAL_AVR_H
#define HAL_AVR_H

#include <avr/io.h>
#include <stdbool.h>
#include <stdint.h>

#include "board.h"

/*
 * Register access by signal name, so that the port and the bit always come from board.h. The port registers of
 * the device are evenly spaced from PORTA in the order of the port letters.
 */
_Static_assert(sizeof(PORT_t) == 0x20, "BOARD_PORT relies on the spacing of the port registers");
#define BOARD_PORT_AT(id) (*(PORT_t *)((uintptr_t)&PORTA + (id) * sizeof(PORT_t)))
#define BOARD_PORT(name) BOARD_PORT_AT(BOARD_PORT_OF_##name)
#define BOARD_PIN_CONTROL(name) ((&BOARD_PORT(name).PIN0CTRL)[BOARD_BIT_OF_##name])
#define BOARD_SET_HIGH(name) (BOARD_PORT(name).OUTSET = BOARD_MASK_##name)
#define BOARD_SET_LOW(name) (BOARD_PORT(name).OUTCLR = BOARD_MASK_##name)
#define BOARD_MAKE_OUTPUT(name) (BOARD_PORT(name).DIRSET = BOARD_MASK_##name)
#define BOARD_READ(name) (BOARD_PORT(name).IN & BOARD_MASK_##name)

/* TCB0 count at the last edge of the button pin, written by the pin interrupt. */
extern volatile uint16_t hal_avr_edge_count;

/* Puts every pin in its starting state: rail off, bus driven low, button pull-up and interrupt on. */
void hal_avr_init_pins(void);

/* Sets up the ADC and the debug UART for this CPU clock. */
void hal_avr_init_peripherals(uint32_t clock_hz);

/* The generator state saved in EEPROM. */
uint32_t hal_avr_load_random(void);

bool hal_avr_button_pressed(void);

bool hal_avr_button2_pressed(void);

/* Waits until the debug UART has sent everything; needed before power-down, which stops it. */
void hal_avr_flush_log(void);

#endif /* HAL_AVR_H */
