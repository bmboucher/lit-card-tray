#include "controller.h"

#include <string.h>

#include "animation.h"
#include "config.h"
#include "draw.h"
#include "hal.h"
#include "slots.h"

static void read_count(struct controller *controller)
{
    controller->count = slots_in_use(hal_read_jumpers());
}

static void run_actions(struct controller *controller, uint8_t actions, uint32_t now_ms)
{
    if (actions & (ACTION_READ_COUNT | ACTION_DRAW)) {
        read_count(controller);
    }
    if (actions & ACTION_DRAW) {
        controller->pick_count = draw_slots(&controller->rng, controller->count, controller->picks);
        controller->shuffle_seed = (uint16_t)rng_next(&controller->rng);
        hal_save_random(controller->rng.state);
    }
    if (actions & ACTION_CLEAR_SELECTION) {
        memset(controller->picks, 0, sizeof controller->picks);
        controller->pick_count = 0u;
    }
    if (actions & ACTION_RESTART_DARK_HOLD) {
        light_restart_hold(&controller->light, now_ms);
    }
}

static void handle_event(struct controller *controller, enum box_event event, uint32_t now_ms)
{
    enum box_state before = controller->box.state;
    uint8_t actions = box_handle(&controller->box, event);

    if (controller->box.state == STATE_BATTERY && before != STATE_BATTERY) {
        controller->gauge_slots = battery_gauge_slots(&controller->battery);
    }
    run_actions(controller, actions, now_ms);
    if (controller->box.state != before || (actions & ACTION_DRAW)) {
        controller->timer_started = false;
        hal_log_state((uint8_t)controller->box.state, controller->count);
    }
}

static void step_button(struct controller *controller, const struct controller_inputs *inputs)
{
    bool was_pressed = controller->button.pressed;
    enum button_event event;

    /* Without a battery there is no gauge to ask for, and every press is an ordinary one. */
    button_set_double_tap(&controller->button, controller->battery.present);
    event = button_step(&controller->button, inputs->button_pressed, inputs->now_ms);

    /* Before the event, so that the button line precedes the state line it causes. */
    if (controller->button.pressed != was_pressed) {
        hal_log_button(1u, controller->button.pressed);
    }

    if (event == BUTTON_NONE) {
        return;
    }
    /* The time of the event and the fast counter at the last button edge feed the generator. */
    rng_stir(&controller->rng, (inputs->now_ms << 16) ^ hal_timer_count());
    switch (event) {
    case BUTTON_PRESS:
        handle_event(controller, EVENT_PRESS, inputs->now_ms);
        break;
    case BUTTON_SHORT:
        handle_event(controller, EVENT_SHORT, inputs->now_ms);
        break;
    case BUTTON_LONG:
        handle_event(controller, EVENT_LONG, inputs->now_ms);
        break;
    default:
        handle_event(controller, EVENT_DOUBLE, inputs->now_ms);
        break;
    }
}

/*
 * One sample of the battery and the charger; returns the charger reading. The debug line is sent if asked for or if
 * something has changed.
 */
static uint16_t take_battery_sample(struct controller *controller, bool rail_off, bool report)
{
    uint16_t battery = hal_read_battery();
    uint16_t charger = hal_read_charger();

    if (battery_add_sample(&controller->battery, battery, charger, rail_off) || report) {
        hal_log_battery(battery, charger);
    }
    return charger;
}

/* In every state, so that a lockout is entered and left. The tick ends power-down often enough. */
static void step_battery(struct controller *controller, const struct controller_inputs *inputs)
{
    if ((uint8_t)(inputs->ticks - controller->battery_tick) < CONFIG_BATTERY_INTERVAL_TICKS) {
        return;
    }
    controller->battery_tick = inputs->ticks;
    controller->battery_samples++;
    (void)take_battery_sample(controller, controller->power.phase == POWER_OFF,
                              controller->battery_samples % CONFIG_BATTERY_LOG_SAMPLES == 0u);
    handle_event(controller, battery_blocks(&controller->battery) ? EVENT_BATTERY_LOW : EVENT_BATTERY_OK,
                 inputs->now_ms);
}

static void take_light_sample(struct controller *controller, uint32_t now_ms)
{
    uint16_t reading = hal_read_light();

    hal_set_light_power(false);
    controller->sampling = false;
    light_add_sample(&controller->light, reading, now_ms);
    rng_stir(&controller->rng, reading);
    hal_log_light(reading, controller->light.dark);
    if (!controller->light.dark) {
        handle_event(controller, EVENT_LIGHT, now_ms);
    }
}

/* The sensor is only read with the rail off and decayed, so that the box's own LEDs cannot reach it. */
static void step_light(struct controller *controller, const struct controller_inputs *inputs)
{
    bool closed = controller->box.state == STATE_CLOSED;
    bool allowed = (closed || controller->box.state == STATE_IDLE) && controller->power.phase == POWER_OFF;

    if (!allowed) {
        if (controller->sampling) {
            hal_set_light_power(false);
            controller->sampling = false;
        }
        controller->next_sample_tick = inputs->ticks;
        return;
    }
    if (controller->sampling) {
        if ((uint8_t)(inputs->ticks - controller->sample_on_tick) >= CONFIG_LIGHT_SETTLE_TICKS) {
            take_light_sample(controller, inputs->now_ms);
        }
    } else if ((int8_t)(uint8_t)(inputs->ticks - controller->next_sample_tick) >= 0) {
        hal_set_light_power(true);
        controller->sampling = true;
        controller->sample_on_tick = inputs->ticks;
        controller->next_sample_tick = (uint8_t)(inputs->ticks
            + (closed ? CONFIG_LIGHT_INTERVAL_CLOSED_TICKS : CONFIG_LIGHT_INTERVAL_IDLE_TICKS));
    }
    if (controller->box.state == STATE_IDLE && light_dark_held(&controller->light, inputs->now_ms)) {
        handle_event(controller, EVENT_DARK_HELD, inputs->now_ms);
    }
}

static void render_frame(struct controller *controller, uint32_t elapsed_ms)
{
    switch (controller->box.state) {
    case STATE_WAKE:
        animation_wake(controller->frame, elapsed_ms, controller->count);
        break;
    case STATE_DRAW:
        animation_draw(controller->frame, elapsed_ms, controller->count, controller->picks,
                       controller->pick_count, controller->shuffle_seed);
        break;
    case STATE_BATTERY:
        animation_battery(controller->frame, elapsed_ms, controller->gauge_slots, controller->battery.charging);
        break;
    default:
        animation_show(controller->frame, controller->count, controller->picks, controller->pick_count);
        break;
    }
}

/* After a short press the rail stays up while a second tap may still ask for the gauge. */
static bool wants_rail(const struct controller *controller)
{
    return box_needs_power(controller->box.state)
        || (button_tap_pending(&controller->button) && controller->battery.present
            && controller->box.state != STATE_LOCKOUT);
}

static void step_display(struct controller *controller, uint32_t now_ms)
{
    uint32_t interval = controller->box.state == STATE_SHOW ? CONFIG_SHOW_REFRESH_MS : CONFIG_FRAME_MS;
    bool first = false;

    if (!power_is_ready(&controller->power)) {
        return;
    }
    if (!box_needs_power(controller->box.state)) {
        /* The rail is held for a second tap: the LEDs go dark now, as they would at switch-off. */
        if (controller->lit) {
            controller->lit = false;
            memset(controller->frame, 0, sizeof controller->frame);
            power_write_frame(&controller->power, controller->frame);
        }
        return;
    }
    if (!controller->timer_started) {
        controller->timer_started = true;
        controller->state_start_ms = now_ms;
        first = true;
    }
    if (now_ms - controller->state_start_ms >= box_timeout_ms(controller->box.state)) {
        handle_event(controller, EVENT_TIMEOUT, now_ms);
        return;
    }
    if (first || now_ms - controller->last_frame_ms >= interval) {
        controller->last_frame_ms = now_ms;
        render_frame(controller, now_ms - controller->state_start_ms);
        controller->lit = true;
        power_write_frame(&controller->power, controller->frame);
    }
}

/* The status LED is on while the LEDs are wanted and the rail or a driver board has failed. */
static void show_faults(const struct controller *controller)
{
    const struct power *power = &controller->power;

    hal_set_status_led(power->wanted && (power->phase == POWER_FAULT
                       || (power->phase == POWER_ON && power->present != POWER_ALL_BOARDS)));
}

static enum controller_sleep sleep_wanted(const struct controller *controller)
{
    enum power_phase phase = controller->power.phase;
    enum box_state state = controller->box.state;
    bool needs_milliseconds = button_busy(&controller->button)
        || state == STATE_WAKE || state == STATE_DRAW || state == STATE_BATTERY
        || phase == POWER_RISING || phase == POWER_BOOTING || phase == POWER_BLANKING;

    return needs_milliseconds ? CONTROLLER_SLEEP_IDLE : CONTROLLER_SLEEP_DOWN;
}

void controller_init(struct controller *controller, uint32_t random_seed, uint32_t now_ms, uint8_t reset_flags)
{
    uint8_t jumpers;

    memset(controller, 0, sizeof *controller);
    hal_set_light_power(false);
    hal_set_status_led(false);
    box_init(&controller->box);
    button_init(&controller->button);
    light_init(&controller->light);
    battery_init(&controller->battery);
    power_init(&controller->power, now_ms);
    rng_seed(&controller->rng, random_seed);
    jumpers = hal_read_jumpers();
    controller->count = slots_in_use(jumpers);
    hal_log_boot(CONFIG_FIRMWARE_VERSION, jumpers, reset_flags);
    /* The rail switch is off here, so this sample is one without the load of the LEDs. */
    battery_trust_first_sample(&controller->battery, take_battery_sample(controller, true, true));
    if (battery_blocks(&controller->battery)) {
        (void)box_handle(&controller->box, EVENT_BATTERY_LOW);
    }
    hal_log_state((uint8_t)controller->box.state, controller->count);
}

enum controller_sleep controller_step(struct controller *controller, const struct controller_inputs *inputs)
{
    enum box_state state = controller->box.state;
    enum power_phase phase = controller->power.phase;

    step_button(controller, inputs);
    step_battery(controller, inputs);
    power_request(&controller->power, wants_rail(controller));
    power_step(&controller->power, inputs->now_ms);
    step_light(controller, inputs);
    power_request(&controller->power, wants_rail(controller));
    step_display(controller, inputs->now_ms);
    show_faults(controller);

    if (controller->box.state != state || controller->power.phase != phase) {
        return CONTROLLER_RUN_AGAIN;
    }
    return sleep_wanted(controller);
}
