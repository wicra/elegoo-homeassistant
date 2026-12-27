"""
A G-code that another app sends to Home Assistant in pieces.

The file selector of Home Assistant takes 100 MB at once, and so does the tunnel
that many use from outside; on a phone, a cut near the end loses all of it. So an
app may announce a file on the websocket ("elegoo_printer/upload"), then post it
gzipped, piece after piece. What it gets is the ``file`` of ``upload_gcode``.
"""

from __future__ import annotations

import asyncio
import contextlib
import gzip
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, BinaryIO

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import callback

from .const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Iterator

    from homeassistant.core import HomeAssistant

UPLOAD_URL = "/api/elegoo_printer/upload/{upload_id}"
# More than the storage of a printer holds
LARGEST = 4 << 30
# One that nobody ends is dropped when the next one comes
KEPT_SECONDS = 3600
_KEY = f"{DOMAIN}_pieces"
_PREFIX = "pieces-"
# What gzip may add to something that does not shrink
_MARGIN = 1 << 20


@dataclass
class _Upload:
    name: str
    size: int
    path: Path
    got: int = 0
    touched: float = field(default_factory=time.monotonic)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class Pieces:
    """The files that are on their way."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Keep them for one Home Assistant."""
        self._hass = hass
        self._uploads: dict[str, _Upload] = {}

    async def begin(self, name: str, size: int) -> str:
        """Announce a file, and return the id to send it under."""
        await self._drop_old()

        def make() -> Path:
            with tempfile.NamedTemporaryFile(
                prefix="elegoo-pieces-", suffix=".gz", delete=False
            ) as file:
                return Path(file.name)

        path = await self._hass.async_add_executor_job(make)
        upload_id = f"{_PREFIX}{uuid.uuid4().hex}"
        self._uploads[upload_id] = _Upload(name, size, path)
        return upload_id

    async def add(self, upload_id: str, at: int, piece: bytes) -> HTTPStatus:
        """Add a piece that starts at this byte of the gzipped file."""
        upload = self._uploads.get(upload_id)
        if upload is None:
            return HTTPStatus.NOT_FOUND
        async with upload.lock:
            upload.touched = time.monotonic()
            if at + len(piece) <= upload.got:
                # Its answer was lost, and it came again
                return HTTPStatus.OK
            if at != upload.got:
                return HTTPStatus.CONFLICT
            if upload.got + len(piece) > upload.size + _MARGIN:
                return HTTPStatus.REQUEST_ENTITY_TOO_LARGE

            def write() -> None:
                # Over what a failed write may have left behind
                with upload.path.open("r+b") as file:
                    file.seek(at)
                    file.write(piece)
                    file.truncate()

            await self._hass.async_add_executor_job(write)
            upload.got += len(piece)
        return HTTPStatus.OK

    @contextlib.contextmanager
    def open(self, upload_id: str) -> Iterator[tuple[str, BinaryIO]]:
        """
        Give the name of a file and what is in it, then forget it.

        Runs in the executor. Reading it raises an ``OSError`` when it is not
        what was announced.
        """
        upload = self._uploads.pop(upload_id, None)
        if upload is None:
            msg = "File does not exist"
            raise ValueError(msg)
        try:
            with gzip.open(upload.path, "rb") as file:
                yield upload.name, _Whole(file, upload.size)
        finally:
            upload.path.unlink(missing_ok=True)

    async def _drop_old(self) -> None:
        now = time.monotonic()
        for upload_id, upload in list(self._uploads.items()):
            if now - upload.touched > KEPT_SECONDS:
                del self._uploads[upload_id]
                await self._hass.async_add_executor_job(
                    lambda path=upload.path: path.unlink(missing_ok=True)
                )


class _Whole:
    """Reads a file that must be exactly as long as was announced."""

    def __init__(self, file: BinaryIO, size: int) -> None:
        self._file = file
        self._left = size

    def read(self, size: int) -> bytes:
        try:
            chunk = self._file.read(size)
        except EOFError as err:
            raise OSError(str(err)) from err
        self._left -= len(chunk)
        if self._left < 0 or (not chunk and self._left):
            msg = "Not all of the file arrived"
            raise OSError(msg)
        return chunk


@callback
def pieces_of(hass: HomeAssistant) -> Pieces:
    """Return the files that are on their way to this Home Assistant."""
    return hass.data.setdefault(_KEY, Pieces(hass))


def is_in_pieces(file_id: str) -> bool:
    """Tell an upload of here from one of Home Assistant's file selector."""
    return file_id.startswith(_PREFIX)


class ElegooUploadView(HomeAssistantView):
    """Receive the pieces."""

    url = UPLOAD_URL
    name = "api:elegoo_printer:upload"

    def __init__(self, hass: HomeAssistant) -> None:
        """Receive them for one Home Assistant."""
        self._hass = hass

    async def post(self, request: web.Request, upload_id: str) -> web.Response:
        """Take one piece."""
        try:
            at = int(request.query["at"])
        except (KeyError, ValueError):
            return web.Response(status=HTTPStatus.BAD_REQUEST)
        piece = await request.read()
        if at < 0 or not piece:
            return web.Response(status=HTTPStatus.BAD_REQUEST)
        return web.Response(
            status=await pieces_of(self._hass).add(upload_id, at, piece)
        )
