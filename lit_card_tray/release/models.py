"""Data models of the release packaging."""

import pathlib
import typing

import pydantic

VersionText = typing.Annotated[
    str, pydantic.Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$")
]
"""A release version: X.Y.Z with an optional -suffix."""


class ReleaseOptions(pydantic.BaseModel):
    """Command line options."""

    version: VersionText
    rebuild: bool = False


class ReleaseItem(pydantic.BaseModel):
    """One allowed file of the release."""

    source: str
    """Path relative to the project folder, with forward slashes."""
    destination: str
    """Path inside the top folder of the archive, with forward slashes."""
    generator: str | None = None
    """Command that creates the source; None for files that are written by hand."""


class PackagedFile(pydantic.BaseModel):
    """A file as it goes into the archive."""

    destination: str
    content: bytes


class ReleaseResult(pydantic.BaseModel):
    """The files written by a release build."""

    archive: pathlib.Path
    checksum: pathlib.Path
    digest: str
    """SHA-256 of the archive, hexadecimal."""
