/*
 * Register map seen over I2C: 24 brightness bytes (register n = slot n) and
 * one address pointer. Portable C (no AVR headers).
 */
#ifndef REGMAP_H
#define REGMAP_H

#include <stdbool.h>
#include <stdint.h>

#include "board.h"

#define REGMAP_SIZE BOARD_SLOT_COUNT
/* Value returned by a read past the last register. */
#define REGMAP_PAST_END_VALUE 0xFFu

/* Written by I2C writes, read by the scan; each byte is accessed on its own. */
extern volatile uint8_t regmap_brightness[REGMAP_SIZE];

/* Sets every brightness to 0 and the pointer to 0. */
void regmap_init(void);

/* Call at each address match with the write direction: the next byte is the pointer. */
void regmap_begin_write(void);

/* Handles one byte written by the master. Returns true to acknowledge it, false to NACK it. */
bool regmap_write_byte(uint8_t value);

/* Returns the register at the pointer (or REGMAP_PAST_END_VALUE past the end) and increments the pointer. */
uint8_t regmap_read_byte(void);

#endif /* REGMAP_H */
