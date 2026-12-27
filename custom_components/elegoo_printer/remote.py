"""
The remote control: a page of Home Assistant that stands in for the screen.

Its code is in frontend/remote.js. It works with the entities and actions of
this integration, and asks here which entity is which: their names depend on
the language and on the user.
"""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from aiohttp import web
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.components.http.auth import async_sign_path
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from .cc2.client import ElegooCC2Client
from .const import CONF_ID, DOMAIN
from .gcode.previews import LINES, PICTURE, PreviewStore
from .pieces import LARGEST, ElegooUploadView, pieces_of
from .sdcp.exceptions import PRINT_TRANSPORT_ERRORS

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .sdcp.models.file_info import PrinterFile

PAGE = "elegoo-remote"
_FOLDER = Path(__file__).parent / "frontend"
_ADDRESS = "/elegoo_printer/frontend"
VIEW_URL = "/api/elegoo_printer/preview/{entry_id}/{name}"
# Long enough for a page that stays open; it asks again after that
_SIGNED_FOR = timedelta(hours=12)
# What the page shows of the past
_PRINTS_SHOWN = 100
_REGISTERED = f"{DOMAIN}_remote"
# For the apps that use this too: what they may ask beyond the first version
_OFFERS = ["files", "upload", "timelapse"]
# The sidebar takes one title for everyone: the language of Home Assistant.
_TITLES = {"fr": "Imprimante 3D", "de": "3D-Drucker", "es": "Impresora 3D"}


async def async_show_remote(hass: HomeAssistant) -> None:
    """Add the page to the sidebar, unless it is there already."""
    if not hass.data.get(_REGISTERED):
        hass.data[_REGISTERED] = True
        await hass.http.async_register_static_paths(
            [StaticPathConfig(_ADDRESS, str(_FOLDER), cache_headers=False)]
        )
        hass.http.register_view(ElegooPreviewView(hass))
        hass.http.register_view(ElegooUploadView(hass))
        websocket_api.async_register_command(hass, _ws_remote)
        websocket_api.async_register_command(hass, _ws_file)
        websocket_api.async_register_command(hass, _ws_files)
        websocket_api.async_register_command(hass, _ws_upload)
        websocket_api.async_register_command(hass, _ws_preview)
        websocket_api.async_register_command(hass, _ws_prints)
    if PAGE in hass.data.get(frontend.DATA_PANELS, {}):
        return
    # Named after what it holds: a browser never shows the page of another version
    version = await hass.async_add_executor_job(_version)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PAGE,
        webcomponent_name=PAGE,
        sidebar_title=_TITLES.get(hass.config.language, "3D printer"),
        sidebar_icon="mdi:printer-3d",
        module_url=f"{_ADDRESS}/remote.js?v={version}",
    )


def _version() -> str:
    """Name what the page is made of; it hands the name on to its other parts."""
    parts = sorted(_FOLDER.glob("*.js"))
    return sha256(b"".join(part.read_bytes() for part in parts)).hexdigest()[:8]


@callback
def async_hide_remote(hass: HomeAssistant) -> None:
    """Take the page out of the sidebar."""
    if PAGE in hass.data.get(frontend.DATA_PANELS, {}):
        frontend.async_remove_panel(hass, PAGE)


@callback
@websocket_api.websocket_command({vol.Required("type"): "elegoo_printer/remote"})
def _ws_remote(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Say which printers there are, and which entity is which."""
    registry = er.async_get(hass)
    printers = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        if _client(entry) is None:
            continue
        # The page asks again as long as it is open: show it what happens now
        entry.runtime_data.coordinator.async_watch()
        prefix = f"{entry.data[CONF_ID]}_"
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        printers.append(
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "entities": {
                    entity.unique_id.removeprefix(prefix): entity.entity_id
                    for entity in entities
                    if entity.disabled_by is None
                },
            }
        )
    connection.send_result(msg["id"], {"printers": printers, "offers": _OFFERS})


@callback
@websocket_api.websocket_command(
    {
        vol.Required("type"): "elegoo_printer/file",
        vol.Required("entry_id"): str,
        vol.Required("filename"): str,
    }
)
def _ws_file(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Say what a file on the printer is made of, before it is printed."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    client = _client(entry)
    file = client.printer_data.file_list.get(msg["filename"]) if client else None
    if entry is None or file is None:
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "This file is not on the printer"
        )
        return
    connection.send_result(msg["id"], _about(file, _copy(entry, file.name)))


def _about(file: PrinterFile, copy: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "filaments": file.filaments,
        "grams": file.filament_used,
        "seconds": file.print_time,
        "layers": file.layers,
        # of each filament, in the order of the tools
        "weights": (copy or {}).get("grams", []),
    }


@websocket_api.websocket_command(
    {vol.Required("type"): "elegoo_printer/files", vol.Required("entry_id"): str}
)
@websocket_api.async_response
async def _ws_files(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List the files on the printer with what is known of them, the latest first."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    client = _client(entry)
    if entry is None or client is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No such printer")
        return
    # Without an answer, those it had a moment ago
    with contextlib.suppress(*PRINT_TRANSPORT_ERRORS):
        await client.get_file_list()
    never = datetime.min.replace(tzinfo=UTC)
    files = sorted(
        client.printer_data.file_list.values(),
        key=lambda file: file.created or never,
        reverse=True,
    )
    listed = []
    for file in files:
        copy = _copy(entry, file.name)
        listed.append(
            {
                "name": file.name,
                "size": file.size,
                **_about(file, copy),
                "picture": _signed(hass, entry.entry_id, copy["key"], PICTURE)
                if copy and copy["picture"]
                else None,
            }
        )
    connection.send_result(msg["id"], {"files": listed})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "elegoo_printer/upload",
        vol.Required("entry_id"): str,
        vol.Required("filename"): vol.All(str, vol.Match(r"(?i)^[^/\\]+\.gcode$")),
        vol.Required("size"): vol.All(int, vol.Range(min=1, max=LARGEST)),
    }
)
@websocket_api.async_response
async def _ws_upload(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Announce a file that comes in pieces, see pieces.py."""
    if _client(hass.config_entries.async_get_entry(msg["entry_id"])) is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No such printer")
        return
    upload_id = await pieces_of(hass).begin(msg["filename"], msg["size"])
    connection.send_result(msg["id"], {"id": upload_id})


def _copy(entry: ConfigEntry, filename: str) -> dict[str, Any] | None:
    """Return the light copy of a file that is on the printer, or was."""
    previews: PreviewStore | None = entry.runtime_data.previews
    if previews is None:
        return None
    file = entry.runtime_data.api.client.printer_data.file_list.get(filename)
    return previews.find(filename, file.size if file else None)


def _signed(hass: HomeAssistant, entry_id: str, key: str, suffix: str) -> str:
    """Return the address of a part of a copy, for whoever is asking."""
    address = VIEW_URL.format(entry_id=entry_id, name=f"{key}{suffix}")
    return async_sign_path(hass, address, _SIGNED_FOR)


@callback
@websocket_api.websocket_command(
    {
        vol.Required("type"): "elegoo_printer/preview",
        vol.Required("entry_id"): str,
        vol.Optional("filename"): str,
    }
)
def _ws_preview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Say where to find the light copy of a file, by default the one printed."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    client = _client(entry)
    if entry is None or client is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No such printer")
        return
    print_log, previews = entry.runtime_data.print_log, entry.runtime_data.previews
    filename = msg.get("filename") or client.printer_data.status.print_info.filename
    if not filename and print_log and print_log.prints:
        filename = f"{print_log.prints[0]['name']}.gcode"
    copy = _copy(entry, filename) if filename else None
    file = client.printer_data.file_list.get(filename)
    if copy is None and file and previews and client.is_idle:
        previews.read_ahead([file], lambda: client.is_idle)
    connection.send_result(
        msg["id"],
        {
            "filename": filename or None,
            "reading": bool(previews and filename and previews.reading == filename),
            "lines": _signed(hass, entry.entry_id, copy["key"], LINES)
            if copy
            else None,
            "colors": print_log.colors_of(client, filename)
            if print_log and filename
            else {},
        },
    )


@callback
@websocket_api.websocket_command(
    {
        vol.Required("type"): "elegoo_printer/prints",
        vol.Required("entry_id"): str,
    }
)
def _ws_prints(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return the past prints: what became of them, and what they used."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    client = _client(entry)
    if entry is None or client is None or entry.runtime_data.print_log is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No such printer")
        return
    videos = {
        task.task_id: task.timelapse.value for task in client.printer_data.print_tasks
    }
    prints = []
    for one in entry.runtime_data.print_log.prints[:_PRINTS_SHOWN]:
        copy = _copy(entry, one.get("file") or f"{one['name']}.gcode")
        prints.append(
            {
                **one,
                "timelapse": videos.get(one["task_id"], "none"),
                "drawn": copy is not None,
                "picture": _signed(hass, entry.entry_id, copy["key"], PICTURE)
                if copy and copy["picture"]
                else None,
            }
        )
    connection.send_result(msg["id"], {"prints": prints})


class ElegooPreviewView(HomeAssistantView):
    """Serve the light copy of a file, or its picture."""

    url = VIEW_URL
    name = "api:elegoo_printer:preview"

    def __init__(self, hass: HomeAssistant) -> None:
        """Serve the copies of this Home Assistant's printers."""
        self._hass = hass

    async def get(
        self,
        request: web.Request,  # noqa: ARG002
        entry_id: str,
        name: str,
    ) -> web.StreamResponse:
        """Return the file."""
        entry = self._hass.config_entries.async_get_entry(entry_id)
        key, dot, suffix = name.partition(".")
        previews = entry.runtime_data.previews if entry and _client(entry) else None
        path = None
        if previews is not None and dot + suffix in (LINES, PICTURE):
            path = previews.path(key, dot + suffix)
        if path is None or not await self._hass.async_add_executor_job(path.is_file):
            return web.Response(status=HTTPStatus.NOT_FOUND)
        # A copy never changes: another file has another name.
        headers = {"Cache-Control": "private, max-age=31536000, immutable"}
        if path.suffix == PICTURE:
            headers["Content-Type"] = "image/png"
        else:
            headers["Content-Type"] = "application/octet-stream"
            headers["Content-Encoding"] = "gzip"
        return web.FileResponse(path, headers=headers)


def _client(entry: ConfigEntry | None) -> ElegooCC2Client | None:
    """Return the printer behind an entry, if this page is for it."""
    if (
        entry is None
        or entry.domain != DOMAIN
        or entry.state is not ConfigEntryState.LOADED
    ):
        return None
    client = entry.runtime_data.api.client
    return client if isinstance(client, ElegooCC2Client) else None
