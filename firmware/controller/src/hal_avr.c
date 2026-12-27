#include "hal_avr.h"

#include <avr/interrupt.h>
#include <avr/io.h>
#include <util/delay.h>

#include "board.h"
#include "config.h"
#include "hal.h"

#define PIN_COUNT 8u
#define JUMPER_SETTLE_US 100
/* Data sheet 29.3.2.2: at most 1.5 MHz for ten bits; 10 MHz / 8 = 1.25 MHz. */
#define ADC_PRESCALER ADC_PRESC_DIV8_gc
/*
 * Data sheet 29.3.2.3 and 29.5.6: sampling time is 2 + SAMPLEN clocks, here 33 (26 us). VSENSE, USB_SENSE and
 * BAT_SENSE have a 50 kohm source. SAMPDLY stays 0: it is not combined with SAMPLEN.
 */
#define ADC_SAMPLE_LENGTH 31u
/* Data sheet 9.3.2.3: offset of the saved generator state in the EEPROM. */
#define RANDOM_EEPROM_OFFSET 0u

/* The signal's bit if it is on the port with this number, else 0. */
#define MASK_ON_PORT(id, name) (BOARD_PORT_OF_##name == (id) ? BOARD_MASK_##name : 0)
/* The pins of a port that keep their digital input buffer: the bus, the button and the driven outputs. */
#define KEPT_INPUTS(id) \
    (MASK_ON_PORT(id, SDA) | MASK_ON_PORT(id, SCL) | MASK_ON_PORT(id, BTN1) | \
     MASK_ON_PORT(id, LIGHT_PWR) | \
     MASK_ON_PORT(id, SW_EN) | MASK_ON_PORT(id, I2C_PULLUP) | MASK_ON_PORT(id, STATUS))

/* Data sheet 16.3.3.1: only Px2 and Px6 are fully asynchronous, so only they wake on both edges from power-down. */
_Static_assert(BOARD_BIT_OF_BTN1 == 2 || BOARD_BIT_OF_BTN1 == 6, "BTN1 must be on a fully asynchronous pin");

/* AINn is on PDn. */
_Static_assert(BOARD_PORT_OF_VSENSE == BOARD_PORT_ID_D && BOARD_BIT_OF_VSENSE == BOARD_ADC_VSENSE,
               "VSENSE is not on the pin of its ADC input");
_Static_assert(BOARD_PORT_OF_LIGHT == BOARD_PORT_ID_D && BOARD_BIT_OF_LIGHT == BOARD_ADC_LIGHT,
               "LIGHT is not on the pin of its ADC input");
_Static_assert(BOARD_PORT_OF_USB_SENSE == BOARD_PORT_ID_D && BOARD_BIT_OF_USB_SENSE == BOARD_ADC_USB_SENSE,
               "USB_SENSE is not on the pin of its ADC input");
_Static_assert(BOARD_PORT_OF_BAT_SENSE == BOARD_PORT_ID_D && BOARD_BIT_OF_BAT_SENSE == BOARD_ADC_BAT_SENSE,
               "BAT_SENSE is not on the pin of its ADC input");

/* hal_read_jumpers reads port A as one number. */
#define CHECK_JUMPER_(name, port, bit, value) \
    _Static_assert(BOARD_PORT_ID_##port == BOARD_PORT_ID_A && (value) == 1 << (bit), #name " does not fit PORTA");
BOARD_JUMPER_TABLE(CHECK_JUMPER_)
#undef CHECK_JUMPER_

#if CONFIG_DEBUG_UART_ENABLE
/* USART2 on its default pins (PORTMUX untouched): TXD is PF0. The receiver is not used. */
#define DEBUG_USART USART2
_Static_assert(BOARD_PORT_OF_DBG_TX == BOARD_PORT_ID_F && BOARD_BIT_OF_DBG_TX == 0, "DBG_TX is not TXD of USART2");
#endif

volatile uint16_t hal_avr_edge_count;

#if CONFIG_DEBUG_UART_ENABLE
static bool log_used;
#endif

/* Data sheet 16.3.1: unused and analog pins have their digital input buffer disabled. */
static void disable_inputs(PORT_t *port, uint8_t mask)
{
    register8_t *control = &port->PIN0CTRL;
    uint8_t bit;

    for (bit = 0u; bit < PIN_COUNT; bit++) {
        if (mask & (1u << bit)) {
            control[bit] = PORT_ISC_INPUT_DISABLE_gc;
        }
    }
}

void hal_avr_init_pins(void)
{
    /* Rail off and pull-ups unpowered; SDA and SCL driven low until the rail is up. */
    BOARD_SET_LOW(SW_EN);
    BOARD_MAKE_OUTPUT(SW_EN);
    BOARD_SET_LOW(I2C_PULLUP);
    BOARD_MAKE_OUTPUT(I2C_PULLUP);
    BOARD_SET_LOW(STATUS);
    BOARD_MAKE_OUTPUT(STATUS);
    BOARD_SET_LOW(SDA);
    BOARD_MAKE_OUTPUT(SDA);
    BOARD_SET_LOW(SCL);
    BOARD_MAKE_OUTPUT(SCL);
    BOARD_SET_LOW(LIGHT_PWR);
    BOARD_MAKE_OUTPUT(LIGHT_PWR);

    /* Jumpers (enabled only while read), the debug output pin, and the unused, unconnected and analog pins. */
    disable_inputs(&PORTA, (uint8_t)~KEPT_INPUTS(BOARD_PORT_ID_A));
    disable_inputs(&PORTC, (uint8_t)~KEPT_INPUTS(BOARD_PORT_ID_C));
    disable_inputs(&PORTD, (uint8_t)~KEPT_INPUTS(BOARD_PORT_ID_D));
    disable_inputs(&PORTF, (uint8_t)~KEPT_INPUTS(BOARD_PORT_ID_F));

    /*
     * The button: both edges wake the device from power-down.
     */
    BOARD_PIN_CONTROL(BTN1) = PORT_PULLUPEN_bm | PORT_ISC_BOTHEDGES_gc;
}

void hal_avr_init_peripherals(uint32_t clock_hz)
{
    /* Reference = VDD, so both readings are ratios of the 3.3 V supply. SAMPCAP is for references of 1 V and up. */
    ADC0.CTRLC = ADC_SAMPCAP_bm | ADC_REFSEL_VDDREF_gc | ADC_PRESCALER;
    ADC0.CTRLD = ADC_INITDLY_DLY32_gc;
    ADC0.SAMPCTRL = ADC_SAMPLE_LENGTH;

#if CONFIG_DEBUG_UART_ENABLE
    /* Normal mode: BAUD = 64 * f / (16 * baud), data sheet 23.3. */
    DEBUG_USART.BAUD = (uint16_t)((4UL * clock_hz + CONFIG_DEBUG_BAUD / 2UL) / CONFIG_DEBUG_BAUD);
    BOARD_SET_HIGH(DBG_TX);
    BOARD_MAKE_OUTPUT(DBG_TX);
    DEBUG_USART.CTRLB = USART_TXEN_bm;
#else
    (void)clock_hz;
#endif
}

bool hal_avr_button_pressed(void)
{
    return !BOARD_READ(BTN1);
}

void hal_set_rail_switch(bool on)
{
    if (on) {
        BOARD_SET_HIGH(SW_EN);
    } else {
        BOARD_SET_LOW(SW_EN);
    }
}

void hal_set_light_power(bool on)
{
    if (on) {
        BOARD_SET_HIGH(LIGHT_PWR);
    } else {
        BOARD_SET_LOW(LIGHT_PWR);
    }
}

void hal_set_status_led(bool on)
{
    if (on) {
        BOARD_SET_HIGH(STATUS);
    } else {
        BOARD_SET_LOW(STATUS);
    }
}

static uint16_t convert(void)
{
    ADC0.INTFLAGS = ADC_RESRDY_bm;
    ADC0.COMMAND = ADC_STCONV_bm;
    while (!(ADC0.INTFLAGS & ADC_RESRDY_bm)) {
    }
    return ADC0.RES;
}

/* The ADC is enabled only for the reading, so that it draws nothing in sleep. */
static uint16_t read_adc(uint8_t input)
{
    uint16_t result;

    ADC0.MUXPOS = input;
    ADC0.CTRLA = ADC_ENABLE_bm;
    (void)convert(); /* the first conversion after enabling is discarded */
    result = convert();
    ADC0.CTRLA = 0u;
    return result;
}

uint16_t hal_read_rail(void)
{
    return read_adc(BOARD_ADC_VSENSE);
}

uint16_t hal_read_light(void)
{
    return read_adc(BOARD_ADC_LIGHT);
}

uint16_t hal_read_battery(void)
{
    return read_adc(BOARD_ADC_BAT_SENSE);
}

uint16_t hal_read_charger(void)
{
    return read_adc(BOARD_ADC_USB_SENSE);
}

uint8_t hal_read_jumpers(void)
{
    register8_t *control = &PORTA.PIN0CTRL;
    uint8_t closed;
    uint8_t bit;

    for (bit = 0u; bit < PIN_COUNT; bit++) {
        control[bit] = PORT_PULLUPEN_bm;
    }
    _delay_us(JUMPER_SETTLE_US);
    closed = (uint8_t)~PORTA.IN;
    disable_inputs(&PORTA, 0xFFu);
    return closed;
}

/*
 * The copy taken in the pin interrupt. Reading TCB0 here would give nearly the same phase every time, because
 * the main loop runs just after the millisecond interrupt.
 */
uint16_t hal_timer_count(void)
{
    uint8_t status = SREG;
    uint16_t count;

    cli();
    count = hal_avr_edge_count;
    SREG = status;
    return count;
}

/* Data sheet 9.3.2: the EEPROM is read through the data space and written through the page buffer. */
uint32_t hal_avr_load_random(void)
{
    const volatile uint8_t *stored = (const volatile uint8_t *)(EEPROM_START + RANDOM_EEPROM_OFFSET);
    uint32_t state = 0u;
    uint8_t index;

    for (index = 0u; index < sizeof state; index++) {
        state |= (uint32_t)stored[index] << (8u * index);
    }
    return state;
}

void hal_save_random(uint32_t state)
{
    volatile uint8_t *stored = (volatile uint8_t *)(EEPROM_START + RANDOM_EEPROM_OFFSET);
    uint8_t index;

    while (NVMCTRL.STATUS & NVMCTRL_EEBUSY_bm) {
    }
    for (index = 0u; index < sizeof state; index++) {
        stored[index] = (uint8_t)(state >> (8u * index));
    }
    /* Erase and write only the bytes in the page buffer; it takes a few milliseconds and runs on its own. */
    _PROTECTED_WRITE_SPM(NVMCTRL.CTRLA, NVMCTRL_CMD_PAGEERASEWRITE_gc);
}

#if CONFIG_DEBUG_UART_ENABLE
static void log_char(char character)
{
    while (!(DEBUG_USART.STATUS & USART_DREIF_bm)) {
    }
    DEBUG_USART.STATUS = USART_TXCIF_bm;
    DEBUG_USART.TXDATAL = (uint8_t)character;
    log_used = true;
}

static void log_number(uint16_t value)
{
    char digits[5];
    uint8_t length = 0u;

    do {
        digits[length++] = (char)('0' + value % 10u);
        value /= 10u;
    } while (value != 0u);
    while (length > 0u) {
        log_char(digits[--length]);
    }
}

static void log_pair(char key, uint16_t value)
{
    log_char(key);
    log_char('=');
    log_number(value);
}

static void log_end(void)
{
    log_char('\r');
    log_char('\n');
}

static void log_line(char first, uint16_t value, char second, uint16_t other)
{
    log_pair(first, value);
    log_char(' ');
    log_pair(second, other);
    log_end();
}
#endif

/* "L=<reading> D=<1 dark, 0 light>" */
void hal_log_light(uint16_t reading, bool dark)
{
#if CONFIG_DEBUG_UART_ENABLE
    log_line('L', reading, 'D', dark);
#else
    (void)reading;
    (void)dark;
#endif
}

/* "S=<state number> N=<slots in use>" */
void hal_log_state(uint8_t state, uint8_t count)
{
#if CONFIG_DEBUG_UART_ENABLE
    log_line('S', state, 'N', count);
#else
    (void)state;
    (void)count;
#endif
}

/* "V=<battery reading> U=<charger reading>" */
void hal_log_battery(uint16_t battery_reading, uint16_t charger_reading)
{
#if CONFIG_DEBUG_UART_ENABLE
    log_line('V', battery_reading, 'U', charger_reading);
#else
    (void)battery_reading;
    (void)charger_reading;
#endif
}

/* "F=<version> J=<jumpers> R=<reset flags>", after a line end that separates it from anything before it. */
void hal_log_boot(uint8_t version, uint8_t jumpers, uint8_t reset_flags)
{
#if CONFIG_DEBUG_UART_ENABLE
    log_end();
    log_pair('F', version);
    log_char(' ');
    log_pair('J', jumpers);
    log_char(' ');
    log_pair('R', reset_flags);
    log_end();
#else
    (void)version;
    (void)jumpers;
    (void)reset_flags;
#endif
}

/* "B=<button number, always 1> P=<1 pressed, 0 released>" */
void hal_log_button(uint8_t number, bool pressed)
{
#if CONFIG_DEBUG_UART_ENABLE
    log_line('B', number, 'P', pressed);
#else
    (void)number;
    (void)pressed;
#endif
}

void hal_avr_flush_log(void)
{
#if CONFIG_DEBUG_UART_ENABLE
    if (log_used) {
        while (!(DEBUG_USART.STATUS & USART_TXCIF_bm)) {
        }
        log_used = false;
    }
#endif
}
