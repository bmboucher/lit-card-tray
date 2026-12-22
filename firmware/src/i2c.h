/*
 * TWI0 client (slave) that exposes the register map. AVR only.
 */
#ifndef I2C_H
#define I2C_H

#include <stdint.h>

/* Routes TWI0 to PC2/PC3 and enables the client at the given 7-bit address. */
void i2c_init(uint8_t address);

#endif /* I2C_H */
