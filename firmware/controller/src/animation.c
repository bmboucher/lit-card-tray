#include "animation.h"

#include <string.h>

#include "config.h"

static const uint8_t comet_brightness[] = { 220u, 130u, 75u, 42u, 22u, 10u };

#define COMET_LENGTH (sizeof comet_brightness)

static void clear(uint8_t frame[BOARD_SLOT_COUNT])
{
    memset(frame, 0, BOARD_SLOT_COUNT);
}

static void light(uint8_t frame[BOARD_SLOT_COUNT], uint8_t count, uint8_t slot, uint8_t brightness)
{
    if (slot < count) {
        frame[slot] = brightness;
    }
}

void animation_wake(uint8_t frame[BOARD_SLOT_COUNT], uint32_t elapsed_ms, uint8_t count)
{
    uint8_t head = (uint8_t)((elapsed_ms / CONFIG_WAKE_STEP_MS) % count);
    uint8_t length = count < COMET_LENGTH ? count : (uint8_t)COMET_LENGTH;
    uint8_t index;

    clear(frame);
    for (index = 0u; index < length; index++) {
        light(frame, count, (uint8_t)(((uint16_t)head + count - index) % count), comet_brightness[index]);
    }
}

/* A cheap scramble of the step number, so that the flicker does not use up the draw's generator. */
static uint16_t scramble(uint16_t value)
{
    value = (uint16_t)((value ^ (value >> 7)) * 0x2993u);
    value = (uint16_t)((value ^ (value >> 5)) * 0xE877u);
    return (uint16_t)(value ^ (value >> 9));
}

void animation_draw(uint8_t frame[BOARD_SLOT_COUNT], uint32_t elapsed_ms, uint8_t count,
                    const uint8_t *picks, uint8_t pick_count, uint16_t shuffle_seed)
{
    uint8_t index;

    clear(frame);
    if (elapsed_ms < CONFIG_DRAW_SHUFFLE_MS) {
        uint16_t step = (uint16_t)(elapsed_ms / CONFIG_DRAW_SHUFFLE_STEP_MS);
        for (index = 0u; index < pick_count; index++) {
            uint16_t value = scramble((uint16_t)(shuffle_seed + step * BOARD_PICK_COUNT + index));
            light(frame, count, (uint8_t)(value % count), CONFIG_DRAW_SHUFFLE_BRIGHTNESS);
        }
        return;
    }
    for (index = 0u; index < pick_count; index++) {
        if (elapsed_ms >= CONFIG_DRAW_SHUFFLE_MS + (uint32_t)index * CONFIG_DRAW_REVEAL_STEP_MS) {
            light(frame, count, picks[index], CONFIG_SHOW_BRIGHTNESS);
        }
    }
}

void animation_show(uint8_t frame[BOARD_SLOT_COUNT], uint8_t count, const uint8_t *picks, uint8_t pick_count)
{
    uint8_t index;

    clear(frame);
    for (index = 0u; index < pick_count; index++) {
        light(frame, count, picks[index], CONFIG_SHOW_BRIGHTNESS);
    }
}

void animation_battery(uint8_t frame[BOARD_SLOT_COUNT], uint32_t elapsed_ms, uint8_t lit_slots, bool charging)
{
    bool top_off = charging && (elapsed_ms / CONFIG_BATTERY_BLINK_MS) % 2u != 0u;
    uint8_t held = (uint8_t)(top_off && lit_slots > 0u ? lit_slots - 1u : lit_slots);
    uint8_t board;

    clear(frame);
    for (board = 0u; board < BOARD_DRIVER_COUNT; board++) {
        memset(frame + (uint16_t)board * BOARD_SLOTS_PER_DRIVER, CONFIG_BATTERY_BRIGHTNESS, held);
    }
}
