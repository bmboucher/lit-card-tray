#include "twi.h"

#include <avr/io.h>
#include <stdbool.h>
#include <util/delay.h>

#include "board.h"
#include "config.h"
#include "hal.h"
#include "hal_avr.h"
#include "twi_baud.h"

#define BUS_PINS (BOARD_MASK_SDA | BOARD_MASK_SCL)
#define PULLUP_SETTLE_US 20
#define RECOVERY_CLOCKS 9
#define RECOVERY_HALF_PERIOD_US 5
#define ERROR_FLAGS (TWI_ARBLOST_bm | TWI_BUSERR_bm)

/* The ALT2 route of TWI0 fixes the two bus pins; this file uses PORTC for them. */
_Static_assert(BOARD_PORT_OF_SDA == BOARD_PORT_ID_C && BOARD_BIT_OF_SDA == 2, "SDA is not on PC2");
_Static_assert(BOARD_PORT_OF_SCL == BOARD_PORT_ID_C && BOARD_BIT_OF_SCL == 3, "SCL is not on PC3");

static uint8_t baud;

void twi_init(uint32_t clock_hz)
{
    /* Data sheet 15.3.4: ALT2 puts host SDA/SCL on PC2/PC3. */
    PORTMUX.TWISPIROUTEA = (uint8_t)((PORTMUX.TWISPIROUTEA & ~PORTMUX_TWI0_gm) | PORTMUX_TWI0_ALT2_gc);
    baud = twi_baud(clock_hz, CONFIG_BUS_HZ, CONFIG_BUS_RISE_NS);
}

/* A board that was cut off in the middle of a read can hold SDA low; extra clocks let it finish. */
static void recover_bus(void)
{
    uint8_t clock;

    /* The pins' output value is 0, so switching the direction is open drain: output = low, input = released. */
    for (clock = 0u; clock < RECOVERY_CLOCKS && !(PORTC.IN & BOARD_MASK_SDA); clock++) {
        PORTC.DIRSET = BOARD_MASK_SCL;
        _delay_us(RECOVERY_HALF_PERIOD_US);
        PORTC.DIRCLR = BOARD_MASK_SCL;
        _delay_us(RECOVERY_HALF_PERIOD_US);
    }
    /* A STOP condition: SDA rises while SCL is high. */
    PORTC.DIRSET = BOARD_MASK_SDA;
    _delay_us(RECOVERY_HALF_PERIOD_US);
    PORTC.DIRCLR = BOARD_MASK_SDA;
    _delay_us(RECOVERY_HALF_PERIOD_US);
}

/* Data sheet 25.3.2.1.1: baud first, then enable, then force the bus state to idle. */
static void enable_host(void)
{
    TWI0.MBAUD = baud;
    TWI0.MCTRLA = TWI_ENABLE_bm;
    TWI0.MSTATUS = TWI_BUSSTATE_IDLE_gc;
}

void hal_bus_attach(void)
{
    PORTC.OUTCLR = BUS_PINS;
    PORTC.DIRCLR = BUS_PINS;
    BOARD_SET_HIGH(I2C_PULLUP);
    _delay_us(PULLUP_SETTLE_US);
    recover_bus();
    enable_host();
}

void hal_bus_release(void)
{
    TWI0.MCTRLA = 0u;
    BOARD_SET_LOW(I2C_PULLUP);
    PORTC.OUTCLR = BUS_PINS;
    PORTC.DIRSET = BUS_PINS;
}

/* Waits for the address or data byte to finish. False on a time-out, a bus fault or a NACK. */
static bool wait_for_ack(void)
{
    uint16_t waited;

    for (waited = 0u; waited < CONFIG_BUS_TIMEOUT_US; waited++) {
        uint8_t status = TWI0.MSTATUS;
        if (status & (TWI_WIF_bm | TWI_RIF_bm)) {
            return !(status & (ERROR_FLAGS | TWI_RXACK_bm));
        }
        _delay_us(1);
    }
    return false;
}

static bool wait_for_idle(void)
{
    uint16_t waited;

    for (waited = 0u; waited < CONFIG_BUS_TIMEOUT_US; waited++) {
        if ((TWI0.MSTATUS & TWI_BUSSTATE_gm) == TWI_BUSSTATE_IDLE_gc) {
            return true;
        }
        _delay_us(1);
    }
    return false;
}

/* Ends the transaction with a STOP; after a fault or a time-out, starts the host and the bus afresh. */
static void finish(void)
{
    uint8_t status = TWI0.MSTATUS;
    bool owns_bus = (status & TWI_BUSSTATE_gm) == TWI_BUSSTATE_OWNER_gc;

    if (owns_bus && (status & TWI_WIF_bm) && !(status & ERROR_FLAGS)) {
        TWI0.MCTRLB = TWI_MCMD_STOP_gc;
        /* Wait for the STOP to be on the bus: the host stops in sleep (data sheet 25.3.5). */
        if (wait_for_idle()) {
            return;
        }
    }
    TWI0.MCTRLA = 0u;
    recover_bus();
    enable_host();
}

bool hal_bus_write(uint8_t address, const uint8_t values[BOARD_SLOTS_PER_DRIVER])
{
    uint8_t index;
    bool accepted;

    TWI0.MADDR = (uint8_t)(address << 1);
    accepted = wait_for_ack();
    if (accepted) {
        TWI0.MDATA = 0u; /* register pointer */
        accepted = wait_for_ack();
    }
    for (index = 0u; accepted && index < BOARD_SLOTS_PER_DRIVER; index++) {
        TWI0.MDATA = values[index];
        accepted = wait_for_ack();
    }
    finish();
    return accepted;
}
