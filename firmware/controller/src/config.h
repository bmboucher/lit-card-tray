/*
 * Constants of the controller firmware, including the ones to tune on the real box. Portable C (no AVR headers).
 * Times are in milliseconds unless the name says otherwise.
 */
#ifndef CONFIG_H
#define CONFIG_H

#include "board.h"

/* Reported in the boot line of the debug UART. */
#define CONFIG_FIRMWARE_VERSION 4u

/*
 * ---- Card slots in use, 1 to 144. Change the number and reflash when cards are added. ----
 * Slots in use fill in order from slot 0 without gaps. Slot 0 is at the driver end of the tray furthest from the
 * controller, on the driver board at address 0x20. A build can set the number with -D.
 */
#ifndef CONFIG_SLOTS_IN_USE
#define CONFIG_SLOTS_IN_USE 144u
#endif
_Static_assert(CONFIG_SLOTS_IN_USE >= 1 && CONFIG_SLOTS_IN_USE <= BOARD_SLOT_COUNT,
               "CONFIG_SLOTS_IN_USE must be 1 to BOARD_SLOT_COUNT");

/* ---- Light sensor. A reading is 0 to 1023 of the supply; more dark = higher. TUNE ON THE REAL BOX. ---- */
/* A reading at or above this is dark (0.45 of full scale). */
#define CONFIG_LIGHT_DARK_READING 460u
/* A reading at or below this is light (0.29 of full scale). Readings between the two keep the last answer. */
#define CONFIG_LIGHT_LIGHT_READING 297u
/* How long it must stay dark in IDLE before the box counts as closed. */
#define CONFIG_DARK_HOLD_MS 60000UL
/* Timer ticks (1/16 s) with the sensor powered before it is read. 2 ticks give at least one full period, 62.5 ms. */
#define CONFIG_LIGHT_SETTLE_TICKS 2u
/* Timer ticks from one light sample to the next. */
#define CONFIG_LIGHT_INTERVAL_CLOSED_TICKS 8u
#define CONFIG_LIGHT_INTERVAL_IDLE_TICKS 16u

/* ---- Push button ---- */
#define CONFIG_DEBOUNCE_MS 30u
#define CONFIG_LONG_PRESS_MS 800u

/* A second press starting at most this long after a short press is released is a double tap. */
#define CONFIG_DOUBLE_TAP_MS 300u

/* ---- Battery: one Li-ion cell, read through a divider by two against the 3.3 V supply. ---- */
/*
 * Battery voltage at a reading of 1023. One-point calibration: 1023 * measured battery mV / reading.
 */
#define CONFIG_BATTERY_FULL_SCALE_MV 6600u
/* A sample below this means there is no battery (an open input reads 0 to 2). */
#define CONFIG_BATTERY_ABSENT_MV 2000u
/* This many samples in a row below LOW lock the box; as many at or above OK release it. */
#define CONFIG_BATTERY_LOW_MV 3300u
#define CONFIG_BATTERY_OK_MV 3500u
/* Samples in the low / OK counts and in the average behind the gauge. */
#define CONFIG_BATTERY_FILTER_SAMPLES 8u
/* Timer ticks (1/16 s) from one battery sample to the next. */
#define CONFIG_BATTERY_INTERVAL_TICKS 8u
/* The debug line is also sent at every this many samples. */
#define CONFIG_BATTERY_LOG_SAMPLES 16u
/* Taken off the measured voltage for the gauge while the cell is charging. */
#define CONFIG_BATTERY_CHARGE_OFFSET_MV 100u
/* How long the gauge is shown, its brightness, and the time the blinking slot is on and off while charging. */
#define CONFIG_BATTERY_SHOW_MS 5000UL
#define CONFIG_BATTERY_BRIGHTNESS 120u
#define CONFIG_BATTERY_BLINK_MS 500u

/* ---- Charger. Reading of USB_SENSE, half the charger pin's voltage; two samples in a row change the answer. ---- */
/* 4.3 V and 4.0 V at the pin: the charger chip needs about 4.35 V, and holds a weak source at about 4.55 V. */
#define CONFIG_CHARGER_ON_READING 667u
#define CONFIG_CHARGER_OFF_READING 620u

/* ---- State timeouts ---- */
#define CONFIG_WAKE_TIMEOUT_MS 8000UL
#define CONFIG_SHOW_TIMEOUT_MS 600000UL

/* ---- Animations. Brightness is 0 to 255. ---- */
#define CONFIG_FRAME_MS 20u
/* While the ten slots are held lit, the frame is sent again at this interval. */
#define CONFIG_SHOW_REFRESH_MS 1000u
#define CONFIG_SHOW_BRIGHTNESS 180u
#define CONFIG_WAKE_STEP_MS 30u
#define CONFIG_DRAW_SHUFFLE_MS 1800u
#define CONFIG_DRAW_SHUFFLE_STEP_MS 90u
#define CONFIG_DRAW_SHUFFLE_BRIGHTNESS 90u
#define CONFIG_DRAW_REVEAL_STEP_MS 150u
/* Length of the selection animation: the shuffle, ten reveals and a short rest. */
#define CONFIG_DRAW_MS 3600UL

/* ---- Driver rail. Readings of VSENSE, which is half the rail voltage, against the 3.3 V supply. ---- */
/* 4.5 V: the rail is up. */
#define CONFIG_RAIL_UP_READING 698u
/* 3.0 V: below this after the rise timeout the rail is taken to be faulty and is switched off again. */
#define CONFIG_RAIL_FAULT_READING 465u
/* 0.3 V: the rail has decayed. */
#define CONFIG_RAIL_OFF_READING 47u
#define CONFIG_RAIL_UP_TIMEOUT_MS 300u
#define CONFIG_RAIL_OFF_TIMEOUT_MS 3000u
/* After the rail is up, the driver boards are polled until all answer. Their firmware waits 200 ms at start. */
#define CONFIG_BOOT_POLL_MS 20u
#define CONFIG_BOOT_TIMEOUT_MS 600u
/* Time between writing all zeros and releasing the bus at switch-off. */
#define CONFIG_BLANK_MS 20u

/* ---- I2C bus ---- */
/* Set to 100000UL to run the bus in standard mode. */
#define CONFIG_BUS_HZ 400000UL
/* Assumed rise time of SDA and SCL, used only to set the baud rate. Not measured. */
#define CONFIG_BUS_RISE_NS 200UL
/*
 * Longest wait for one bus event, including clock stretching by a driver board: the number of polls, each with a
 * 1 us delay. With the loop's own instructions this is estimated at about 4 ms.
 */
#define CONFIG_BUS_TIMEOUT_US 2000u

/* ---- Debug UART on TP2 ---- */
#define CONFIG_DEBUG_UART_ENABLE 1
#define CONFIG_DEBUG_BAUD 115200UL

#endif /* CONFIG_H */
