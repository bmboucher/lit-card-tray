/*
 * Register map seen over I2C: 24 brightness bytes (register n = slot n) and
 * one address pointer, plus two command pointer values that set all registers
 * at once. Portable C (no AVR headers).
 */
#ifndef REGMAP_H
#define REGMAP_H

#include <stdbool.h>
#include <stdint.h>

#include "board.h"

#define REGMAP_SIZE BOARD_SLOT_COUNT
/* Value returned by a read past the last register. */
#define REGMAP_PAST_END_VALUE 0xFFu

/*
 * Command pointer values. REGMAP_COMMAND_MASK takes REGMAP_MASK_BYTE_COUNT data
 * bytes: bit n (LSB first) of byte b is slot 8 * b + n, 1 for full brightness
 * and 0 for off. REGMAP_COMMAND_FILL takes one brightness for every slot.
 */
#define REGMAP_COMMAND_MASK 0x80u
#define REGMAP_COMMAND_FILL 0x81u
#define REGMAP_SLOTS_PER_MASK_BYTE 8u
#define REGMAP_MASK_BYTE_COUNT (REGMAP_SIZE / REGMAP_SLOTS_PER_MASK_BYTE)
#define REGMAP_MASK_ON_VALUE 0xFFu
#define REGMAP_MASK_OFF_VALUE 0x00u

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
