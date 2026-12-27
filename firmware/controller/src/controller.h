/*
 * The whole behaviour of the box: it joins the button, the light sensor, the state machine, the rail sequencer
 * and the animations. It reaches the hardware only through hal.h, so the host tests run all of it. Portable C.
 */
#ifndef CONTROLLER_H
#define CONTROLLER_H

#include <stdbool.h>
#include <stdint.h>

#include "board.h"
#include "button.h"
#include "light.h"
#include "power.h"
#include "rng.h"
#include "state.h"

/* How the processor may sleep until the next call. */
enum controller_sleep {
    CONTROLLER_RUN_AGAIN,   /* do not sleep; something just changed */
    CONTROLLER_SLEEP_IDLE,  /* keep the millisecond timer running */
    CONTROLLER_SLEEP_DOWN   /* power-down: only the 1/16 s tick and the button pin wake */
};

struct controller_inputs {
    uint32_t now_ms;
    uint8_t ticks;        /* count of the 1/16 s periodic interrupt, wrapping */
    bool button_pressed;  /* pin level: true while the button is down */
    bool button2_pressed; /* the same for button 2, which has no function and is only reported */
};

struct controller {
    struct box box;
    struct power power;
    struct button button;
    struct button button2;
    struct light light;
    struct rng rng;
    uint8_t count; /* slots in use */
    uint8_t picks[BOARD_PICK_COUNT];
    uint8_t pick_count;
    uint16_t shuffle_seed;
    bool timer_started; /* the state's LEDs could be written; timeout and animation run from state_start_ms */
    uint32_t state_start_ms;
    uint32_t last_frame_ms;
    bool sampling; /* the light sensor is powered */
    uint8_t sample_on_tick;
    uint8_t next_sample_tick;
    uint8_t frame[BOARD_SLOT_COUNT];
};

/* reset_flags is only reported in the boot line. */
void controller_init(struct controller *controller, uint32_t random_seed, uint32_t now_ms, uint8_t reset_flags);

enum controller_sleep controller_step(struct controller *controller, const struct controller_inputs *inputs);

#endif /* CONTROLLER_H */
