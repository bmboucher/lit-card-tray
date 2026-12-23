/*
 * Random number generator: 32-bit xorshift (Marsaglia, shifts 13, 17, 5) with outside values mixed in. Portable C.
 */
#ifndef RNG_H
#define RNG_H

#include <stdint.h>

struct rng {
    uint32_t state; /* never 0 */
};

/* Starts from a saved state; any value is accepted. */
void rng_seed(struct rng *rng, uint32_t seed);

/* Mixes a value with some unpredictability (a time, an ADC reading) into the state. */
void rng_stir(struct rng *rng, uint32_t value);

uint32_t rng_next(struct rng *rng);

/* Uniform value in 0 .. bound - 1 (bound >= 1), by rejection, so without modulo bias. */
uint8_t rng_below(struct rng *rng, uint8_t bound);

#endif /* RNG_H */
