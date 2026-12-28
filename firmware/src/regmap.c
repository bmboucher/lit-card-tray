#include "regmap.h"

/* No command pointer byte is waiting for data. */
#define NO_COMMAND 0x00u

_Static_assert(REGMAP_MASK_BYTE_COUNT * REGMAP_SLOTS_PER_MASK_BYTE == REGMAP_SIZE,
               "the mask command has one bit for every register");

volatile uint8_t regmap_brightness[REGMAP_SIZE];

/* Index of the next register to access; REGMAP_SIZE means "past the end". It never wraps. */
static uint8_t pointer;
static bool expecting_pointer;
/* The command whose data bytes come next, or NO_COMMAND. */
static uint8_t command;
/* Data bytes of the mask command received so far. */
static uint8_t mask_bytes[REGMAP_MASK_BYTE_COUNT];
static uint8_t mask_count;

static bool write_pointer_byte(uint8_t value);
static void write_command_data(uint8_t value);
static void apply_mask(void);
static void fill_all(uint8_t value);

void regmap_init(void)
{
    fill_all(0u);
    pointer = 0u;
    expecting_pointer = false;
    command = NO_COMMAND;
}

void regmap_begin_write(void)
{
    expecting_pointer = true;
}

bool regmap_write_byte(uint8_t value)
{
    if (expecting_pointer) {
        return write_pointer_byte(value);
    }
    if (command != NO_COMMAND) {
        write_command_data(value);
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

/* A command leaves the pointer past the end, and drops the data of an unfinished one. */
static bool write_pointer_byte(uint8_t value)
{
    expecting_pointer = false;
    command = NO_COMMAND;
    if (value < REGMAP_SIZE) {
        pointer = value;
        return true;
    }
    pointer = REGMAP_SIZE;
    if (value != REGMAP_COMMAND_MASK && value != REGMAP_COMMAND_FILL) {
        return false;
    }
    command = value;
    mask_count = 0u;
    return true;
}

/* Ends the command with its last data byte, so that a further byte is NACKed as past the end. */
static void write_command_data(uint8_t value)
{
    if (command == REGMAP_COMMAND_FILL) {
        fill_all(value);
    } else {
        mask_bytes[mask_count] = value;
        mask_count++;
        if (mask_count < REGMAP_MASK_BYTE_COUNT) {
            return;
        }
        apply_mask();
    }
    command = NO_COMMAND;
}

/* Runs in the I2C interrupt: the byte is shifted by one per slot because AVR has no variable shift. */
static void apply_mask(void)
{
    uint8_t slot = 0u;
    uint8_t index;
    uint8_t bit;

    for (index = 0u; index < REGMAP_MASK_BYTE_COUNT; index++) {
        uint8_t bits = mask_bytes[index];
        for (bit = 0u; bit < REGMAP_SLOTS_PER_MASK_BYTE; bit++) {
            regmap_brightness[slot] = (bits & 1u) ? REGMAP_MASK_ON_VALUE : REGMAP_MASK_OFF_VALUE;
            bits >>= 1;
            slot++;
        }
    }
}

static void fill_all(uint8_t value)
{
    uint8_t index;

    for (index = 0u; index < REGMAP_SIZE; index++) {
        regmap_brightness[index] = value;
    }
}
