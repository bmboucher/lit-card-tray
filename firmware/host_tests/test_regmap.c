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
    CHECK_FINISH();
}
