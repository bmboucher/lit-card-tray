"""Programs the microcontroller of the board through UPDI and verifies the flash."""

from jig_firmware import checks, updi

TYPE_CHECKING = False
if TYPE_CHECKING:
    from jig_firmware import image as image_module, interfaces, report as report_module  # pyright: ignore[reportMissingModuleSource]

_OSCILLATOR_MHZ = {1: 16, 2: 20}
_FREQSEL_MASK = 0x03


def program(jig: "interfaces.Jig", report: "report_module.Report", image: "image_module.Image") -> None:
    """Check signature and fuses, erase, write and verify. Any failure aborts the run."""
    report.heading("Programming")
    serial = jig.open_updi_serial()
    try:
        programmer = updi.Programmer(serial, jig)
        programmer.connect()
        if programmer.enter_programming():
            report.note("The chip was locked; it was erased to unlock it.")
        _check_identity(programmer, report)
        programmer.chip_erase()
        programmer.write_flash(image.data)
        programmer.verify_flash(image.data)
        report.check("Flash written and verified", True, "{} bytes".format(len(image.data)))
        programmer.leave()
    except updi.UpdiError as error:
        report.check("Programming", False, str(error))
        raise checks.Abort("programming failed")
    finally:
        jig.close_updi_serial()


###### PRIVATE #######

def _check_identity(programmer: "updi.Programmer", report: "report_module.Report") -> None:
    signature = programmer.read_signature()
    shown = " ".join("{:02X}".format(value) for value in signature)
    if not report.check("Signature (ATmega4808)", signature == updi.SIGNATURE, shown):
        raise checks.Abort("wrong device signature; the flash was not touched")

    osccfg, append, bootend = programmer.read_fuses()
    megahertz = _OSCILLATOR_MHZ.get(osccfg & _FREQSEL_MASK)
    good = megahertz is not None and append == 0 and bootend == 0
    detail = "OSCCFG {:02X} ({} MHz), APPEND {:02X}, BOOTEND {:02X}".format(
        osccfg, megahertz if megahertz is not None else "invalid", append, bootend)
    if not report.check("Fuses", good, detail):
        raise checks.Abort("unexpected fuses; the flash was not touched")
