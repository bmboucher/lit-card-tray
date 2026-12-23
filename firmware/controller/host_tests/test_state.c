/* The state machine, by table. */
#include "check.h"
#include "state.h"

struct row {
    enum box_state from;
    bool had_selection;
    enum box_event event;
    enum box_state to;
    bool has_selection;
    uint8_t actions;
};

#define HOLD ACTION_RESTART_DARK_HOLD

static const struct row table[] = {
    { STATE_CLOSED, false, EVENT_PRESS, STATE_WAKE, false, ACTION_READ_COUNT | HOLD },
    { STATE_CLOSED, false, EVENT_LIGHT, STATE_WAKE, false, ACTION_READ_COUNT },
    { STATE_CLOSED, false, EVENT_SHORT, STATE_CLOSED, false, 0 },
    { STATE_CLOSED, false, EVENT_LONG, STATE_CLOSED, false, 0 },
    { STATE_CLOSED, false, EVENT_DARK_HELD, STATE_CLOSED, false, 0 },
    { STATE_CLOSED, false, EVENT_TIMEOUT, STATE_CLOSED, false, 0 },

    { STATE_WAKE, false, EVENT_PRESS, STATE_WAKE, false, HOLD },
    { STATE_WAKE, false, EVENT_SHORT, STATE_IDLE, false, HOLD },
    { STATE_WAKE, false, EVENT_TIMEOUT, STATE_IDLE, false, HOLD },
    { STATE_WAKE, false, EVENT_LONG, STATE_DRAW, true, ACTION_DRAW },
    { STATE_WAKE, false, EVENT_LIGHT, STATE_WAKE, false, 0 },
    { STATE_WAKE, false, EVENT_DARK_HELD, STATE_WAKE, false, 0 },

    { STATE_IDLE, false, EVENT_SHORT, STATE_DRAW, true, ACTION_DRAW },
    { STATE_IDLE, true, EVENT_SHORT, STATE_SHOW, true, 0 },
    { STATE_IDLE, false, EVENT_LONG, STATE_DRAW, true, ACTION_DRAW },
    { STATE_IDLE, true, EVENT_LONG, STATE_DRAW, true, ACTION_DRAW },
    { STATE_IDLE, true, EVENT_PRESS, STATE_IDLE, true, HOLD },
    { STATE_IDLE, true, EVENT_DARK_HELD, STATE_CLOSED, false, ACTION_CLEAR_SELECTION },
    { STATE_IDLE, true, EVENT_LIGHT, STATE_IDLE, true, 0 },
    { STATE_IDLE, true, EVENT_TIMEOUT, STATE_IDLE, true, 0 },

    { STATE_DRAW, true, EVENT_SHORT, STATE_DRAW, true, 0 },
    { STATE_DRAW, true, EVENT_LONG, STATE_DRAW, true, 0 },
    { STATE_DRAW, true, EVENT_TIMEOUT, STATE_SHOW, true, 0 },
    { STATE_DRAW, true, EVENT_DARK_HELD, STATE_DRAW, true, 0 },

    { STATE_SHOW, true, EVENT_SHORT, STATE_IDLE, true, HOLD },
    { STATE_SHOW, true, EVENT_TIMEOUT, STATE_IDLE, true, HOLD },
    { STATE_SHOW, true, EVENT_LONG, STATE_DRAW, true, ACTION_DRAW },
    { STATE_SHOW, true, EVENT_DARK_HELD, STATE_SHOW, true, 0 },
    { STATE_SHOW, true, EVENT_LIGHT, STATE_SHOW, true, 0 },
};

/* A press that starts in `began`, then sees `change` (a time limit), then ends as `release`. */
static struct box spanning(enum box_state began, bool has_selection, enum box_event release, uint8_t *actions)
{
    struct box box;

    box_init(&box);
    box.state = began;
    box.has_selection = has_selection;
    box_handle(&box, EVENT_PRESS);
    box_handle(&box, EVENT_TIMEOUT);
    *actions = box_handle(&box, release);
    return box;
}

static void test_presses_across_state_changes(void)
{
    static const enum box_state draws_when_long[] = { STATE_WAKE, STATE_IDLE, STATE_SHOW };
    struct box box;
    uint8_t actions;
    unsigned index;

    /* Begun in DRAW, released in SHOW: neither length does anything. */
    box = spanning(STATE_DRAW, true, EVENT_SHORT, &actions);
    CHECK_EQ(box.state, STATE_SHOW);
    CHECK_EQ(actions, 0);
    box = spanning(STATE_DRAW, true, EVENT_LONG, &actions);
    CHECK_EQ(box.state, STATE_SHOW);
    CHECK_EQ(actions, 0);

    /* Begun in CLOSED: nothing, also after the awake animation has ended. */
    box = spanning(STATE_CLOSED, false, EVENT_SHORT, &actions);
    CHECK_EQ(box.state, STATE_IDLE);
    CHECK_EQ(actions, 0);
    box = spanning(STATE_CLOSED, false, EVENT_LONG, &actions);
    CHECK_EQ(box.state, STATE_IDLE);
    CHECK_EQ(actions, 0);

    /* Begun in WAKE or SHOW just before the time limit, released short in IDLE: ignored. */
    box = spanning(STATE_WAKE, false, EVENT_SHORT, &actions);
    CHECK_EQ(box.state, STATE_IDLE);
    CHECK_EQ(actions, 0);
    box = spanning(STATE_SHOW, true, EVENT_SHORT, &actions);
    CHECK_EQ(box.state, STATE_IDLE);
    CHECK_EQ(actions, 0);

    /* A long press begun in WAKE, IDLE or SHOW draws, whatever the time limit did meanwhile. */
    for (index = 0; index < sizeof draws_when_long / sizeof draws_when_long[0]; index++) {
        box = spanning(draws_when_long[index], true, EVENT_LONG, &actions);
        CHECK_EQ(box.state, STATE_DRAW);
        CHECK_EQ(actions, ACTION_DRAW);
    }
}

int main(void)
{
    unsigned index;
    struct box box;

    for (index = 0; index < sizeof table / sizeof table[0]; index++) {
        const struct row *row = &table[index];
        uint8_t actions;

        box.state = row->from;
        box.has_selection = row->had_selection;
        box.press_state = row->from;
        actions = box_handle(&box, row->event);
        if (box.state != row->to || actions != row->actions || box.has_selection != row->has_selection) {
            printf("row %u\n", index);
        }
        CHECK_EQ(box.state, row->to);
        CHECK_EQ(actions, row->actions);
        CHECK_EQ(box.has_selection, row->has_selection);
    }

    test_presses_across_state_changes();

    /* The press that leaves CLOSED does nothing more; the next one works. */
    box_init(&box);
    box.state = STATE_CLOSED;
    box_handle(&box, EVENT_PRESS);
    box_handle(&box, EVENT_LONG);
    CHECK_EQ(box.state, STATE_WAKE);
    box_handle(&box, EVENT_SHORT);
    CHECK_EQ(box.state, STATE_WAKE);
    box_handle(&box, EVENT_PRESS);
    box_handle(&box, EVENT_SHORT);
    CHECK_EQ(box.state, STATE_IDLE);

    CHECK(box_needs_power(STATE_WAKE) && box_needs_power(STATE_DRAW) && box_needs_power(STATE_SHOW));
    CHECK(!box_needs_power(STATE_IDLE) && !box_needs_power(STATE_CLOSED));
    CHECK_EQ(box_timeout_ms(STATE_WAKE), 8000);
    CHECK_EQ(box_timeout_ms(STATE_SHOW), 600000);
    CHECK_EQ(box_timeout_ms(STATE_IDLE), 0);
    CHECK_FINISH();
}
