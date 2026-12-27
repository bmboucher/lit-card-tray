/*
 * The states of the box and the transitions between them. It only decides; controller.c carries out the
 * returned actions. Portable C.
 */
#ifndef STATE_H
#define STATE_H

#include <stdbool.h>
#include <stdint.h>

enum box_state {
    STATE_CLOSED, /* lid closed: rail off, waiting for light or a press; no selection */
    STATE_WAKE,   /* awake animation */
    STATE_IDLE,   /* rail off, waiting for a press or for the lid to close */
    STATE_DRAW,   /* selection animation */
    STATE_SHOW,   /* the picked slots are lit */
    STATE_BATTERY, /* the battery gauge */
    STATE_LOCKOUT /* the battery is low and not charging: rail off, nothing but the battery is looked at */
};

enum box_event {
    EVENT_PRESS,     /* a press has started */
    EVENT_SHORT,     /* short press, on release */
    EVENT_LONG,      /* long press, while still held */
    EVENT_LIGHT,     /* a light sample that says light */
    EVENT_DARK_HELD, /* dark for the hold time */
    EVENT_TIMEOUT,   /* the time limit of the state has passed */
    EVENT_DOUBLE,    /* a second tap followed a short press, which has had its EVENT_SHORT */
    EVENT_BATTERY_LOW, /* the battery is low and not charging */
    EVENT_BATTERY_OK   /* it is not (any more) */
};

/* Work for the caller, as a bit mask. */
enum box_action {
    ACTION_NONE = 0,
    ACTION_READ_COUNT = 1,        /* read the count jumpers */
    ACTION_DRAW = 2,              /* read the count jumpers and pick new slots */
    ACTION_CLEAR_SELECTION = 4,
    ACTION_RESTART_DARK_HOLD = 8
};

struct box {
    enum box_state state;
    bool has_selection;
    enum box_state press_state; /* the state in which the current press began */
    bool tap_drew;              /* that press, released short, started a first selection */
    enum box_state gauge_return; /* where STATE_BATTERY goes when its time is over: SHOW or IDLE */
};

/* Starts in WAKE with no selection; the caller reads the count jumpers itself. */
void box_init(struct box *box);

/* Applies one event and returns the actions (enum box_action bits). */
uint8_t box_handle(struct box *box, enum box_event event);

/* True in the states that need the driver rail. */
bool box_needs_power(enum box_state state);

/* Time limit of a state, counted from when its LEDs can be written; 0 = none. */
uint32_t box_timeout_ms(enum box_state state);

#endif /* STATE_H */
