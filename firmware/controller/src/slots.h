/*
 * The map from a slot to a driver board register.
 * Slot 0 is at the driver end of the tray furthest from the controller. Portable C.
 */
#ifndef SLOTS_H
#define SLOTS_H

#include <stdint.h>

#include "board.h"

static inline uint8_t slots_address(uint8_t slot)
{
    return (uint8_t)(BOARD_I2C_ADDRESS_BASE + slot / BOARD_SLOTS_PER_DRIVER);
}

static inline uint8_t slots_register(uint8_t slot)
{
    return (uint8_t)(slot % BOARD_SLOTS_PER_DRIVER);
}

#endif /* SLOTS_H */
