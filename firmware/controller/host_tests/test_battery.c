/* The battery and charger decisions and the gauge value. */
#include "battery.h"
#include "check.h"
#include "config.h"

#define UNPLUGGED 0u
#define PLUGGED 775u /* 5 V */

/* The smallest reading that means at least this many millivolts. */
static uint16_t reading(uint32_t millivolts)
{
    return (uint16_t)((millivolts * 1023u + CONFIG_BATTERY_FULL_SCALE_MV - 1u) / CONFIG_BATTERY_FULL_SCALE_MV);
}

/* Adds the same sample several times with the rail off; returns how many of them reported a change. */
static unsigned add(struct battery *battery, unsigned times, uint16_t cell, uint16_t charger)
{
    unsigned changes = 0;

    while (times-- > 0) {
        changes += battery_add_sample(battery, cell, charger, true);
    }
    return changes;
}

static void test_presence(void)
{
    struct battery battery;
    uint16_t open;

    battery_init(&battery);
    CHECK(!battery.present && !battery.low && !battery.charging);
    CHECK(!battery_blocks(&battery));
    CHECK_EQ(battery_millivolts(&battery), 0);
    CHECK_EQ(battery_percent(&battery), 0);
    CHECK_EQ(battery_gauge_slots(&battery), 0);

    /* An open input never locks. */
    for (open = 0; open <= 2; open++) {
        CHECK_EQ(add(&battery, 100, open, UNPLUGGED), 0);
    }
    CHECK(!battery.present && !battery_blocks(&battery));

    CHECK_EQ(add(&battery, 1, reading(3800), UNPLUGGED), 1);
    CHECK(battery.present);
    CHECK_EQ(add(&battery, 1, reading(3800), UNPLUGGED), 0);

    /* One sample below the limit is enough; at the limit there is a battery. */
    CHECK_EQ(add(&battery, 1, reading(CONFIG_BATTERY_ABSENT_MV), UNPLUGGED), 0);
    CHECK(battery.present);
    CHECK_EQ(add(&battery, 1, reading(CONFIG_BATTERY_ABSENT_MV) - 1, UNPLUGGED), 1);
    CHECK(!battery.present);
    CHECK_EQ(battery_gauge_slots(&battery), 0);
}

static void test_low_and_ok(void)
{
    const uint16_t low = reading(CONFIG_BATTERY_LOW_MV) - 1;
    const uint16_t between = reading(CONFIG_BATTERY_LOW_MV);
    const uint16_t ok = reading(CONFIG_BATTERY_OK_MV);
    struct battery battery;

    battery_init(&battery);
    /* Seven low samples, one that is not, seven more: not low. */
    add(&battery, 7, low, UNPLUGGED);
    add(&battery, 1, between, UNPLUGGED);
    add(&battery, 7, low, UNPLUGGED);
    CHECK(!battery.low);
    CHECK_EQ(add(&battery, 1, low, UNPLUGGED), 1);
    CHECK(battery.low && battery_blocks(&battery));

    /* Between the limits it stays low; so it does after a broken run of good samples. */
    add(&battery, 100, between, UNPLUGGED);
    add(&battery, 100, ok - 1, UNPLUGGED);
    CHECK(battery.low);
    add(&battery, 7, ok, UNPLUGGED);
    add(&battery, 1, ok - 1, UNPLUGGED);
    add(&battery, 7, ok, UNPLUGGED);
    CHECK(battery.low);
    CHECK_EQ(add(&battery, 1, ok, UNPLUGGED), 1);
    CHECK(!battery.low && !battery_blocks(&battery));

    /* A good cell that drops between the limits does not become low. */
    add(&battery, 100, between, UNPLUGGED);
    CHECK(!battery.low);

    /* Taking the battery out clears it at once, and the count starts again. */
    add(&battery, 8, low, UNPLUGGED);
    CHECK(battery.low);
    CHECK_EQ(add(&battery, 1, 0, UNPLUGGED), 1);
    CHECK(!battery.low && !battery_blocks(&battery));
    add(&battery, 7, low, UNPLUGGED);
    CHECK(!battery.low);

    /* The samples count with the rail on too. */
    battery_init(&battery);
    for (unsigned index = 0; index < 8; index++) {
        (void)battery_add_sample(&battery, low, UNPLUGGED, false);
    }
    CHECK(battery.low);
}

static void test_charger(void)
{
    const uint16_t low = reading(CONFIG_BATTERY_LOW_MV) - 1;
    struct battery battery;

    battery_init(&battery);
    add(&battery, 1, 0, CONFIG_CHARGER_ON_READING);
    CHECK(!battery.charging);
    add(&battery, 1, 0, CONFIG_CHARGER_ON_READING - 1);
    add(&battery, 1, 0, CONFIG_CHARGER_ON_READING);
    CHECK(!battery.charging);
    CHECK_EQ(add(&battery, 1, 0, CONFIG_CHARGER_ON_READING), 1);
    CHECK(battery.charging);

    add(&battery, 100, 0, CONFIG_CHARGER_OFF_READING + 1);
    add(&battery, 1, 0, CONFIG_CHARGER_OFF_READING);
    add(&battery, 1, 0, CONFIG_CHARGER_ON_READING);
    add(&battery, 1, 0, CONFIG_CHARGER_OFF_READING);
    CHECK(battery.charging);
    CHECK_EQ(add(&battery, 1, 0, CONFIG_CHARGER_OFF_READING), 1);
    CHECK(!battery.charging);

    /* Low does not block while charging, and blocks again when unplugged. */
    add(&battery, 8, low, UNPLUGGED);
    CHECK(battery_blocks(&battery));
    add(&battery, 2, low, PLUGGED);
    CHECK(battery.low && !battery_blocks(&battery));
    add(&battery, 2, low, UNPLUGGED);
    CHECK(battery_blocks(&battery));
}

/* A battery whose gauge value is this reading. */
static struct battery steady(uint16_t cell, bool charging)
{
    struct battery battery;

    battery_init(&battery);
    add(&battery, 8, cell, charging ? PLUGGED : UNPLUGGED);
    return battery;
}

static void test_millivolts(void)
{
    struct battery battery = steady(1023, false);

    CHECK_EQ(battery_millivolts(&battery), 6600);
    CHECK_EQ(battery_percent(&battery), 100);
    CHECK_EQ(battery_gauge_slots(&battery), 24);

    /* Before the average has filled, it is over the samples so far. */
    battery_init(&battery);
    add(&battery, 1, 600, UNPLUGGED);
    CHECK_EQ(battery_millivolts(&battery), 600u * 6600u / 1023u);
    add(&battery, 1, 620, UNPLUGGED);
    CHECK_EQ(battery_millivolts(&battery), 610u * 6600u / 1023u);

    /* Then over the last eight. */
    add(&battery, 8, 650, UNPLUGGED);
    CHECK_EQ(battery_millivolts(&battery), 650u * 6600u / 1023u);
    add(&battery, 4, 610, UNPLUGGED);
    CHECK_EQ(battery_millivolts(&battery), 630u * 6600u / 1023u);

    /* Readings with the rail on do not move it. */
    (void)battery_add_sample(&battery, 520, UNPLUGGED, false);
    CHECK_EQ(battery_millivolts(&battery), 630u * 6600u / 1023u);

    /* Until there is a reading with the rail off, the last one is used. */
    battery_init(&battery);
    (void)battery_add_sample(&battery, 600, UNPLUGGED, false);
    (void)battery_add_sample(&battery, 640, UNPLUGGED, false);
    CHECK_EQ(battery_millivolts(&battery), 640u * 6600u / 1023u);

    /* A new battery starts a new average. */
    battery = steady(650, false);
    add(&battery, 1, 0, UNPLUGGED);
    add(&battery, 1, 560, UNPLUGGED);
    CHECK_EQ(battery_millivolts(&battery), 560u * 6600u / 1023u);
}

/* The curve's points, and between them. */
static const struct {
    uint16_t millivolts;
    uint8_t percent;
} curve[] = {
    { 3300, 0 }, { 3450, 2 }, { 3600, 5 }, { 3700, 12 }, { 3750, 25 }, { 3775, 32 }, { 3800, 40 }, { 3850, 55 },
    { 3950, 70 }, { 4050, 85 }, { 4150, 95 }, { 4200, 100 },
};

/* Plugging in with the rail on: the gauge must not mix readings from before with the charging offset. */
static void test_charger_change_drops_old_readings(void)
{
    const uint16_t resting = reading(3800);
    const uint16_t raised = reading(3900);
    struct battery battery;
    uint8_t before;

    battery_init(&battery);
    add(&battery, 8, resting, UNPLUGGED);
    before = battery_percent(&battery);
    battery_add_sample(&battery, raised, PLUGGED, false);
    battery_add_sample(&battery, raised, PLUGGED, false);
    CHECK(battery.charging);
    CHECK(battery_millivolts(&battery) >= 3895);
    CHECK(battery_percent(&battery) + 3 >= before && battery_percent(&battery) <= before + 3);

    battery_add_sample(&battery, resting, UNPLUGGED, false);
    battery_add_sample(&battery, resting, UNPLUGGED, false);
    CHECK(!battery.charging);
    CHECK_EQ(battery_percent(&battery), before);
}

static void test_percent(void)
{
    unsigned index;

    for (index = 0; index < sizeof curve / sizeof curve[0]; index++) {
        /* One reading is about 6.5 mV, so the value is read back from the voltage that was really taken. */
        uint16_t cell = reading(curve[index].millivolts);
        struct battery battery = steady(cell, false);
        uint8_t percent = battery_percent(&battery);

        CHECK(percent >= curve[index].percent);
        CHECK(percent <= curve[index].percent + 2);
    }

    /* Clamped. */
    {
        struct battery battery = steady(reading(3000), false);
        CHECK_EQ(battery_percent(&battery), 0);
        CHECK_EQ(battery_gauge_slots(&battery), 1);
        battery = steady(reading(4300), false);
        CHECK_EQ(battery_percent(&battery), 100);
        CHECK_EQ(battery_gauge_slots(&battery), 24);
    }

    /* While charging, 100 mV less. 589 reads 3800 mV, 605 reads 3903 mV. */
    {
        struct battery resting = steady(589, false);
        struct battery charged = steady(605, false);
        struct battery charging = steady(605, true);

        CHECK_EQ(battery_millivolts(&resting), 3800);
        CHECK_EQ(battery_percent(&resting), 40);
        CHECK_EQ(battery_gauge_slots(&resting), 10); /* 9.6 */
        CHECK_EQ(battery_millivolts(&charged), 3903);
        CHECK_EQ(battery_percent(&charged), 62);
        CHECK_EQ(battery_millivolts(&charging), 3903);
        CHECK_EQ(battery_percent(&charging), 40); /* 3803 mV */
    }
}

/* Every reading: the percentage never falls as the voltage rises, and the slots stay in range. */
static void test_whole_range(void)
{
    uint16_t cell;
    uint8_t last = 0;

    for (cell = reading(CONFIG_BATTERY_ABSENT_MV); cell <= 1023; cell++) {
        struct battery battery = steady(cell, false);
        uint8_t percent = battery_percent(&battery);
        uint8_t slots = battery_gauge_slots(&battery);

        CHECK(percent >= last && percent <= 100);
        CHECK(slots >= 1 && slots <= 24);
        last = percent;
    }
}

int main(void)
{
    test_presence();
    test_low_and_ok();
    test_charger();
    test_millivolts();
    test_charger_change_drops_old_readings();
    test_percent();
    test_whole_range();
    CHECK_FINISH();
}
