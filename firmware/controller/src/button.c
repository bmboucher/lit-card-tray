#include "button.h"

#include "config.h"

void button_init(struct button *button)
{
    button->raw = false;
    button->raw_since_ms = 0u;
    button->pressed = false;
    button->pressed_since_ms = 0u;
    button->long_reported = false;
}

enum button_event button_step(struct button *button, bool raw_pressed, uint32_t now_ms)
{
    if (raw_pressed != button->raw) {
        button->raw = raw_pressed;
        button->raw_since_ms = now_ms;
    }

    if (button->raw != button->pressed && now_ms - button->raw_since_ms >= CONFIG_DEBOUNCE_MS) {
        button->pressed = button->raw;
        if (button->pressed) {
            button->pressed_since_ms = button->raw_since_ms;
            button->long_reported = false;
            return BUTTON_PRESS;
        }
        if (button->long_reported) {
            return BUTTON_NONE;
        }
        /* A press whose release is only seen after the long press time still counts as long. */
        return button->raw_since_ms - button->pressed_since_ms >= CONFIG_LONG_PRESS_MS ? BUTTON_LONG : BUTTON_SHORT;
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
    return button->raw != button->pressed || (button->pressed && !button->long_reported);
}
