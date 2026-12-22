"""The flash image of the driver board, as stored on the Pico by tools/deploy.py."""

import binascii

FILE_NAME = "driver_image.bin"
"""Name of the image file on the Pico."""
MAX_SIZE = 48 * 1024
"""Flash size of the ATmega4808."""


class ImageError(Exception):
    """The image file cannot be used."""


class Image:
    """The bytes to be programmed, with their CRC32."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        """Flash contents from address 0."""
        self.crc32 = binascii.crc32(data) & 0xFFFFFFFF
        """CRC32 of the data, also printed by the deploy script."""


def load(path: str = FILE_NAME) -> Image:
    """Read and validate the image file."""
    try:
        with open(path, "rb") as image_file:
            data = image_file.read()
    except OSError:
        raise ImageError("{} is missing: run tools/deploy.py".format(path))
    if not data:
        raise ImageError("{} is empty: run tools/deploy.py".format(path))
    if len(data) > MAX_SIZE:
        raise ImageError("{} is larger than the {} byte flash".format(path, MAX_SIZE))
    return Image(data)
