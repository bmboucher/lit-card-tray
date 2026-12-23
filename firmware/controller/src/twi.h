/*
 * TWI0 host (master) on PC2/PC3, polled, with a time limit on every wait. AVR only.
 * The bus functions of hal.h are implemented in twi.c.
 */
#ifndef TWI_H
#define TWI_H

#include <stdint.h>

/* Routes TWI0 to PC2/PC3 and works out the baud rate. The host stays disabled until hal_bus_attach. */
void twi_init(uint32_t clock_hz);

#endif /* TWI_H */
