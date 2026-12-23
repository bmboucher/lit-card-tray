#include "rng.h"

/* Used in place of 0, which xorshift never leaves. */
#define ZERO_REPLACEMENT 0x2545F491UL

void rng_seed(struct rng *rng, uint32_t seed)
{
    rng->state = seed != 0u ? seed : ZERO_REPLACEMENT;
}

uint32_t rng_next(struct rng *rng)
{
    uint32_t state = rng->state;

    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    rng->state = state;
    return state;
}

void rng_stir(struct rng *rng, uint32_t value)
{
    rng_seed(rng, rng->state ^ value);
    (void)rng_next(rng);
}

uint8_t rng_below(struct rng *rng, uint8_t bound)
{
    /* 2^32 mod bound values at the bottom of the range are rejected, which leaves a multiple of bound. */
    uint32_t reject_below = (0u - (uint32_t)bound) % bound;
    uint32_t value;

    do {
        value = rng_next(rng);
    } while (value < reject_below);
    return (uint8_t)(value % bound);
}
