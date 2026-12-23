/*
 * Pin assignments of the controller board (ATmega4808, 32-pin TQFP) and the fixed numbers of the box.
 *
 * This header is portable (no AVR headers) so that the host tests can use it.
 * tools/check_pin_map.py parses the two tables below with a regular expression
 * and compares them with the board design, so keep every row in the shape
 * shown.
 */
#ifndef BOARD_H
#define BOARD_H

/* net name on the board, port, bit */
#define BOARD_SIGNAL_TABLE(X) \
    X(DBG_TX, C, 0) \
    X(DBG_RX, C, 1) \
    X(SDA, C, 2) \
    X(SCL, C, 3) \
    X(VSENSE, D, 0) \
    X(BTN1, D, 2) \
    X(LIGHT, D, 4) \
    X(LIGHT_PWR, D, 5) \
    X(BTN2, D, 6) \
    X(SW_EN, F, 2) \
    X(I2C_PULLUP, F, 3) \
    X(STATUS, F, 4)

/* solder jumper net, port, bit, value a closed jumper adds */
#define BOARD_JUMPER_TABLE(X) \
    X(COUNT0, A, 0, 1) \
    X(COUNT1, A, 1, 2) \
    X(COUNT2, A, 2, 4) \
    X(COUNT3, A, 3, 8) \
    X(COUNT4, A, 4, 16) \
    X(COUNT5, A, 5, 32) \
    X(COUNT6, A, 6, 64) \
    X(COUNT7, A, 7, 128)

/* ADC input numbers: AINn is on PDn for n = 0 to 7. */
#define BOARD_ADC_VSENSE 0
#define BOARD_ADC_LIGHT 4

/* Driver board of slot s: address BOARD_I2C_ADDRESS_BASE + s / 24, register s % 24. */
#define BOARD_I2C_ADDRESS_BASE 0x20
#define BOARD_DRIVER_COUNT 6
#define BOARD_SLOTS_PER_DRIVER 24
#define BOARD_SLOT_COUNT 144
#define BOARD_PICK_COUNT 10

/* Bit masks of the signals, generated from BOARD_SIGNAL_TABLE. */
#define BOARD_DECLARE_SIGNAL_(name, port, bit) BOARD_MASK_##name = 1 << (bit),
enum board_signal_constants {
    BOARD_SIGNAL_TABLE(BOARD_DECLARE_SIGNAL_)
    BOARD_SIGNAL_MASK_END_ = 0
};
#undef BOARD_DECLARE_SIGNAL_

#endif /* BOARD_H */
