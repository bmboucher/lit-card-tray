"""Data shapes of the PC tools: command line options, file locations and the JSON documents of the jig."""

import enum
import pathlib

import pydantic


class ExitCode(enum.IntEnum):
    """Exit codes of jig.py."""

    OK = 0
    CHECKS_FAILED = 1
    USAGE = 2
    NO_RUN = 3
    RUN_IN_PROGRESS = 4
    UNREACHABLE = 5
    NO_KEY = 6
    KEY_REFUSED = 7
    REFUSED = 8
    RUN_LOST = 9
    ROLLED_BACK = 10
    BAD_IMAGE = 11
    UNEXPECTED = 12


class KeyAction(enum.StrEnum):
    """What happened to the key file."""

    CREATED = "created"
    KEPT = "kept"
    ROTATED = "rotated"


class Layout(pydantic.BaseModel):
    """Where the files of a jig folder are, in the repository or in an extracted release."""

    jig_dir: pathlib.Path

    @property
    def package_dir(self) -> pathlib.Path:
        """The program package."""
        return self.jig_dir / "jig_firmware"

    @property
    def tools_dir(self) -> pathlib.Path:
        """The PC tools."""
        return self.jig_dir / "tools"

    @property
    def local_dir(self) -> pathlib.Path:
        """The private folder."""
        return self.jig_dir / "local"

    @property
    def key_file(self) -> pathlib.Path:
        """The HMAC key."""
        return self.local_dir / "jig_key.txt"

    @property
    def host_file(self) -> pathlib.Path:
        """The optional host name."""
        return self.local_dir / "jig_host.txt"

    @property
    def wifi_config(self) -> pathlib.Path:
        """The WiFi credentials."""
        return self.package_dir / "wifi_config.py"

    @property
    def build_dir(self) -> pathlib.Path:
        """The staging folder of a USB deploy."""
        return self.jig_dir / "build"

    def build_script(self, board: str) -> pathlib.Path:
        """Build script of a board's firmware; absent in a release."""
        return self._firmware_dir(board) / "tools" / "build.py"

    def hex_file(self, board: str) -> pathlib.Path:
        """Output of the build script."""
        name = "driver_board_firmware.hex" if board == "driver" else "controller_firmware.hex"
        return self._firmware_dir(board) / "build" / name

    def prebuilt_image(self, board: str) -> pathlib.Path:
        """The image that a release ships."""
        return self.jig_dir / "images" / f"{board}.bin"

    def _firmware_dir(self, board: str) -> pathlib.Path:
        return self.jig_dir.parent if board == "driver" else self.jig_dir.parent / "controller"


class DeployOptions(pydantic.BaseModel):
    """Command line options of deploy.py."""

    port: str | None = None
    dry_run: bool = False
    no_wifi: bool = False
    keep_images: bool = False
    rotate_key: bool = False
    board: str | None = None
    release_dir: pathlib.Path | None = None


class JigOptions(pydantic.BaseModel):
    """Command line options of jig.py."""

    command: str = "report"
    host: str | None = None
    json_output: bool = False
    save: pathlib.Path | None = None
    wait: bool = False
    no_wait: bool = False
    kind: str | None = None
    file: pathlib.Path | None = None
    action: str = "both"
    dry_run: bool = False


#### Documents of the jig. Unknown keys are ignored. ####

class ProgramInfo(pydantic.BaseModel):
    """The program the jig runs."""

    id: str = ""
    project: str = ""
    slot: str = ""
    pending: bool = False
    boot_stage: int = 0


class ImageInfo(pydantic.BaseModel):
    """An AVR image stored on the jig."""

    size: int
    crc32: int | str
    sha256: str


class WifiInfo(pydantic.BaseModel):
    """The network connection of the jig."""

    address: str | None = None
    rssi: int | None = None
    reconnects: int | None = None


class MemoryInfo(pydantic.BaseModel):
    """Heap of the Pico."""

    free: int | None = None
    allocated: int | None = None


class RunStatus(pydantic.BaseModel):
    """The last or current run."""

    number: int | None = None
    state: str = "none"
    board: str | None = None
    action: str | None = None
    result: str | None = None
    step: str | None = None
    age_s: float | None = None

    @property
    def in_progress(self) -> bool:
        """True while a run is queued or running."""
        return self.state in ("queued", "running")


class Status(pydantic.BaseModel):
    """``GET /status``."""

    boot: int | str
    run: RunStatus = pydantic.Field(default_factory=RunStatus)
    program: ProgramInfo = pydantic.Field(default_factory=ProgramInfo)
    micropython: str = ""
    uptime_s: float = 0
    restart: str | None = None
    wifi: WifiInfo = pydantic.Field(default_factory=WifiInfo)
    board: str | None = None
    images: dict[str, ImageInfo | None] = pydantic.Field(default_factory=dict[str, ImageInfo | None])
    memory: MemoryInfo = pydantic.Field(default_factory=MemoryInfo)
    flash_writes: int | None = None
    last_error: str | None = None


class ReportDocument(pydantic.BaseModel):
    """The head of ``GET /report.json``."""

    run: int
    boot: int | str
    board: str | None = None
    action: str = "both"
    state: str = "done"
    result: str | None = None
    age_s: float | None = None


class RunStarted(pydantic.BaseModel):
    """Answer of ``POST /run``."""

    run: int
    boot: int | str
    board: str | None = None
    action: str = "both"


class UploadResult(pydantic.BaseModel):
    """Answer of ``PUT /image/<board>``."""

    result: str
    size: int
    crc32: int | str
    sha256: str


class UpdateListing(pydantic.BaseModel):
    """Answer of ``GET /update``: the slot that an update writes to."""

    active: str
    inactive: str
    pending: bool = False
    id: str = ""
    files: dict[str, str | None] = pydantic.Field(default_factory=dict[str, str | None])


class Activation(pydantic.BaseModel):
    """Body of ``POST /update/activate``."""

    id: str
    files: dict[str, str]


class ActivationResult(pydantic.BaseModel):
    """Answer of ``POST /update/activate``."""

    result: str


class BoardResult(pydantic.BaseModel):
    """Answer of ``PUT /board``."""

    board: str
    changed: bool
