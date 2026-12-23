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
 * Data sheet 29.3.2.3 and 29.5.6: sampling time is 2 + SAMPLEN clocks, here 33 (26 us). VSENSE has a 50 kohm
 * source. SAMPDLY stays 0: it is not combined with SAMPLEN.
 */
#define ADC_SAMPLE_LENGTH 31u
/* Data sheet 9.3.2.3: offset of the saved generator state in the EEPROM. */
#define RANDOM_EEPROM_OFFSET 0u

volatile uint16_t hal_avr_edge_count;

static bool log_used;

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
    PORTF.OUTCLR = BOARD_MASK_SW_EN | BOARD_MASK_I2C_PULLUP | BOARD_MASK_STATUS;
    PORTF.DIRSET = BOARD_MASK_SW_EN | BOARD_MASK_I2C_PULLUP | BOARD_MASK_STATUS;
    PORTC.OUTCLR = BOARD_MASK_SDA | BOARD_MASK_SCL;
    PORTC.DIRSET = BOARD_MASK_SDA | BOARD_MASK_SCL;
    PORTD.OUTCLR = BOARD_MASK_LIGHT_PWR;
    PORTD.DIRSET = BOARD_MASK_LIGHT_PWR;

    /* Jumpers (enabled only while read), the DBG pins, and the unused and analog pins. */
    disable_inputs(&PORTA, 0xFFu);
    disable_inputs(&PORTC, BOARD_MASK_DBG_TX | BOARD_MASK_DBG_RX);
    disable_inputs(&PORTD, (uint8_t)~(BOARD_MASK_BTN1 | BOARD_MASK_LIGHT_PWR));
    disable_inputs(&PORTF, (uint8_t)~(BOARD_MASK_SW_EN | BOARD_MASK_I2C_PULLUP | BOARD_MASK_STATUS));

    /*
     * The button on PD2. Data sheet 16.3.3.1: Px2 is a fully asynchronous pin, so both edges wake the device
     * from power-down.
     */
    PORTD.PIN2CTRL = PORT_PULLUPEN_bm | PORT_ISC_BOTHEDGES_gc;
}

void hal_avr_init_peripherals(uint32_t clock_hz)
{
    /* Reference = VDD, so both readings are ratios of the 3.3 V supply. SAMPCAP is for references of 1 V and up. */
    ADC0.CTRLC = ADC_SAMPCAP_bm | ADC_REFSEL_VDDREF_gc | ADC_PRESCALER;
    ADC0.CTRLD = ADC_INITDLY_DLY32_gc;
    ADC0.SAMPCTRL = ADC_SAMPLE_LENGTH;

#if CONFIG_DEBUG_UART_ENABLE
    /* USART1 on its default pins: TXD is PC0. Normal mode: BAUD = 64 * f / (16 * baud), data sheet 23.3. */
    USART1.BAUD = (uint16_t)((4UL * clock_hz + CONFIG_DEBUG_BAUD / 2UL) / CONFIG_DEBUG_BAUD);
    PORTC.OUTSET = BOARD_MASK_DBG_TX;
    PORTC.DIRSET = BOARD_MASK_DBG_TX;
    USART1.CTRLB = USART_TXEN_bm;
#else
    (void)clock_hz;
#endif
}

bool hal_avr_button_pressed(void)
{
    return !(PORTD.IN & BOARD_MASK_BTN1);
}

void hal_set_rail_switch(bool on)
{
    if (on) {
        PORTF.OUTSET = BOARD_MASK_SW_EN;
    } else {
        PORTF.OUTCLR = BOARD_MASK_SW_EN;
    }
}

void hal_set_light_power(bool on)
{
    if (on) {
        PORTD.OUTSET = BOARD_MASK_LIGHT_PWR;
    } else {
        PORTD.OUTCLR = BOARD_MASK_LIGHT_PWR;
    }
}

void hal_set_status_led(bool on)
{
    if (on) {
        PORTF.OUTSET = BOARD_MASK_STATUS;
    } else {
        PORTF.OUTCLR = BOARD_MASK_STATUS;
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
    while (!(USART1.STATUS & USART_DREIF_bm)) {
    }
    USART1.STATUS = USART_TXCIF_bm;
    USART1.TXDATAL = (uint8_t)character;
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

static void log_line(char first, uint16_t value, char second, uint16_t other)
{
    log_char(first);
    log_char('=');
    log_number(value);
    log_char(' ');
    log_char(second);
    log_char('=');
    log_number(other);
    log_char('\r');
    log_char('\n');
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

void hal_avr_flush_log(void)
{
    if (log_used) {
        while (!(USART1.STATUS & USART_TXCIF_bm)) {
        }
        log_used = false;
    }
}
