#include <avr/interrupt.h>
#include <avr/io.h>
#include <avr/sleep.h>
#include <stdbool.h>
#include <stdint.h>

#include "controller.h"
#include "hal_avr.h"
#include "twi.h"

#define PRESCALER_DIVIDE_BY_TWO (CLKCTRL_PDIV_2X_gc | CLKCTRL_PEN_bm)
#define FACTORY_CLOCK_HZ 20000000UL
#define ALTERNATE_CLOCK_HZ 16000000UL
#define PRESCALED_DIVIDER 2UL
#define MILLISECONDS_PER_SECOND 1000UL
/* The periodic interrupt is 1/16 s = 62.5 ms, counted as 62 and 63 ms in turn. */
#define TICK_MS 62u

static volatile uint32_t milliseconds;
static volatile uint8_t ticks;
static volatile bool in_power_down; /* the millisecond timer is stopped, so the tick keeps the time */
static volatile bool button_changed;

static struct controller controller;

/* As in the driver firmware: the CPU must stay at or below 10 MHz at 3.3 V. */
static uint32_t select_clock(void)
{
    uint32_t oscillator_hz = FACTORY_CLOCK_HZ;

    if ((FUSE.OSCCFG & FUSE_FREQSEL_gm) == FREQSEL_16MHZ_gc) {
        oscillator_hz = ALTERNATE_CLOCK_HZ;
    }
    _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, PRESCALER_DIVIDE_BY_TWO);
    return oscillator_hz / PRESCALED_DIVIDER;
}

/* TCB0 in periodic interrupt mode, one interrupt per millisecond. It stops in power-down by itself. */
static void start_millisecond_timer(uint32_t clock_hz)
{
    TCB0.CCMP = (uint16_t)(clock_hz / MILLISECONDS_PER_SECOND - 1u);
    TCB0.CTRLB = TCB_CNTMODE_INT_gc;
    TCB0.INTCTRL = TCB_CAPT_bm;
    TCB0.CTRLA = TCB_CLKSEL_CLKDIV1_gc | TCB_ENABLE_bm;
}

/*
 * Data sheet 22.5: the periodic interrupt timer on the internal 32.768 kHz oscillator, the only timer that runs
 * in power-down. The first period after enabling is of unknown length. It is never disabled, and RTC.CTRLA is
 * left alone.
 */
static void start_tick_timer(void)
{
    RTC.CLKSEL = RTC_CLKSEL_INT32K_gc;
    while (RTC.PITSTATUS & RTC_CTRLBUSY_bm) {
    }
    RTC.PITINTCTRL = RTC_PI_bm;
    RTC.PITCTRLA = RTC_PERIOD_CYC2048_gc | RTC_PITEN_bm;
}

ISR(TCB0_INT_vect)
{
    TCB0.INTFLAGS = TCB_CAPT_bm;
    milliseconds++;
}

ISR(RTC_PIT_vect)
{
    RTC.PITINTFLAGS = RTC_PI_bm;
    ticks++;
    if (in_power_down) {
        milliseconds += TICK_MS + (ticks & 1u);
    }
}

/* The buttons' pin interrupt; the vector's port is checked against board.h. */
_Static_assert(BOARD_PORT_OF_BTN1 == BOARD_PORT_ID_D, "the button interrupt handler is for port D");
_Static_assert(BOARD_PORT_OF_BTN2 == BOARD_PORT_ID_D, "the button interrupt handler is for port D");

ISR(PORTD_PORT_vect)
{
    uint8_t flags = BOARD_PORT(BTN1).INTFLAGS;

    BOARD_PORT(BTN1).INTFLAGS = flags;
    /*
     * The time of the edge within the millisecond, for the random generator. Bounce only overwrites it with a
     * later edge. An edge that ends power-down finds TCB0 where it stopped, so it adds little. This is the only
     * 16-bit read of TCB0, so nothing else can disturb its temporary register.
     */
    if (flags & BOARD_MASK_BTN1) {
        hal_avr_edge_count = TCB0.CNT;
    }
    button_changed = true;
}

static uint32_t read_milliseconds(void)
{
    uint32_t value;

    cli();
    value = milliseconds;
    sei();
    return value;
}

/* Sleeps until any interrupt, unless a button changed since its level was read. */
static void sleep_until_interrupt(enum controller_sleep sleep)
{
    bool down = sleep == CONTROLLER_SLEEP_DOWN;

    if (down) {
        hal_avr_flush_log();
    }
    set_sleep_mode(down ? SLEEP_MODE_PWR_DOWN : SLEEP_MODE_IDLE);
    cli();
    if (!button_changed) {
        in_power_down = down;
        sleep_enable();
        sei();
        sleep_cpu(); /* the instruction after sei runs before any interrupt */
        sleep_disable();
        in_power_down = false;
    }
    sei();
}

int main(void)
{
    /* The flags add up over resets until cleared (by writing ones), so take them first. */
    uint8_t reset_flags = RSTCTRL.RSTFR;
    RSTCTRL.RSTFR = reset_flags;

    uint32_t clock_hz = select_clock();

    hal_avr_init_pins();
    hal_avr_init_peripherals(clock_hz);
    twi_init(clock_hz);
    start_millisecond_timer(clock_hz);
    start_tick_timer();
    sei();

    controller_init(&controller, hal_avr_load_random(), read_milliseconds(), reset_flags);
    for (;;) {
        struct controller_inputs inputs;
        enum controller_sleep sleep;

        button_changed = false;
        inputs.now_ms = read_milliseconds();
        inputs.ticks = ticks;
        inputs.button_pressed = hal_avr_button_pressed();
        inputs.button2_pressed = hal_avr_button2_pressed();
        sleep = controller_step(&controller, &inputs);
        if (sleep != CONTROLLER_RUN_AGAIN) {
            sleep_until_interrupt(sleep);
        }
    }
}
