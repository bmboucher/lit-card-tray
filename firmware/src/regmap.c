#include "regmap.h"

volatile uint8_t regmap_brightness[REGMAP_SIZE];

/* Index of the next register to access; REGMAP_SIZE means "past the end". It never wraps. */
static uint8_t pointer;
static bool expecting_pointer;

void regmap_init(void)
{
    uint8_t index;

    for (index = 0u; index < REGMAP_SIZE; index++) {
        regmap_brightness[index] = 0u;
    }
    pointer = 0u;
    expecting_pointer = false;
}

void regmap_begin_write(void)
{
    expecting_pointer = true;
}

bool regmap_write_byte(uint8_t value)
{
    if (expecting_pointer) {
        expecting_pointer = false;
        if (value >= REGMAP_SIZE) {
            pointer = REGMAP_SIZE;
            return false;
        }
        pointer = value;
        return true;
    }
    if (pointer >= REGMAP_SIZE) {
        return false;
    }
    regmap_brightness[pointer] = value;
    pointer++;
    return true;
}

uint8_t regmap_read_byte(void)
{
    uint8_t value = REGMAP_PAST_END_VALUE;

    if (pointer < REGMAP_SIZE) {
        value = regmap_brightness[pointer];
        pointer++;
    }
    return value;
}
