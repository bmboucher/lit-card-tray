#include "draw.h"

uint8_t draw_slots(struct rng *rng, uint8_t count, uint8_t picks[BOARD_PICK_COUNT])
{
    uint8_t deck[BOARD_SLOT_COUNT];
    uint8_t wanted = count < BOARD_PICK_COUNT ? count : BOARD_PICK_COUNT;
    uint8_t index;

    for (index = 0u; index < count; index++) {
        deck[index] = index;
    }
    for (index = 0u; index < wanted; index++) {
        uint8_t other = (uint8_t)(index + rng_below(rng, (uint8_t)(count - index)));
        uint8_t taken = deck[other];
        deck[other] = deck[index];
        picks[index] = taken;
    }
    return wanted;
}
