"""
The remote control: a page of Home Assistant that stands in for the screen.

Its code is in frontend/remote.js. It works with the entities and actions of
this integration, and asks here which entity is which: their names depend on
the language and on the user.
"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from .cc2.client import ElegooCC2Client
from .const import CONF_ID, DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

PAGE = "elegoo-remote"
_SCRIPT = "/elegoo_printer/remote.js"
_FILE = Path(__file__).parent / "frontend" / "remote.js"
_REGISTERED = f"{DOMAIN}_remote"
# The sidebar takes one title for everyone: the language of Home Assistant.
_TITLES = {"fr": "Imprimante 3D", "de": "3D-Drucker", "es": "Impresora 3D"}


async def async_show_remote(hass: HomeAssistant) -> None:
    """Add the page to the sidebar, unless it is there already."""
    if not hass.data.get(_REGISTERED):
        hass.data[_REGISTERED] = True
        await hass.http.async_register_static_paths(
            [StaticPathConfig(_SCRIPT, str(_FILE), cache_headers=False)]
        )
        websocket_api.async_register_command(hass, _ws_remote)
        websocket_api.async_register_command(hass, _ws_file)
    if PAGE in hass.data.get(frontend.DATA_PANELS, {}):
        return
    # Named after what it holds: a browser never shows the page of another version
    page = await hass.async_add_executor_job(_FILE.read_bytes)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PAGE,
        webcomponent_name=PAGE,
        sidebar_title=_TITLES.get(hass.config.language, "3D printer"),
        sidebar_icon="mdi:printer-3d",
        module_url=f"{_SCRIPT}?v={sha256(page).hexdigest()[:8]}",
    )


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
    connection.send_result(msg["id"], {"printers": printers})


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
    if file is None:
        connection.send_error(
            msg["id"], websocket_api.ERR_NOT_FOUND, "This file is not on the printer"
        )
        return
    connection.send_result(
        msg["id"],
        {
            "filaments": file.filaments,
            "grams": file.filament_used,
            "seconds": file.print_time,
            "layers": file.layers,
        },
    )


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
