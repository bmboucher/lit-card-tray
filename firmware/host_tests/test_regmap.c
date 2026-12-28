#include "check.h"
#include "regmap.h"

static void write_transaction(const uint8_t *bytes, int count, int expected_acks)
{
    int acks = 0;
    int index;
    regmap_begin_write();
    for (index = 0; index < count; index++) {
        if (regmap_write_byte(bytes[index])) {
            acks++;
        }
    }
    CHECK_EQ(acks, expected_acks);
}

static void test_power_on_values(void)
{
    uint8_t index;
    regmap_init();
    for (index = 0; index < REGMAP_SIZE; index++) {
        CHECK_EQ(regmap_brightness[index], 0);
    }
}

static void test_pointer_then_single_byte(void)
{
    const uint8_t bytes[] = { 5, 0xAB };
    regmap_init();
    write_transaction(bytes, 2, 2);
    CHECK_EQ(regmap_brightness[5], 0xAB);
    CHECK_EQ(regmap_brightness[4], 0);
    CHECK_EQ(regmap_brightness[6], 0);
}

static void test_burst_write_all(void)
{
    uint8_t bytes[1 + REGMAP_SIZE];
    uint8_t index;
    bytes[0] = 0;
    for (index = 0; index < REGMAP_SIZE; index++) {
        bytes[1 + index] = (uint8_t)(index * 10 + 1);
    }
    regmap_init();
    write_transaction(bytes, 1 + REGMAP_SIZE, 1 + REGMAP_SIZE);
    for (index = 0; index < REGMAP_SIZE; index++) {
        CHECK_EQ(regmap_brightness[index], index * 10 + 1);
    }
}

static void test_burst_overrun(void)
{
    uint8_t bytes[2 + REGMAP_SIZE];
    uint8_t index;
    bytes[0] = 0;
    for (index = 0; index <= REGMAP_SIZE; index++) {
        bytes[1 + index] = (uint8_t)(100 + index);
    }
    regmap_init();
    write_transaction(bytes, 2 + REGMAP_SIZE, 1 + REGMAP_SIZE);
    for (index = 0; index < REGMAP_SIZE; index++) {
        CHECK_EQ(regmap_brightness[index], 100 + index);
    }
    /* The pointer does not wrap around. */
    CHECK_EQ(regmap_read_byte(), REGMAP_PAST_END_VALUE);
}

static void test_bad_pointer_is_nacked(void)
{
    const uint8_t pointer_24[] = { REGMAP_SIZE, 0x11 };
    const uint8_t pointer_255[] = { 255, 0x22 };
    uint8_t index;
    regmap_init();
    write_transaction(pointer_24, 2, 0);
    write_transaction(pointer_255, 2, 0);
    for (index = 0; index < REGMAP_SIZE; index++) {
        CHECK_EQ(regmap_brightness[index], 0);
    }
    CHECK_EQ(regmap_read_byte(), REGMAP_PAST_END_VALUE);
}

static void test_pointer_only_then_read(void)
{
    const uint8_t pointer_only[] = { 3 };
    regmap_init();
    regmap_brightness[3] = 33;
    regmap_brightness[4] = 44;
    write_transaction(pointer_only, 1, 1);
    CHECK_EQ(regmap_read_byte(), 33);
    CHECK_EQ(regmap_read_byte(), 44);
}

static void test_burst_read_to_end_and_beyond(void)
{
    const uint8_t pointer_only[] = { 20 };
    uint8_t index;
    regmap_init();
    for (index = 0; index < REGMAP_SIZE; index++) {
        regmap_brightness[index] = (uint8_t)(index + 1);
    }
    write_transaction(pointer_only, 1, 1);
    for (index = 20; index < REGMAP_SIZE; index++) {
        CHECK_EQ(regmap_read_byte(), index + 1);
    }
    CHECK_EQ(regmap_read_byte(), REGMAP_PAST_END_VALUE);
    CHECK_EQ(regmap_read_byte(), REGMAP_PAST_END_VALUE);
}

static void test_read_continues_across_transactions(void)
{
    const uint8_t pointer_only[] = { 0 };
    regmap_init();
    regmap_brightness[0] = 10;
    regmap_brightness[1] = 11;
    regmap_brightness[2] = 12;
    write_transaction(pointer_only, 1, 1);
    CHECK_EQ(regmap_read_byte(), 10);
    CHECK_EQ(regmap_read_byte(), 11);
    /* A new read transaction starts at the current pointer. */
    CHECK_EQ(regmap_read_byte(), 12);
}

static void test_write_after_early_end_expects_pointer(void)
{
    const uint8_t interrupted[] = { 2 };
    const uint8_t next[] = { 7, 0x77 };
    regmap_init();
    /* The first write ends right after the pointer; the next write must start with a pointer again. */
    write_transaction(interrupted, 1, 1);
    write_transaction(next, 2, 2);
    CHECK_EQ(regmap_brightness[7], 0x77);
    CHECK_EQ(regmap_brightness[2], 0);
    CHECK_EQ(regmap_brightness[3], 0);
}

static void test_write_after_nacked_pointer_expects_pointer(void)
{
    const uint8_t bad[] = { 200 };
    const uint8_t good[] = { 1, 0x55 };
    regmap_init();
    write_transaction(bad, 1, 0);
    write_transaction(good, 2, 2);
    CHECK_EQ(regmap_brightness[1], 0x55);
}

#define MASK_TRANSACTION_LENGTH (1 + (int)REGMAP_MASK_BYTE_COUNT)
/* A value that neither the mask nor a fill in these tests writes. */
#define OLD_VALUE 0x33

static void set_all(uint8_t value)
{
    uint8_t index;
    for (index = 0; index < REGMAP_SIZE; index++) {
        regmap_brightness[index] = value;
    }
}

static void check_all(uint8_t value)
{
    uint8_t index;
    for (index = 0; index < REGMAP_SIZE; index++) {
        CHECK_EQ(regmap_brightness[index], value);
    }
}

static void check_mask(uint32_t mask)
{
    uint8_t slot;
    for (slot = 0; slot < REGMAP_SIZE; slot++) {
        CHECK_EQ(regmap_brightness[slot], ((mask >> slot) & 1u) ? 255 : 0);
    }
}

static void test_mask_bit_of_each_slot(void)
{
    uint8_t slot;
    for (slot = 0; slot < REGMAP_SIZE; slot++) {
        uint32_t mask = (uint32_t)1 << slot;
        const uint8_t bytes[] = { REGMAP_COMMAND_MASK, (uint8_t)mask, (uint8_t)(mask >> 8), (uint8_t)(mask >> 16) };
        regmap_init();
        write_transaction(bytes, MASK_TRANSACTION_LENGTH, MASK_TRANSACTION_LENGTH);
        check_mask(mask);
    }
}

static void test_mixed_mask_overwrites_old_values(void)
{
    const uint8_t bytes[] = { REGMAP_COMMAND_MASK, 0xA5, 0x00, 0x3C };
    regmap_init();
    set_all(OLD_VALUE);
    write_transaction(bytes, MASK_TRANSACTION_LENGTH, MASK_TRANSACTION_LENGTH);
    check_mask(0x3C00A5u);
}

static void test_short_mask_changes_nothing(void)
{
    const uint8_t bytes[] = { REGMAP_COMMAND_MASK, 0xFF, 0xFF };
    int length;
    for (length = 1; length < MASK_TRANSACTION_LENGTH; length++) {
        regmap_init();
        set_all(OLD_VALUE);
        write_transaction(bytes, length, length);
        check_all(OLD_VALUE);
    }
}

static void test_mask_after_interrupted_mask(void)
{
    const uint8_t interrupted[] = { REGMAP_COMMAND_MASK, 0xFF, 0xFF };
    const uint8_t complete[] = { REGMAP_COMMAND_MASK, 0x01, 0x02, 0x04 };
    regmap_init();
    write_transaction(interrupted, 3, 3);
    write_transaction(complete, MASK_TRANSACTION_LENGTH, MASK_TRANSACTION_LENGTH);
    check_mask(0x040201u);
}

static void test_extra_mask_byte_is_nacked(void)
{
    const uint8_t bytes[] = { REGMAP_COMMAND_MASK, 0x0F, 0xF0, 0x55, 0xAA };
    regmap_init();
    write_transaction(bytes, 5, MASK_TRANSACTION_LENGTH);
    check_mask(0x55F00Fu);
}

static void test_fill(void)
{
    const uint8_t values[] = { 0, 0x5A, 255 };
    int index;
    for (index = 0; index < 3; index++) {
        const uint8_t bytes[] = { REGMAP_COMMAND_FILL, values[index] };
        regmap_init();
        set_all(OLD_VALUE);
        write_transaction(bytes, 2, 2);
        check_all(values[index]);
    }
}

static void test_extra_fill_byte_is_nacked(void)
{
    const uint8_t bytes[] = { REGMAP_COMMAND_FILL, 0x12, 0x34 };
    regmap_init();
    write_transaction(bytes, 3, 2);
    check_all(0x12);
}

static void test_command_alone_changes_nothing(void)
{
    const uint8_t commands[] = { REGMAP_COMMAND_MASK, REGMAP_COMMAND_FILL };
    int index;
    for (index = 0; index < 2; index++) {
        regmap_init();
        set_all(OLD_VALUE);
        write_transaction(&commands[index], 1, 1);
        CHECK_EQ(regmap_read_byte(), REGMAP_PAST_END_VALUE);
        check_all(OLD_VALUE);
    }
}

static void test_neighbours_of_the_commands_are_nacked(void)
{
    const uint8_t pointers[] = { REGMAP_SIZE, 0x7F, 0x82, 0xFF };
    int index;
    for (index = 0; index < 4; index++) {
        const uint8_t bytes[] = { pointers[index], 0x11 };
        regmap_init();
        set_all(OLD_VALUE);
        write_transaction(bytes, 2, 0);
        CHECK_EQ(regmap_read_byte(), REGMAP_PAST_END_VALUE);
        check_all(OLD_VALUE);
    }
}

static void test_burst_write_after_commands(void)
{
    const uint8_t mask[] = { REGMAP_COMMAND_MASK, 0xFF, 0xFF, 0xFF };
    const uint8_t short_mask[] = { REGMAP_COMMAND_MASK, 0xFF };
    const uint8_t fill[] = { REGMAP_COMMAND_FILL, 0x80 };
    const uint8_t bare_fill[] = { REGMAP_COMMAND_FILL };
    const uint8_t burst[] = { 2, 0x21, 0x22, 0x23, 0x24 };
    const struct {
        const uint8_t *bytes;
        int length;
    } commands[] = { { mask, 4 }, { short_mask, 2 }, { fill, 2 }, { bare_fill, 1 } };
    int index;
    for (index = 0; index < 4; index++) {
        regmap_init();
        write_transaction(commands[index].bytes, commands[index].length, commands[index].length);
        write_transaction(burst, 5, 5);
        CHECK_EQ(regmap_brightness[2], 0x21);
        CHECK_EQ(regmap_brightness[3], 0x22);
        CHECK_EQ(regmap_brightness[4], 0x23);
        CHECK_EQ(regmap_brightness[5], 0x24);
    }
}

int main(void)
{
    test_power_on_values();
    test_pointer_then_single_byte();
    test_burst_write_all();
    test_burst_overrun();
    test_bad_pointer_is_nacked();
    test_pointer_only_then_read();
    test_burst_read_to_end_and_beyond();
    test_read_continues_across_transactions();
    test_write_after_early_end_expects_pointer();
    test_write_after_nacked_pointer_expects_pointer();
    test_mask_bit_of_each_slot();
    test_mixed_mask_overwrites_old_values();
    test_short_mask_changes_nothing();
    test_mask_after_interrupted_mask();
    test_extra_mask_byte_is_nacked();
    test_fill();
    test_extra_fill_byte_is_nacked();
    test_command_alone_changes_nothing();
    test_neighbours_of_the_commands_are_nacked();
    test_burst_write_after_commands();
    CHECK_FINISH();
}
