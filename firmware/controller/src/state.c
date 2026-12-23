#include "state.h"

#include "config.h"

void box_init(struct box *box)
{
    box->state = STATE_WAKE;
    box->has_selection = false;
    box->press_state = STATE_CLOSED;
}

static uint8_t start_draw(struct box *box)
{
    box->state = STATE_DRAW;
    box->has_selection = true;
    return ACTION_DRAW;
}

static uint8_t enter_idle(struct box *box)
{
    box->state = STATE_IDLE;
    return ACTION_RESTART_DARK_HOLD;
}

static uint8_t handle_press(struct box *box)
{
    box->press_state = box->state;
    if (box->state == STATE_CLOSED) {
        box->state = STATE_WAKE;
        return ACTION_READ_COUNT | ACTION_RESTART_DARK_HOLD;
    }
    return ACTION_RESTART_DARK_HOLD;
}

/*
 * A press that began in CLOSED (it only wakes the box) or in DRAW does nothing on release. A short press counts
 * only if the state is still the one in which it began. A long press draws even if a time limit has changed
 * the state meanwhile.
 */
static uint8_t handle_release(struct box *box, enum box_event event)
{
    if (box->press_state == STATE_CLOSED || box->press_state == STATE_DRAW) {
        return ACTION_NONE;
    }
    if (event == EVENT_LONG) {
        return start_draw(box);
    }
    if (box->state != box->press_state) {
        return ACTION_NONE;
    }
    switch (box->state) {
    case STATE_WAKE:
    case STATE_SHOW:
        return enter_idle(box);
    case STATE_IDLE:
        if (!box->has_selection) {
            return start_draw(box);
        }
        box->state = STATE_SHOW;
        return ACTION_NONE;
    default:
        return ACTION_NONE;
    }
}

static uint8_t handle_timeout(struct box *box)
{
    if (box->state == STATE_DRAW) {
        box->state = STATE_SHOW;
        return ACTION_NONE;
    }
    if (box->state == STATE_WAKE || box->state == STATE_SHOW) {
        return enter_idle(box);
    }
    return ACTION_NONE;
}

uint8_t box_handle(struct box *box, enum box_event event)
{
    switch (event) {
    case EVENT_PRESS:
        return handle_press(box);
    case EVENT_SHORT:
    case EVENT_LONG:
        return handle_release(box, event);
    case EVENT_LIGHT:
        if (box->state == STATE_CLOSED) {
            box->state = STATE_WAKE;
            return ACTION_READ_COUNT;
        }
        return ACTION_NONE;
    case EVENT_DARK_HELD:
        if (box->state == STATE_IDLE) {
            box->state = STATE_CLOSED;
            box->has_selection = false;
            return ACTION_CLEAR_SELECTION;
        }
        return ACTION_NONE;
    case EVENT_TIMEOUT:
        return handle_timeout(box);
    }
    return ACTION_NONE;
}

bool box_needs_power(enum box_state state)
{
    return state == STATE_WAKE || state == STATE_DRAW || state == STATE_SHOW;
}

uint32_t box_timeout_ms(enum box_state state)
{
    switch (state) {
    case STATE_WAKE:
        return CONFIG_WAKE_TIMEOUT_MS;
    case STATE_DRAW:
        return CONFIG_DRAW_MS;
    case STATE_SHOW:
        return CONFIG_SHOW_TIMEOUT_MS;
    default:
        return 0u;
    }
}
