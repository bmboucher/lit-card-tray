"""GPIO numbers, multiplexer channels and divider ratios of the jig, as in pcb/test_jig/jig_pinout.md."""

UPDI_TX = 0
"""UART0 transmit, to the UPDI line through 1 kohm."""
UPDI_RX = 1
"""UART0 receive, from the UPDI line through 1 kohm."""
PF3 = 2
"""Frame signal of the driver board; also the first pin of the sampled group GP2 to GP17."""
PF4 = 3
"""Interrupt timing signal of the driver board."""
SDA = 4
"""I2C data of the driver board."""
SCL = 5
"""I2C clock of the driver board."""
MONITOR_FIRST = 6
"""First of the eight output monitor pins, in the order of LINE_NAMES."""
BIAS = 14
"""Other end of the 10 kohm resistors on the eight outputs."""
NFAULT = 15
"""nFAULT of the drivers, through 1 kohm."""
PWR_EN = 16
"""High switches the supply of the driver board on."""
MUX_SELECT = (17, 18, 19)
"""Multiplexer select lines S0, S1, S2 (shared by both multiplexers)."""
START = 20
"""Start button, closes to ground."""
LED_PASS = 21
"""Green LED."""
LED_FAIL = 22
"""Red LED."""
ADC_MUX_A = 26
"""Common pin of multiplexer A."""
ADC_MUX_B = 27
"""Common pin of multiplexer B."""
ADC_VBUS = 28
"""VBUS of the driver board, halved."""

LINE_NAMES = ("L0", "P0", "L1", "P1", "L2", "P2", "L3", "P3")
"""The eight driver outputs in the order of the monitor pins GP6 to GP13."""

SAMPLE_BIT_PF3 = PF3 - PF3
"""Bit of PF3 in one sample of GP2 to GP17."""
SAMPLE_BIT_PF4 = PF4 - PF3
"""Bit of PF4 in one sample."""
SAMPLE_BIT_FIRST_LINE = MONITOR_FIRST - PF3
"""Bit of the first output line (L0) in one sample."""

VBUS_SIGNAL = "VBUS"
"""Name of the signal on its own ADC pin."""
VBUS_RATIO = 0.5
"""Voltage at the VBUS ADC pin divided by VBUS."""

BUTTON = NFAULT
"""Controller board: GPIO that presses the button, open drain."""
CHARGER = PF3
"""
Controller board: GPIO that drives the charger sense input. On a driver board this is an output of the board, so it is
driven only on a board identified as a controller.
"""
DEBUG_RX = PF4
"""Controller board: GPIO that receives its debug serial output."""
CONTROLLER_RAIL = "VM"
"""Controller board: the switched rail, on the signal the driver board calls VM."""
CONTROLLER_SW_EN = "NSLEEP"
"""Controller board: the rail switch enable, on the signal the driver board calls NSLEEP."""
CONTROLLER_VIN_LDO = "VCP_U4"
"""Controller board: the regulator input, on the signal the driver board calls VCP_U4."""
CONTROLLER_LIGHT = "VINT_U3"
"""Controller board: the light sensor line, on the signal the driver board calls VINT_U3."""
MUX_A_SIGNALS = ("V_SW", "3V3", "VM", "STATUS", "NSLEEP", "ADDR0", "ADDR1", "ADDR2")
"""Signals of multiplexer A by channel number."""
MUX_A_RATIOS = (0.5, 0.5, 0.5, 1.0, 1.0, 1.0, 1.0, 1.0)
"""Pin voltage divided by measured voltage, by channel number of multiplexer A."""
MUX_B_SIGNALS = ("VINT_U4", "VCP_U4", "VINT_U5", "VCP_U5", "VINT_U3", "VCP_U3", "VINT_U2", "VCP_U2")
"""Signals of multiplexer B by channel number."""
MUX_B_RATIOS = (100 / 490,) * 8
"""390 kohm over 100 kohm on every channel of multiplexer B."""
DRIVER_NAMES = ("U2", "U3", "U4", "U5")
"""The four motor drivers of the driver board."""

SHUNT_OHM = 22.0
"""R20, between V_SW and VBUS; the supply current is the voltage across it divided by this."""
