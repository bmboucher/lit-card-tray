#include "button.h"

#include "config.h"

void button_init(struct button *button)
{
    button->raw = false;
    button->raw_since_ms = 0u;
    button->pressed = false;
    button->pressed_since_ms = 0u;
    button->long_reported = false;
    button->double_tap = false;
    button->tap_pending = false;
    button->released_ms = 0u;
}

void button_set_double_tap(struct button *button, bool enabled)
{
    button->double_tap = enabled;
    if (!enabled) {
        button->tap_pending = false;
    }
}

bool button_tap_pending(const struct button *button)
{
    return button->tap_pending;
}

/* The window closes when no press has started in time; one that is still being debounced keeps it open. */
static void close_tap_window(struct button *button, uint32_t now_ms)
{
    uint32_t start_ms = button->raw ? button->raw_since_ms : now_ms;

    if (button->tap_pending && start_ms - button->released_ms > CONFIG_DOUBLE_TAP_MS) {
        button->tap_pending = false;
    }
}

enum button_event button_step(struct button *button, bool raw_pressed, uint32_t now_ms)
{
    if (raw_pressed != button->raw) {
        button->raw = raw_pressed;
        button->raw_since_ms = now_ms;
    }
    close_tap_window(button, now_ms);

    if (button->raw != button->pressed && now_ms - button->raw_since_ms >= CONFIG_DEBOUNCE_MS) {
        button->pressed = button->raw;
        if (button->pressed) {
            button->pressed_since_ms = button->raw_since_ms;
            button->long_reported = false;
            if (button->tap_pending) {
                button->tap_pending = false;
                button->long_reported = true;
                return BUTTON_DOUBLE;
            }
            return BUTTON_PRESS;
        }
        if (button->long_reported) {
            return BUTTON_NONE;
        }
        /* A press whose release is only seen after the long press time still counts as long. */
        if (button->raw_since_ms - button->pressed_since_ms >= CONFIG_LONG_PRESS_MS) {
            return BUTTON_LONG;
        }
        button->tap_pending = button->double_tap;
        button->released_ms = button->raw_since_ms;
        return BUTTON_SHORT;
    }

    if (button->pressed && button->raw && !button->long_reported
        && now_ms - button->pressed_since_ms >= CONFIG_LONG_PRESS_MS) {
        button->long_reported = true;
        return BUTTON_LONG;
    }
    return BUTTON_NONE;
}

bool button_busy(const struct button *button)
{
    return button->raw != button->pressed || (button->pressed && !button->long_reported) || button->tap_pending;
}
