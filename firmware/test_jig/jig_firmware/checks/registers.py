"""The I2C address jumpers and the register map."""

from jig_firmware import driver_client, limits

TYPE_CHECKING = False
if TYPE_CHECKING:
    import collections.abc

    from jig_firmware import interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

_ADDRESS_LINES = ("ADDR0", "ADDR1", "ADDR2")
_SINGLE_REGISTER = 10
_SINGLE_VALUE = 0xC3
_LAST_VALUE = 0x5A
_PAST_END = 0xFF
_STEP = 11
# Reversing the order of the bytes or of the bits in a byte gives a different set of slots.
_MASK = bytes((0x01, 0x03, 0x07))
_MASK_ON = 0xFF
_FILL_VALUE = 0x3C


def check_address(jig: "interfaces.Jig", report: "report_module.Report") -> "driver_client.DriverClient | None":
    """Compare the jumpers with the address that answers; returns a client, or None when nothing answers."""
    report.heading("I2C address")
    expected = driver_client.BASE_ADDRESS
    for bit, name in enumerate(_ADDRESS_LINES):
        level = jig.read_voltage(name)
        closed = level < limits.JUMPER_CLOSED_MAX_V
        valid = closed or level > limits.JUMPER_OPEN_MIN_V
        state = "closed" if closed else "open" if valid else "neither open nor closed"
        report.check(name + " jumper line", valid, "{:.2f} V ({})".format(level, state))
        if closed:
            expected += 1 << bit

    bus = jig.open_i2c()
    found = driver_client.probe(bus)
    answered = " ".join("0x{:02X}".format(address) for address in found) or "none"
    report.check("I2C address 0x{:02X}".format(expected), found == [expected], "answering: " + answered)
    if not found:
        return None
    return driver_client.DriverClient(bus, expected if expected in found else found[0])


def check_registers(report: "report_module.Report", client: "driver_client.DriverClient") -> None:
    """Exercise the 24 registers, the pointer rules, the commands and the second address; leaves every register at 0."""
    report.heading("Registers")
    _guarded(report, "Registers are 0 after start", _read_zero, client)
    indexed = bytes((index * _STEP) & 0xFF for index in range(driver_client.REGISTER_COUNT))
    _guarded(report, "Pattern index * 11", _write_and_read, client, indexed)
    _guarded(report, "Complement pattern", _write_and_read, client, bytes(value ^ 0xFF for value in indexed))
    alternating = bytes((0x55, 0xAA)) * (driver_client.REGISTER_COUNT // 2)
    _guarded(report, "Pattern 55 AA", _write_and_read, client, alternating)
    _guarded(report, "Single register write", _single_write, client)
    _guarded(report, "Pointer 24 is refused", _pointer_past_end, client)
    _guarded(report, "Read past the last register", _read_past_end, client)
    _guarded(report, "Mask command", _mask_command, client)
    _guarded(report, "Fill command", _fill_command, client)
    _guarded(report, "All-boards address", _all_boards_write, client, indexed)
    _guarded(report, "Registers cleared to 0", _write_and_read, client, bytes(driver_client.REGISTER_COUNT))


###### PRIVATE #######

def _guarded(report: "report_module.Report", name: str, test: "collections.abc.Callable[..., str]",
             *arguments: object) -> None:
    """Run one register test, which returns "" when passed; an I2C error fails it."""
    try:
        problem = test(*arguments)
    except OSError as error:
        problem = "I2C error: {}".format(error)
    report.check(name, not problem, problem)


def _difference(actual: bytes, wanted: bytes) -> str:
    for index, value in enumerate(wanted):
        if index >= len(actual) or actual[index] != value:
            shown = "{:02X}".format(actual[index]) if index < len(actual) else "nothing"
            return "register {} reads {}, expected {:02X}".format(index, shown, value)
    return ""


def _read_zero(client: "driver_client.DriverClient") -> str:
    return _difference(client.read_all(), bytes(driver_client.REGISTER_COUNT))


def _write_and_read(client: "driver_client.DriverClient", values: bytes) -> str:
    client.write(0, values)
    return _difference(client.read_all(), values)


def _single_write(client: "driver_client.DriverClient") -> str:
    before = client.read_all()
    client.write(_SINGLE_REGISTER, bytes((_SINGLE_VALUE,)))
    wanted = bytearray(before)
    wanted[_SINGLE_REGISTER] = _SINGLE_VALUE
    return _difference(client.read_all(), bytes(wanted))


def _pointer_past_end(client: "driver_client.DriverClient") -> str:
    return "" if client.pointer_is_refused(driver_client.REGISTER_COUNT) else "it was acknowledged"


def _read_past_end(client: "driver_client.DriverClient") -> str:
    last = driver_client.REGISTER_COUNT - 1
    client.write(last, bytes((_LAST_VALUE,)))
    data = client.read(last, 3)
    if data == bytes((_LAST_VALUE, _PAST_END, _PAST_END)):
        return ""
    return "read " + " ".join("{:02X}".format(value) for value in data)


def _mask_command(client: "driver_client.DriverClient") -> str:
    client.send_mask(_MASK)
    bits = int.from_bytes(_MASK, "little")
    wanted = bytes(_MASK_ON if bits >> slot & 1 else 0 for slot in range(driver_client.REGISTER_COUNT))
    return _difference(client.read_all(), wanted)


def _fill_command(client: "driver_client.DriverClient") -> str:
    client.send_fill_command(_FILL_VALUE)
    return _difference(client.read_all(), bytes((_FILL_VALUE,)) * driver_client.REGISTER_COUNT)


def _all_boards_write(client: "driver_client.DriverClient", values: bytes) -> str:
    client.all_boards().write(0, values)
    return _difference(client.read_all(), values)
