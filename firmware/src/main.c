#include <avr/interrupt.h>
#include <avr/io.h>
#include <avr/sleep.h>
#include <stdbool.h>
#include <stdint.h>

#ifndef F_CPU
#error "F_CPU must be defined by the build (10000000UL); it is used only for _delay_ms."
#endif
#include <util/delay.h>

#include "board.h"
#include "i2c.h"
#include "regmap.h"
#include "scan.h"

_Static_assert(BOARD_PORT_OF_NSLEEP == BOARD_PORT_ID_C, "nSLEEP is on port C");
_Static_assert(BOARD_PORT_OF_NFAULT == BOARD_PORT_ID_C, "nFAULT is on port C");
_Static_assert(BOARD_PORT_OF_ADDR0 == BOARD_PORT_ID_F, "address jumpers are on port F");
_Static_assert(BOARD_PORT_OF_ADDR1 == BOARD_PORT_ID_F, "address jumpers are on port F");
_Static_assert(BOARD_PORT_OF_ADDR2 == BOARD_PORT_ID_F, "address jumpers are on port F");
_Static_assert(BOARD_PORT_OF_PF3 == BOARD_PORT_ID_F, "TP1 is on port F");
_Static_assert(BOARD_PORT_OF_PF4 == BOARD_PORT_ID_F, "TP2 is on port F");
_Static_assert(BOARD_PORT_OF_STATUS == BOARD_PORT_ID_F, "status LED is on port F");

#define ALL_PINS 0xFFu
#define PRESCALER_DIVIDE_BY_TWO (CLKCTRL_PDIV_2X_gc | CLKCTRL_PEN_bm)
#define FACTORY_CLOCK_HZ 20000000UL
#define ALTERNATE_CLOCK_HZ 16000000UL
#define PRESCALED_DIVIDER 2UL
#define STARTUP_LED_MS 200
#define PULLUP_SETTLE_US 100
#define DRIVER_WAKE_MS 2
#define JUMPER_MASK (BOARD_MASK_ADDR0 | BOARD_MASK_ADDR1 | BOARD_MASK_ADDR2)
#define PORTF_OUTPUTS (BOARD_MASK_PF3 | BOARD_MASK_PF4 | BOARD_MASK_STATUS)

/* The factory fuse selects 20 MHz; 16 MHz is the other legal value. The CPU must stay at or below 10 MHz at 3.3 V. */
static uint32_t select_clock(void)
{
    uint32_t oscillator_hz = FACTORY_CLOCK_HZ;

    if ((FUSE.OSCCFG & FUSE_FREQSEL_gm) == FREQSEL_16MHZ_gc) {
        oscillator_hz = ALTERNATE_CLOCK_HZ;
    }
    _PROTECTED_WRITE(CLKCTRL.MCLKCTRLB, PRESCALER_DIVIDE_BY_TWO);
    return oscillator_hz / PRESCALED_DIVIDER;
}

/* Lines start floating (all pins low); the drivers stay asleep until the pins are outputs. */
static void configure_pins(void)
{
    PORTA.OUT = 0u;
    PORTD.OUT = 0u;
    PORTA.DIR = ALL_PINS;
    PORTD.DIR = ALL_PINS;
    PORTC.OUTCLR = BOARD_MASK_NSLEEP;
    PORTC.DIRSET = BOARD_MASK_NSLEEP;
    PORTF.OUTCLR = PORTF_OUTPUTS;
    PORTF.DIRSET = PORTF_OUTPUTS;
}

/* A closed jumper ties its pin to ground, which counts as 1. */
static uint8_t read_address_jumpers(void)
{
    PORTF.PIN0CTRL = PORT_PULLUPEN_bm;
    PORTF.PIN1CTRL = PORT_PULLUPEN_bm;
    PORTF.PIN2CTRL = PORT_PULLUPEN_bm;
    _delay_us(PULLUP_SETTLE_US);
    return (uint8_t)(~PORTF.IN & JUMPER_MASK);
}

static void show_status_led(bool on)
{
    if (on) {
        PORTF.OUTSET = BOARD_MASK_STATUS;
    } else {
        PORTF.OUTCLR = BOARD_MASK_STATUS;
    }
}

static void halt_with_led_on(void)
{
    show_status_led(true);
    cli();
    for (;;) {
        sleep_mode();
    }
}

int main(void)
{
    uint32_t clock_hz = select_clock();
    uint8_t jumpers;

    configure_pins();
    jumpers = read_address_jumpers();

    show_status_led(true);
    _delay_ms(STARTUP_LED_MS);
    show_status_led(false);

    /* A rejected clock halts here, with the drivers still asleep. */
    regmap_init();
    if (!scan_init(clock_hz)) {
        halt_with_led_on();
    }

    PORTC.OUTSET = BOARD_MASK_NSLEEP;
    _delay_ms(DRIVER_WAKE_MS);

    i2c_init((uint8_t)(BOARD_I2C_ADDRESS_BASE + jumpers));

    CPUINT.LVL1VEC = TCA0_CMP0_vect_num;
    scan_start();
    sei();

    set_sleep_mode(SLEEP_MODE_IDLE);
    for (;;) {
        sleep_mode();
        show_status_led(!(PORTC.IN & BOARD_MASK_NFAULT));
    }
}
