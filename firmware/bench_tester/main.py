"""Entry point of the bench tester: build the hardware objects and run the program."""

from tester_firmware import app, hardware, lcd, touch


def main() -> None:
    """Run until interrupted; the boards are switched off on the way out."""
    app.App(lcd.Lcd(), touch.Touch(), hardware.open_tray_bus(), hardware.Clock()).run()


if __name__ == "__main__":
    main()
