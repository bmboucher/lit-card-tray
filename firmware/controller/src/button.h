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
    BUTTON_LONG,  /* still held at the long press time; no SHORT follows */
    BUTTON_DOUBLE /* a second tap, instead of its PRESS; nothing more follows for it */
};

struct button {
    bool raw;
    uint32_t raw_since_ms;
    bool pressed; /* debounced */
    uint32_t pressed_since_ms;
    bool long_reported; /* nothing more is reported for this press */
    bool double_tap;    /* double taps are recognised */
    bool tap_pending;   /* a short press has been released and a second one may still follow */
    uint32_t released_ms;
};

/* Double taps are off. */
void button_init(struct button *button);

/*
 * Switches the recognition of double taps. While it is off, a second press is an ordinary one and no window
 * follows a release; switching it off ends an open window.
 */
void button_set_double_tap(struct button *button, bool enabled);

/* A short press has been released and a second tap may still follow. */
bool button_tap_pending(const struct button *button);

/* Takes the pin state (true = pressed) at the given time; returns at most one event. */
enum button_event button_step(struct button *button, bool raw_pressed, uint32_t now_ms);

/*
 * True while a fine time base is needed: a level is being debounced, a press is waiting to become long or a
 * second tap may still follow.
 * A button held past the long press time is not busy; its release wakes the processor through the pin interrupt.
 */
bool button_busy(const struct button *button);

#endif /* BUTTON_H */
