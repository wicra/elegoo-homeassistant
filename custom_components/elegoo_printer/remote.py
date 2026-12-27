"""
The remote control: a page of Home Assistant that stands in for the screen.

Its code is in frontend/remote.js. It works with the entities and actions of
this integration, and asks here which entity is which: their names depend on
the language and on the user.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import async_get_integration

from .cc2.client import ElegooCC2Client
from .const import CONF_ID, DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

PAGE = "elegoo-remote"
_SCRIPT = "/elegoo_printer/remote.js"
_REGISTERED = f"{DOMAIN}_remote"
# The sidebar takes one title for everyone: the language of Home Assistant.
_TITLES = {"fr": "Imprimante 3D", "de": "3D-Drucker", "es": "Impresora 3D"}


async def async_show_remote(hass: HomeAssistant) -> None:
    """Add the page to the sidebar, unless it is there already."""
    if not hass.data.get(_REGISTERED):
        hass.data[_REGISTERED] = True
        script = Path(__file__).parent / "frontend" / "remote.js"
        await hass.http.async_register_static_paths(
            [StaticPathConfig(_SCRIPT, str(script), cache_headers=False)]
        )
        websocket_api.async_register_command(hass, _ws_remote)
    if PAGE in hass.data.get(frontend.DATA_PANELS, {}):
        return
    version = (await async_get_integration(hass, DOMAIN)).version
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PAGE,
        webcomponent_name=PAGE,
        sidebar_title=_TITLES.get(hass.config.language, "3D printer"),
        sidebar_icon="mdi:printer-3d-nozzle",
        module_url=f"{_SCRIPT}?v={version}",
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
        if entry.state is not ConfigEntryState.LOADED or not isinstance(
            entry.runtime_data.api.client, ElegooCC2Client
        ):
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
