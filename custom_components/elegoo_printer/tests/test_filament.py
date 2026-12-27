"""Tests for loading and unloading the Canvas trays of a Centauri Carbon 2."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.elegoo_printer import (
    SERVICE_LOAD_FILAMENT_SCHEMA,
    SERVICE_UNLOAD_FILAMENT_SCHEMA,
    _async_load_filament,
    _async_unload_filament,
)
from custom_components.elegoo_printer.button import async_setup_entry
from custom_components.elegoo_printer.cc2.client import ElegooCC2Client
from custom_components.elegoo_printer.cc2.const import (
    CC2_CMD_LOAD_TRAY,
    CC2_CMD_UNLOAD_TRAY,
    CC2_STATUS_FILAMENT_OPERATING,
    CC2_STATUS_IDLE,
    CC2_STATUS_PRINTING,
    CC2_SUBSTATUS_NONE,
    CC2_SUBSTATUS_PAUSED,
    CC2_SUBSTATUS_PAUSED_2,
    CC2_SUBSTATUS_PAUSING,
    CC2_SUBSTATUS_PRINTING,
)
from custom_components.elegoo_printer.const import DOMAIN
from custom_components.elegoo_printer.definitions import (
    PRINTER_FDM_BUTTONS_CC2_CANVAS,
)
from custom_components.elegoo_printer.sdcp.exceptions import (
    ElegooCommandRefusedError,
    ElegooPrinterNotConnectedError,
    ElegooPrinterTimeoutError,
)
from custom_components.elegoo_printer.sdcp.models.enums import (
    PrinterType,
    ProtocolVersion,
)
from custom_components.elegoo_printer.sdcp.models.printer import Printer

if TYPE_CHECKING:
    from custom_components.elegoo_printer.definitions import (
        ElegooPrinterButtonEntityDescription,
    )

EMPTY_TRAY = 3


def _canvas(active: int = 1, *, connected: int = 1) -> dict[str, Any]:
    """Build a 2005 reply: A1 to A3 hold filament, A4 is empty."""
    return {
        "error_code": 0,
        "canvas_info": {
            "active_canvas_id": 0,
            "active_tray_id": active,
            "auto_refill": False,
            "canvas_list": [
                {
                    "canvas_id": 0,
                    "connected": connected,
                    "tray_list": [
                        {"tray_id": n, "status": 0 if n == EMPTY_TRAY else 1}
                        for n in range(4)
                    ],
                }
            ],
        },
    }


def _client(
    status: int = CC2_STATUS_IDLE,
    sub_status: int = CC2_SUBSTATUS_NONE,
    canvas: dict[str, Any] | None = None,
) -> ElegooCC2Client:
    printer = Printer()
    printer.printer_type = PrinterType.FDM
    client = ElegooCC2Client("192.0.2.5", "TESTSN", printer=printer)
    client._cached_status = {
        "machine_status": {"status": status, "sub_status": sub_status}
    }
    client._handle_canvas_status(_canvas() if canvas is None else canvas)
    client._send_command = AsyncMock(return_value={"result": {"error_code": 0}})
    return client


@pytest.mark.parametrize(
    ("status", "sub_status", "allowed"),
    [
        (CC2_STATUS_IDLE, CC2_SUBSTATUS_NONE, True),
        (CC2_STATUS_PRINTING, CC2_SUBSTATUS_PAUSED, True),
        (CC2_STATUS_PRINTING, CC2_SUBSTATUS_PAUSED_2, True),
        (CC2_STATUS_PRINTING, CC2_SUBSTATUS_PAUSING, False),
        (CC2_STATUS_PRINTING, CC2_SUBSTATUS_PRINTING, False),
        (CC2_STATUS_FILAMENT_OPERATING, CC2_SUBSTATUS_NONE, False),
    ],
)
def test_filament_moves_only_at_rest_or_paused(
    status: int, sub_status: int, *, allowed: bool
) -> None:
    """While it prints, the firmware moves the filament and nobody else does."""
    client = _client(status, sub_status)
    assert client.can_change_filament is allowed
    if allowed:
        assert asyncio.run(client.load_tray(0)) == 0
    else:
        with pytest.raises(ElegooCommandRefusedError, match="at rest or paused"):
            asyncio.run(client.load_tray(0))
        with pytest.raises(ElegooCommandRefusedError, match="at rest or paused"):
            asyncio.run(client.unload_tray())
        client._send_command.assert_not_awaited()


def test_nothing_moves_before_the_printer_said_what_it_does() -> None:
    client = _client()
    client._cached_status = {}
    assert client.can_change_filament is False


def test_load_sends_the_tray() -> None:
    client = _client()
    assert asyncio.run(client.load_tray(2)) == 0
    client._send_command.assert_awaited_once_with(
        CC2_CMD_LOAD_TRAY, {"canvas_id": 0, "tray_id": 2}
    )


@pytest.mark.parametrize("tray_id", [EMPTY_TRAY, 4, -1])
def test_a_tray_without_filament_never_reaches_the_printer(tray_id: int) -> None:
    """The printer would acknowledge an unknown tray and act on tray 0."""
    client = _client()
    with pytest.raises(ElegooCommandRefusedError, match="no filament in tray"):
        asyncio.run(client.load_tray(tray_id))
    client._send_command.assert_not_awaited()


def test_nothing_is_sent_without_a_connected_canvas() -> None:
    client = _client(canvas=_canvas(connected=0))
    with pytest.raises(ElegooCommandRefusedError):
        asyncio.run(client.load_tray(0))
    with pytest.raises(ElegooCommandRefusedError):
        asyncio.run(client.unload_tray(0))
    client._send_command.assert_not_awaited()


def test_unload_takes_the_tray_at_the_head() -> None:
    client = _client(canvas=_canvas(active=1))
    assert client.active_tray_id == 1
    assert asyncio.run(client.unload_tray()) == 0
    client._send_command.assert_awaited_once_with(
        CC2_CMD_UNLOAD_TRAY, {"canvas_id": 0, "tray_id": 1}
    )


def test_unload_needs_a_filament_or_a_tray() -> None:
    """A filament that never arrived is at no head, but its tray can be named."""
    client = _client(canvas=_canvas(active=-1))
    assert client.active_tray_id is None
    with pytest.raises(ElegooCommandRefusedError, match="at the head"):
        asyncio.run(client.unload_tray())
    client._send_command.assert_not_awaited()
    assert asyncio.run(client.unload_tray(0)) == 0
    client._send_command.assert_awaited_once()


def test_a_refusal_is_returned() -> None:
    client = _client()
    client._send_command.return_value = {"result": {"error_code": 1009}}
    assert asyncio.run(client.load_tray(0)) == 1009


@pytest.mark.parametrize("answer", [None, {}, {"result": None}, {"result": {}}])
def test_an_answer_without_a_code_is_no_refusal(answer: dict | None) -> None:
    client = _client()
    client._send_command.return_value = answer
    assert asyncio.run(client.load_tray(0)) == 0


def test_a_slow_answer_is_not_a_failure() -> None:
    """Heating and feeding last longer than the wait for an acknowledgement."""
    client = _client()
    client._send_command.side_effect = ElegooPrinterTimeoutError
    assert asyncio.run(client.load_tray(0)) == 0


def test_a_lost_connection_is_a_failure() -> None:
    client = _client()
    client._send_command.side_effect = ElegooPrinterNotConnectedError
    with pytest.raises(ElegooPrinterNotConnectedError):
        asyncio.run(client.load_tray(0))


def _button(key: str) -> ElegooPrinterButtonEntityDescription:
    return next(d for d in PRINTER_FDM_BUTTONS_CC2_CANVAS if d.key == key)


def test_buttons_follow_the_trays() -> None:
    client = _client()
    available = {d.key: d.available_fn(client) for d in PRINTER_FDM_BUTTONS_CC2_CANVAS}
    assert available == {
        "load_tray_a1": True,
        "load_tray_a2": True,
        "load_tray_a3": True,
        "load_tray_a4": False,
        "unload_filament": True,
        "test_canvas": True,
    }
    printing = _client(CC2_STATUS_PRINTING, CC2_SUBSTATUS_PRINTING)
    assert not any(d.available_fn(printing) for d in PRINTER_FDM_BUTTONS_CC2_CANVAS)
    nothing_loaded = _client(canvas=_canvas(active=-1))
    assert not _button("unload_filament").available_fn(nothing_loaded)


def test_each_button_acts_on_its_own_tray() -> None:
    client = _client()
    for tray_id in range(3):
        asyncio.run(_button(f"load_tray_a{tray_id + 1}").action_fn(client))
    asyncio.run(_button("unload_filament").action_fn(client))
    assert [
        (c.args[0], c.args[1]["tray_id"]) for c in client._send_command.await_args_list
    ] == [
        (CC2_CMD_LOAD_TRAY, 0),
        (CC2_CMD_LOAD_TRAY, 1),
        (CC2_CMD_LOAD_TRAY, 2),
        (CC2_CMD_UNLOAD_TRAY, 1),
    ]


def test_a_button_says_why_it_did_nothing() -> None:
    client = _client()
    with pytest.raises(ServiceValidationError, match="no filament in tray A4"):
        asyncio.run(_button("load_tray_a4").action_fn(client))
    client._send_command.return_value = {"result": {"error_code": 1009}}
    with pytest.raises(HomeAssistantError, match="1009"):
        asyncio.run(_button("load_tray_a1").action_fn(client))


@pytest.mark.parametrize("has_canvas", [True, False])
def test_only_a_printer_with_a_canvas_has_the_buttons(*, has_canvas: bool) -> None:
    entry = MagicMock()
    entry.runtime_data.coordinator.config_entry = entry
    entry.runtime_data.coordinator.generate_unique_id = lambda key: key
    printer = entry.runtime_data.api.printer
    printer.protocol_version = ProtocolVersion.CC2
    printer.printer_type = PrinterType.FDM
    printer.has_canvas = has_canvas
    added: list[Any] = []
    asyncio.run(
        async_setup_entry(MagicMock(), entry, lambda new, **_: added.extend(new))
    )
    keys = {button.entity_description.key for button in added}
    assert ("load_tray_a1" in keys) is has_canvas
    # a single spool is loaded and unloaded without a tray
    assert ("load_filament" in keys) is not has_canvas
    assert "unload_filament" in keys
    # A name set on the entity would win over its translation.
    for button in added:
        translated = button.entity_description.translation_key is not None
        assert hasattr(button, "_attr_name") is not translated


def _hass(client: object) -> MagicMock:
    entry = MagicMock()
    entry.domain = DOMAIN
    entry.state = ConfigEntryState.LOADED
    entry.runtime_data.api.client = client
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    return hass


def _call(**data: object) -> MagicMock:
    call = MagicMock()
    call.data = {"entry_id": "cc2-1", **data}
    return call


def test_services_say_what_the_printer_is_doing() -> None:
    client = _client()
    loaded = asyncio.run(_async_load_filament(_hass(client), _call(tray=2)))
    assert loaded == {"success": True, "message": "Loading A3: accepted by the printer"}
    unloaded = asyncio.run(_async_unload_filament(_hass(client), _call()))
    assert unloaded["success"] is True
    assert client._send_command.await_args_list[-1].args == (
        CC2_CMD_UNLOAD_TRAY,
        {"canvas_id": 0, "tray_id": 1},
    )


def test_services_report_what_stands_in_the_way() -> None:
    client = _client()
    refused = asyncio.run(_async_load_filament(_hass(client), _call(tray=EMPTY_TRAY)))
    assert refused == {"success": False, "error": "There is no filament in tray A4"}

    client._send_command.return_value = {"result": {"error_code": 1009}}
    busy = asyncio.run(_async_load_filament(_hass(client), _call(tray=0)))
    assert busy["success"] is False
    assert busy["error_code"] == 1009

    client._send_command.side_effect = ElegooPrinterNotConnectedError
    away = asyncio.run(_async_unload_filament(_hass(client), _call(tray=0)))
    assert away["success"] is False
    assert "not reachable" in away["error"]


def test_services_need_a_centauri_carbon_2() -> None:
    result = asyncio.run(_async_load_filament(_hass(MagicMock()), _call(tray=0)))
    assert result["success"] is False
    assert "Centauri Carbon 2" in result["error"]


def test_service_schemas_check_the_tray() -> None:
    assert SERVICE_LOAD_FILAMENT_SCHEMA({"entry_id": "x", "tray": 3})["tray"] == 3
    assert "tray" not in SERVICE_UNLOAD_FILAMENT_SCHEMA({"entry_id": "x"})
    for schema in (SERVICE_LOAD_FILAMENT_SCHEMA, SERVICE_UNLOAD_FILAMENT_SCHEMA):
        for tray in (-1, 4, 1.5, "a", True):
            with pytest.raises(vol.Invalid):
                schema({"entry_id": "x", "tray": tray})
    with pytest.raises(vol.Invalid):
        SERVICE_LOAD_FILAMENT_SCHEMA({"entry_id": "x"})
