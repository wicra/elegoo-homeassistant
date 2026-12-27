"""Tests for the Canvas settings: automatic refill and what is in a tray."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import voluptuous as vol
import yaml
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError

from custom_components.elegoo_printer import (
    SERVICE_SET_TRAY_FILAMENT_SCHEMA,
    _async_set_tray_filament,
)
from custom_components.elegoo_printer.cc2.client import ElegooCC2Client
from custom_components.elegoo_printer.cc2.const import (
    CC2_CMD_GET_CANVAS_STATUS,
    CC2_CMD_SET_AUTO_REFILL,
    CC2_CMD_SET_TRAY_FILAMENT,
)
from custom_components.elegoo_printer.cc2.filaments import CANVAS_FILAMENTS
from custom_components.elegoo_printer.const import DOMAIN
from custom_components.elegoo_printer.sdcp.exceptions import ElegooCommandRefusedError
from custom_components.elegoo_printer.sdcp.models.ams import AMSStatus
from custom_components.elegoo_printer.sdcp.models.enums import (
    PrinterType,
    ProtocolVersion,
)
from custom_components.elegoo_printer.sdcp.models.printer import Printer, PrinterData
from custom_components.elegoo_printer.switch import (
    ElegooAutoRefillSwitch,
    async_setup_entry,
)

SERVICES = Path(__file__).parent.parent / "services.yaml"


def _ams(*, auto_refill: bool = False) -> AMSStatus:
    trays = [{"tray_id": n, "status": 1} for n in range(4)]
    return AMSStatus(
        {
            "auto_refill": auto_refill,
            "canvas_list": [{"canvas_id": 0, "connected": 1, "tray_list": trays}],
        }
    )


def _client() -> ElegooCC2Client:
    printer = Printer()
    printer.printer_type = PrinterType.FDM
    client = ElegooCC2Client("192.0.2.5", "TESTSN", printer=printer)
    client.printer_data.ams_status = _ams()
    client._send_command = AsyncMock(return_value={"result": {"error_code": 0}})
    return client


def _switch(*, reported: bool = False) -> ElegooAutoRefillSwitch:
    coordinator = MagicMock()
    coordinator.generate_unique_id = lambda key: f"testsn_{key}"
    coordinator.data = PrinterData()
    coordinator.data.ams_status = _ams(auto_refill=reported)
    client = coordinator.config_entry.runtime_data.api.client
    client.set_auto_refill = AsyncMock(return_value=0)
    switch = ElegooAutoRefillSwitch(coordinator)
    switch.async_write_ha_state = MagicMock()
    return switch


def test_auto_refill_is_sent_and_read_back() -> None:
    client = _client()
    assert asyncio.run(client.set_auto_refill(enabled=True)) == 0
    assert [call.args for call in client._send_command.await_args_list] == [
        (CC2_CMD_SET_AUTO_REFILL, {"auto_refill": True}),
        (CC2_CMD_GET_CANVAS_STATUS,),
    ]


def test_switch_shows_what_was_asked_until_the_printer_agrees() -> None:
    """The printer goes on reporting the old value for about two minutes."""
    switch = _switch()
    assert switch.is_on is False
    asyncio.run(switch.async_turn_on())
    switch._client.set_auto_refill.assert_awaited_once_with(enabled=True)
    assert switch.is_on is True

    switch.coordinator.data.ams_status = _ams(auto_refill=True)
    assert switch.is_on is True
    # changed on the printer's own screen since: its word counts again
    switch.coordinator.data.ams_status = _ams(auto_refill=False)
    assert switch.is_on is False


def test_switch_gives_up_on_a_printer_that_never_agrees() -> None:
    switch = _switch(reported=True)
    with patch("custom_components.elegoo_printer.switch.time.monotonic") as clock:
        clock.return_value = 1000.0
        asyncio.run(switch.async_turn_off())
        clock.return_value = 1000.0 + switch.PENDING_FOR - 1
        assert switch.is_on is False
        clock.return_value = 1000.0 + switch.PENDING_FOR
        assert switch.is_on is True


def test_switch_reports_a_refusal() -> None:
    switch = _switch()
    switch._client.set_auto_refill.return_value = 1009
    with pytest.raises(HomeAssistantError, match="1009"):
        asyncio.run(switch.async_turn_on())
    assert switch.is_on is False


def test_switch_is_unknown_without_a_canvas_status() -> None:
    switch = _switch()
    switch.coordinator.data.ams_status = None
    assert switch.is_on is None


@pytest.mark.parametrize(
    ("protocol", "has_canvas", "expected"),
    [
        (ProtocolVersion.CC2, True, 1),
        (ProtocolVersion.CC2, False, 0),
        (ProtocolVersion.V3, True, 0),
    ],
)
def test_only_a_cc2_with_a_canvas_has_the_switch(
    protocol: ProtocolVersion, *, has_canvas: bool, expected: int
) -> None:
    entry = MagicMock()
    printer = entry.runtime_data.api.printer
    printer.protocol_version = protocol
    printer.printer_type = PrinterType.FDM
    printer.has_canvas = has_canvas
    added: list[Any] = []
    asyncio.run(async_setup_entry(MagicMock(), entry, added.extend))
    assert len(added) == expected


def test_a_tray_is_described_as_the_printer_wants_it() -> None:
    client = _client()
    assert asyncio.run(client.set_tray_filament(2, "PLA-CF", "#af7832", "ELEGOO")) == 0
    assert client._send_command.await_args_list[0].args == (
        CC2_CMD_SET_TRAY_FILAMENT,
        {
            "canvas_id": 0,
            "tray_id": 2,
            "brand": "ELEGOO",
            "filament_type": "PLA",
            "filament_name": "PLA-CF",
            "filament_code": "0x0004",
            "filament_color": "#AF7832",
            "filament_min_temp": 210,
            "filament_max_temp": 240,
        },
    )


def test_what_the_canvas_does_not_know_is_never_sent() -> None:
    client = _client()
    with pytest.raises(ElegooCommandRefusedError, match="not a filament"):
        asyncio.run(client.set_tray_filament(0, "Chocolate", "#000000"))
    with pytest.raises(ElegooCommandRefusedError, match="no tray A5"):
        asyncio.run(client.set_tray_filament(4, "PLA", "#000000"))
    client._send_command.assert_not_awaited()


def test_the_list_of_filaments_is_sound() -> None:
    codes = [filament.code for filament in CANVAS_FILAMENTS.values()]
    assert len(set(codes)) == len(codes)
    for name, filament in CANVAS_FILAMENTS.items():
        assert 170 <= filament.min_temp < filament.max_temp <= 360, name
    # the list offered in the UI is this one
    fields = yaml.safe_load(SERVICES.read_text(encoding="utf-8"))["set_tray_filament"]
    offered = fields["fields"]["filament"]["selector"]["select"]["options"]
    assert offered == list(CANVAS_FILAMENTS)


def test_the_colour_comes_from_the_picker_or_as_text() -> None:
    base = {"entry_id": "x", "tray": 0, "filament": "PLA"}
    schema = SERVICE_SET_TRAY_FILAMENT_SCHEMA
    assert schema({**base, "color": [175, 120, 50]})["color"] == "#AF7832"
    assert schema({**base, "color": "#af7832"})["color"] == "#AF7832"
    for wrong in ("brown", "#FFF", [1, 2], [0, 0, 256], [0, 0, -1], 12, None):
        with pytest.raises(vol.Invalid):
            schema({**base, "color": wrong})
    with pytest.raises(vol.Invalid):
        schema({**base, "color": "#000000", "filament": "Chocolate"})


def test_the_service_describes_the_tray() -> None:
    client = _client()
    entry = MagicMock()
    entry.domain = DOMAIN
    entry.state = ConfigEntryState.LOADED
    entry.runtime_data.api.client = client
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    call = MagicMock()
    call.data = SERVICE_SET_TRAY_FILAMENT_SCHEMA(
        {"entry_id": "x", "tray": 3, "filament": "PETG", "color": "#D2C5A3"}
    )
    result = asyncio.run(_async_set_tray_filament(hass, call))
    assert result == {"success": True, "message": "PETG in A4: accepted by the printer"}
    sent = client._send_command.await_args_list[0].args[1]
    assert (sent["filament_name"], sent["brand"]) == ("PETG", "Generic")
