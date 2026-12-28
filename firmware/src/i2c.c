#include "i2c.h"

#include <avr/interrupt.h>
#include <avr/io.h>
#include <stdbool.h>

#include "board.h"
#include "regmap.h"

_Static_assert(BOARD_PORT_OF_SDA == BOARD_PORT_ID_C && BOARD_PORT_OF_SCL == BOARD_PORT_ID_C,
               "TWI0 alternate route 2 uses PC2 and PC3");
_Static_assert(BOARD_I2C_ADDRESS_ALL < BOARD_I2C_ADDRESS_BASE ||
                   BOARD_I2C_ADDRESS_ALL >= BOARD_I2C_ADDRESS_BASE + (1 << BOARD_ADDRESS_JUMPER_COUNT),
               "the all-boards address is not one that the jumpers can select");

#define ACK_AND_CONTINUE (TWI_ACKACT_ACK_gc | TWI_SCMD_RESPONSE_gc)
#define NACK_AND_WAIT_FOR_START (TWI_ACKACT_NACK_gc | TWI_SCMD_COMPTRANS_gc)
/* BUSERR is only set while the TWI master is enabled, which never happens here. */
#define ERROR_FLAGS TWI_COLL_bm

/* True until the first data interrupt after an address match; RXACK is stale then. */
static bool first_read_after_address;

void i2c_init(uint8_t address)
{
    PORTMUX.TWISPIROUTEA = (uint8_t)((PORTMUX.TWISPIROUTEA & ~PORTMUX_TWI0_gm) | PORTMUX_TWI0_ALT2_gc);
    TWI0.SADDR = (uint8_t)(address << 1);
    /* With ADDREN set, SADDRMASK is a second address to match, not a mask (data sheet DS40002173A, 25.5.15). */
    TWI0.SADDRMASK = (uint8_t)((BOARD_I2C_ADDRESS_ALL << 1) | TWI_ADDREN_bm);
    TWI0.SCTRLA = TWI_DIEN_bm | TWI_APIEN_bm | TWI_ENABLE_bm;
}

static void handle_address_match(uint8_t status)
{
    if (status & TWI_DIR_bm) {
        first_read_after_address = true;
    } else {
        regmap_begin_write();
    }
    TWI0.SCTRLB = ACK_AND_CONTINUE;
}

static void handle_master_read(uint8_t status)
{
    bool master_nacked = !first_read_after_address && (status & TWI_RXACK_bm);

    if (master_nacked) {
        TWI0.SCTRLB = TWI_SCMD_COMPTRANS_gc;
        return;
    }
    first_read_after_address = false;
    TWI0.SDATA = regmap_read_byte();
    TWI0.SCTRLB = ACK_AND_CONTINUE;
}

static void handle_master_write(void)
{
    if (regmap_write_byte(TWI0.SDATA)) {
        TWI0.SCTRLB = ACK_AND_CONTINUE;
    } else {
        TWI0.SCTRLB = NACK_AND_WAIT_FOR_START;
    }
}

/* The client holds SCL low while an interrupt is pending, so this handler has no deadline. */
ISR(TWI0_TWIS_vect)
{
    uint8_t status = TWI0.SSTATUS;

    if (status & ERROR_FLAGS) {
        TWI0.SSTATUS = (uint8_t)(status & ERROR_FLAGS);
        TWI0.SCTRLB = NACK_AND_WAIT_FOR_START;
    } else if (status & TWI_APIF_bm) {
        if (status & TWI_AP_bm) {
            handle_address_match(status);
        } else {
            /* Cannot occur while PIEN is clear. The flag is cleared only so that an unexpected one cannot retrigger the interrupt forever. */
            TWI0.SSTATUS = TWI_APIF_bm;
        }
    } else if (status & TWI_DIF_bm) {
        if (status & TWI_DIR_bm) {
            handle_master_read(status);
        } else {
            handle_master_write();
        }
    }
}
