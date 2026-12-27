"""
The videos of a Centauri Carbon 2, brought over to be watched.

The printer sends a whole file or nothing, and a player on a phone asks for
pieces of it: a video is copied here on first use, and served from the copy.
Copies are kept in .cache, which is left out of backups, the latest MAX_COPIES only;
the originals stay on the printer.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

import httpx
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.httpx_client import get_async_client

from .cc2.client import ElegooCC2Client
from .cc2.const import CC2_MQTT_DEFAULT_PASSWORD
from .cc2.history import CC2Timelapse
from .const import DOMAIN
from .gcode.download import CC2_HTTP_PORT, DOWNLOAD_TIMEOUT, DOWNLOAD_TOTAL_SECONDS
from .sdcp.exceptions import PRINT_TRANSPORT_ERRORS

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

VIEW_URL = "/api/elegoo_printer/timelapse/{entry_id}/{task_id}"
MAX_COPIES = 20
_WRITE_SIZE = 1024 * 1024
# One at a time: the printer is a small computer, and may be printing.
_LOCK = asyncio.Lock()


class TimelapseError(HomeAssistantError):
    """A video cannot be watched; the message says why."""


def cc2_client(hass: HomeAssistant, entry_id: str) -> ElegooCC2Client:
    """Return the client of a loaded Centauri Carbon 2."""
    entry = hass.config_entries.async_get_entry(entry_id)
    if (
        entry is None
        or entry.domain != DOMAIN
        or entry.state is not ConfigEntryState.LOADED
        or not isinstance(entry.runtime_data.api.client, ElegooCC2Client)
    ):
        msg = "This Centauri Carbon 2 is not available"
        raise TimelapseError(msg)
    return entry.runtime_data.api.client


async def async_get_video(hass: HomeAssistant, entry_id: str, task_id: str) -> Path:
    """Return the copy of the video of a print, made now if need be."""
    client = cc2_client(hass, entry_id)
    # Not a name the printer chose: this one cannot lead out of the folder.
    name = hashlib.sha256(f"{entry_id}/{task_id}".encode()).hexdigest()[:32]
    path = Path(hass.config.path(".cache", DOMAIN, f"{name}.mp4"))
    async with _LOCK:
        if await hass.async_add_executor_job(path.is_file):
            return path
        try:
            tasks = await client.get_print_tasks()
        except PRINT_TRANSPORT_ERRORS as err:
            msg = "The printer does not answer"
            raise TimelapseError(msg) from err
        task = next((task for task in tasks if task.task_id == task_id), None)
        if task is None or task.timelapse is not CC2Timelapse.READY:
            msg = "The printer has no video of this print"
            raise TimelapseError(msg)
        part = path.with_suffix(".part")
        await hass.async_add_executor_job(
            lambda: path.parent.mkdir(parents=True, exist_ok=True)
        )
        try:
            async with asyncio.timeout(DOWNLOAD_TOTAL_SECONDS):
                await _copy(hass, client, task.timelapse_url, part)
        # Never the error itself: the address holds the access code.
        except (TimeoutError, httpx.HTTPError):
            msg = (
                "The printer did not send the video. It may have been deleted on "
                "its screen, or the printer is busy: try again once it is at rest"
            )
            raise TimelapseError(msg) from None
        else:
            await hass.async_add_executor_job(_keep, part, path)
        finally:
            await hass.async_add_executor_job(lambda: part.unlink(missing_ok=True))
    return path


async def _copy(
    hass: HomeAssistant, client: ElegooCC2Client, file_name: str, part: Path
) -> None:
    token = client.access_code or CC2_MQTT_DEFAULT_PASSWORD
    url = (
        f"http://{client.printer.ip_address}:{CC2_HTTP_PORT}/download"
        f"?X-Token={quote(token, safe='')}&file_name={quote(file_name, safe='')}"
    )
    file = await hass.async_add_executor_job(part.open, "wb")
    try:
        async with get_async_client(hass).stream(
            "GET", url, timeout=DOWNLOAD_TIMEOUT
        ) as response:
            start = b""
            async for piece in response.aiter_bytes(_WRITE_SIZE):
                if not start:
                    start = piece[:8]
                    # An MP4 names its type first; anything else is an error page.
                    if response.status_code != HTTPStatus.OK or start[4:] != b"ftyp":
                        break
                await hass.async_add_executor_job(file.write, piece)
            else:
                if start:
                    return
        msg = "The printer sent something that is not a video"
        raise TimelapseError(msg)
    finally:
        await hass.async_add_executor_job(file.close)


def _keep(part: Path, path: Path) -> None:
    """Finish a copy, and drop the oldest ones."""
    part.replace(path)
    copies = sorted(path.parent.glob("*.mp4"), key=lambda p: p.stat().st_mtime)
    for old in copies[:-MAX_COPIES]:
        with contextlib.suppress(OSError):
            old.unlink()


class ElegooTimelapseView(HomeAssistantView):
    """Serve a video to someone signed in to Home Assistant."""

    url = VIEW_URL
    name = "api:elegoo_printer:timelapse"

    def __init__(self, hass: HomeAssistant) -> None:
        """Serve the videos of this Home Assistant's printers."""
        self._hass = hass

    async def get(
        self,
        request: web.Request,  # noqa: ARG002
        entry_id: str,
        task_id: str,
    ) -> web.StreamResponse:
        """Return the video, in pieces when asked for them."""
        try:
            path = await async_get_video(self._hass, entry_id, task_id)
        except TimelapseError as err:
            return web.Response(status=HTTPStatus.NOT_FOUND, text=str(err))
        return web.FileResponse(path, headers={"Content-Type": "video/mp4"})
