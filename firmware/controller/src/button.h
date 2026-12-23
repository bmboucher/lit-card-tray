/*
 * Debounce and short / long press classification of the push button. Portable C.
 */
#ifndef BUTTON_H
#define BUTTON_H

#include <stdbool.h>
#include <stdint.h>

enum button_event {
    BUTTON_NONE,
    BUTTON_PRESS, /* a press has started (after debouncing) */
    BUTTON_SHORT, /* released before the long press time */
    BUTTON_LONG   /* still held at the long press time; no SHORT follows */
};

struct button {
    bool raw;
    uint32_t raw_since_ms;
    bool pressed; /* debounced */
    uint32_t pressed_since_ms;
    bool long_reported;
};

void button_init(struct button *button);

/* Takes the pin state (true = pressed) at the given time; returns at most one event. */
enum button_event button_step(struct button *button, bool raw_pressed, uint32_t now_ms);

/*
 * True while a fine time base is needed: a level is being debounced or a press is waiting to become long.
 * A button held past the long press time is not busy; its release wakes the processor through the pin interrupt.
 */
bool button_busy(const struct button *button);

#endif /* BUTTON_H */
