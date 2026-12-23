/*
 * Baud register value of the TWI host (data sheet DS40002173C section 25.3.2.2.1, equations 25-3 and 25-5).
 * Portable C.
 */
#ifndef TWI_BAUD_H
#define TWI_BAUD_H

#include <stdint.h>

/* Shortest SCL low time of the I2C specification for standard mode and fast mode. */
#define TWI_LOW_NS_STANDARD 4700UL
#define TWI_LOW_NS_FAST 1300UL
#define TWI_STANDARD_MAX_HZ 100000UL
/* Allowance for the output fall time, which the low time includes. */
#define TWI_FALL_NS 100UL

/*
 * The larger of: BAUD = f / (2 * f_scl) - 5 - f * t_rise / 2 (the wanted frequency), and
 * BAUD = f * (t_low + t_fall) - 5 (the shortest allowed low time), each rounded up.
 */
static inline uint8_t twi_baud(uint32_t clock_hz, uint32_t bus_hz, uint32_t rise_ns)
{
    uint32_t clock_khz = clock_hz / 1000UL;
    uint32_t low_ns = (bus_hz > TWI_STANDARD_MAX_HZ ? TWI_LOW_NS_FAST : TWI_LOW_NS_STANDARD) + TWI_FALL_NS;
    uint32_t for_low = (clock_khz * low_ns + 999999UL) / 1000000UL;
    uint32_t period = (clock_hz + 2UL * bus_hz - 1UL) / (2UL * bus_hz);
    uint32_t rise = clock_khz * rise_ns / 2000000UL;
    uint32_t for_frequency = period > rise ? period - rise : 0u;
    uint32_t wanted = for_frequency > for_low ? for_frequency : for_low;

    return (uint8_t)(wanted > 5u ? wanted - 5u : 0u);
}

#endif /* TWI_BAUD_H */
