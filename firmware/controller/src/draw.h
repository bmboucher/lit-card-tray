/*
 * The random selection of slots. Portable C.
 */
#ifndef DRAW_H
#define DRAW_H

#include <stdint.h>

#include "board.h"
#include "rng.h"

/*
 * Picks min(10, count) different slots out of 0 .. count - 1 (count 1 .. 144) by a partial Fisher-Yates shuffle
 * and returns how many were picked. With ten or fewer slots in use, all of them are picked.
 */
uint8_t draw_slots(struct rng *rng, uint8_t count, uint8_t picks[BOARD_PICK_COUNT]);

#endif /* DRAW_H */
