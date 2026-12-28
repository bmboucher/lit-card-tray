/*
 * Pin and slot assignments of the driver board (ATmega4808, 32-pin TQFP).
 *
 * This header is portable (no AVR headers) so that the host tests can use it.
 * tools/check_pin_map.py parses the two tables below with a regular expression
 * and compares them with the board design, so keep every row in the shape
 * shown.
 */
#ifndef BOARD_H
#define BOARD_H

/* line, port, bit of the "high" input, bit of the "low" input. Order: L0..L3 then P0..P3. */
#define BOARD_LINE_TABLE(X) \
    X(L0, A, 0, 1) \
    X(L1, A, 4, 5) \
    X(L2, D, 0, 1) \
    X(L3, D, 4, 5) \
    X(P0, A, 3, 2) \
    X(P1, A, 7, 6) \
    X(P2, D, 3, 2) \
    X(P3, D, 7, 6)

/* net name on the board, port, bit */
#define BOARD_SIGNAL_TABLE(X) \
    X(NSLEEP, C, 0) \
    X(NFAULT, C, 1) \
    X(SDA, C, 2) \
    X(SCL, C, 3) \
    X(ADDR0, F, 0) \
    X(ADDR1, F, 1) \
    X(ADDR2, F, 2) \
    X(PF3, F, 3) \
    X(PF4, F, 4) \
    X(STATUS, F, 5)

#define BOARD_I2C_ADDRESS_BASE 0x20
/* Every board also answers this address, so that one write reaches all of them. */
#define BOARD_I2C_ADDRESS_ALL 0x30
#define BOARD_ADDRESS_JUMPER_COUNT 3
#define BOARD_LINES_PER_BOARD 4
#define BOARD_LED_BOARD_COUNT 2
#define BOARD_SLOTS_PER_BOARD 12
#define BOARD_SLOT_COUNT 24

/* Numbers for the port letters, used to compare ports at compile time. */
#define BOARD_PORT_ID_A 0
#define BOARD_PORT_ID_B 1
#define BOARD_PORT_ID_C 2
#define BOARD_PORT_ID_D 3
#define BOARD_PORT_ID_E 4
#define BOARD_PORT_ID_F 5

/* Bit masks of the control signals, generated from BOARD_SIGNAL_TABLE. */
#define BOARD_DECLARE_SIGNAL_(name, port, bit) \
    BOARD_MASK_##name = 1 << (bit), \
    BOARD_PORT_OF_##name = BOARD_PORT_ID_##port,
enum board_signal_constants {
    BOARD_SIGNAL_TABLE(BOARD_DECLARE_SIGNAL_)
    BOARD_SIGNAL_MASK_END_ = 0
};
#undef BOARD_DECLARE_SIGNAL_

#endif /* BOARD_H */
