"""Tests for moving, measuring and stopping a Centauri Carbon 2."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.elegoo_printer import SERVICE_MOVE_AXIS_SCHEMA, _async_move_axis
from custom_components.elegoo_printer.cc2.client import ElegooCC2Client
from custom_components.elegoo_printer.cc2.const import (
    CC2_CMD_CALIBRATE_HEATING,
    CC2_CMD_CALIBRATE_VIBRATION,
    CC2_CMD_EMERGENCY_STOP,
    CC2_CMD_HOME_AXES,
    CC2_CMD_LEVEL_BED,
    CC2_CMD_LOAD_FILAMENT,
    CC2_CMD_MOVE_AXES,
    CC2_CMD_SELF_CHECK,
    CC2_CMD_UNLOAD_FILAMENT,
    CC2_STATUS_IDLE,
    CC2_STATUS_INITIALIZING,
    CC2_STATUS_PRINTING,
    CC2_STATUS_UPDATING,
    CC2_SUBSTATUS_PAUSED,
    CC2_SUBSTATUS_PRINTING,
)
from custom_components.elegoo_printer.const import DOMAIN
from custom_components.elegoo_printer.definitions import (
    PRINTER_FDM_BUTTONS_CC2_CANVAS,
    PRINTER_FDM_BUTTONS_CC2_CONTROL,
    PRINTER_FDM_BUTTONS_CC2_ONLY,
    PRINTER_FDM_BUTTONS_CC2_SPOOL,
)
from custom_components.elegoo_printer.sdcp.exceptions import (
    ElegooCommandRefusedError,
    ElegooPrinterTimeoutError,
)
from custom_components.elegoo_printer.sdcp.models.enums import PrinterType
from custom_components.elegoo_printer.sdcp.models.printer import Printer

HEIGHT = 12.5


def _client(
    status: int = CC2_STATUS_IDLE, sub_status: int = 0, **more: Any
) -> ElegooCC2Client:
    printer = Printer()
    printer.printer_type = PrinterType.FDM
    client = ElegooCC2Client("192.0.2.5", "TESTSN", printer=printer)
    client._cached_status = {
        "machine_status": {"status": status, "sub_status": sub_status},
        "toolhead": {"homed_axes": "xyz"},
        "gcode_move_inf": {"x": 10.0, "y": 20.0, "z": HEIGHT},
        **more,
    }
    client._send_command = AsyncMock(return_value={"result": {"error_code": 0}})
    return client


def _buttons() -> dict[str, Any]:
    return {
        d.key: d
        for d in (*PRINTER_FDM_BUTTONS_CC2_CONTROL, *PRINTER_FDM_BUTTONS_CC2_SPOOL)
    }


@pytest.mark.parametrize(
    ("key", "method", "params"),
    [
        ("home_all", CC2_CMD_HOME_AXES, {"homed_axes": "xyz"}),
        ("home_x", CC2_CMD_HOME_AXES, {"homed_axes": "x"}),
        ("home_y", CC2_CMD_HOME_AXES, {"homed_axes": "y"}),
        ("home_z", CC2_CMD_HOME_AXES, {"homed_axes": "z"}),
        ("level_bed", CC2_CMD_LEVEL_BED, {}),
        ("calibrate_vibration", CC2_CMD_CALIBRATE_VIBRATION, {}),
        ("calibrate_heating", CC2_CMD_CALIBRATE_HEATING, {}),
        (
            "self_check",
            CC2_CMD_SELF_CHECK,
            {"ringing_optimize": True, "pid_check": True, "auto_bed_leveling": True},
        ),
        ("emergency_stop", CC2_CMD_EMERGENCY_STOP, {}),
        ("load_filament", CC2_CMD_LOAD_FILAMENT, {}),
        ("unload_filament", CC2_CMD_UNLOAD_FILAMENT, {}),
    ],
)
def test_each_button_sends_its_order(key: str, method: int, params: dict) -> None:
    client = _client()
    button = _buttons()[key]
    assert button.available_fn(client)
    asyncio.run(button.action_fn(client))
    client._send_command.assert_awaited_once_with(method, params)


@pytest.mark.parametrize(
    ("status", "sub_status", "still_possible"),
    [
        (CC2_STATUS_PRINTING, CC2_SUBSTATUS_PRINTING, set()),
        # the head is over the unfinished part: filament only
        (
            CC2_STATUS_PRINTING,
            CC2_SUBSTATUS_PAUSED,
            {"load_filament", "unload_filament"},
        ),
        # shown as idle by the Current Status sensor, but not at rest
        (CC2_STATUS_INITIALIZING, 0, set()),
        (CC2_STATUS_UPDATING, 0, set()),
    ],
)
def test_a_busy_printer_is_left_alone(
    status: int, sub_status: int, still_possible: set[str]
) -> None:
    """The emergency stop alone is always there."""
    for key, button in _buttons().items():
        client = _client(status, sub_status)
        expected = key in still_possible | {"emergency_stop"}
        assert button.available_fn(client) is expected, key
        if expected:
            asyncio.run(button.action_fn(client))
            client._send_command.assert_awaited_once()
        else:
            with pytest.raises(ServiceValidationError, match="at rest"):
                asyncio.run(button.action_fn(client))
            client._send_command.assert_not_awaited()


def test_buttons_do_not_share_a_key() -> None:
    for spool in (PRINTER_FDM_BUTTONS_CC2_CANVAS, PRINTER_FDM_BUTTONS_CC2_SPOOL):
        every = (
            *PRINTER_FDM_BUTTONS_CC2_ONLY,
            *PRINTER_FDM_BUTTONS_CC2_CONTROL,
            *spool,
        )
        keys = [button.key for button in every]
        assert len(set(keys)) == len(keys)


def test_homing_outlasts_the_wait_for_an_answer() -> None:
    client = _client()
    client._send_command.side_effect = ElegooPrinterTimeoutError
    assert asyncio.run(client.home_axis("XYZ")) == 0


def test_a_refusal_reaches_the_user() -> None:
    client = _client()
    client._send_command.return_value = {"result": {"error_code": 1009}}
    with pytest.raises(HomeAssistantError, match="1009"):
        asyncio.run(_buttons()["level_bed"].action_fn(client))


@pytest.mark.parametrize(
    ("axis", "distance"), [("x", 10.0), ("y", -5.0), ("z", 30.0), ("z", -HEIGHT)]
)
def test_an_axis_moves(axis: str, distance: float) -> None:
    client = _client()
    assert asyncio.run(client.move_axis(axis.upper(), distance)) == 0
    client._send_command.assert_awaited_once_with(
        CC2_CMD_MOVE_AXES, {"axes": axis, "distance": distance}
    )


def test_an_axis_does_not_move_before_it_is_homed() -> None:
    for head in ({}, {"homed_axes": ""}, {"homed_axes": "xy"}):
        client = _client(toolhead=head)
        with pytest.raises(ElegooCommandRefusedError, match="Home the axes first"):
            asyncio.run(client.move_axis("z", 10))
        client._send_command.assert_not_awaited()
    # the older name of the same field
    client = _client(toolhead={}, tool_head={"homed_axes": "xyz"})
    assert asyncio.run(client.move_axis("z", 10)) == 0


def test_the_nozzle_does_not_go_into_the_plate() -> None:
    client = _client()
    with pytest.raises(ElegooCommandRefusedError, match=r"12\.5 mm above the plate"):
        asyncio.run(client.move_axis("z", -HEIGHT - 0.1))
    # height unknown: only away from the plate
    client = _client(gcode_move_inf={})
    with pytest.raises(ElegooCommandRefusedError, match="would hit it"):
        asyncio.run(client.move_axis("z", -0.1))
    client._send_command.assert_not_awaited()
    assert asyncio.run(client.move_axis("z", 10)) == 0


def test_nothing_moves_while_it_prints() -> None:
    for sub_status in (CC2_SUBSTATUS_PRINTING, CC2_SUBSTATUS_PAUSED):
        client = _client(CC2_STATUS_PRINTING, sub_status)
        with pytest.raises(ElegooCommandRefusedError, match="at rest"):
            asyncio.run(client.move_axis("x", 10))
        client._send_command.assert_not_awaited()


def test_only_real_axes() -> None:
    client = _client()
    for order in (client.home_axis("E"), client.move_axis("xy", 1)):
        with pytest.raises(ValueError, match="Invalid axis"):
            asyncio.run(order)
    client._send_command.assert_not_awaited()


def test_the_service_moves_an_axis() -> None:
    client = _client()
    entry = MagicMock()
    entry.domain = DOMAIN
    entry.state = ConfigEntryState.LOADED
    entry.runtime_data.api.client = client
    hass = MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    call = MagicMock()
    call.data = SERVICE_MOVE_AXIS_SCHEMA({"entry_id": "x", "axis": "Z", "distance": 10})
    done = asyncio.run(_async_move_axis(hass, call))
    assert done == {"success": True, "message": "Z +10 mm: accepted by the printer"}

    call.data = SERVICE_MOVE_AXIS_SCHEMA(
        {"entry_id": "x", "axis": "z", "distance": -50}
    )
    refused = asyncio.run(_async_move_axis(hass, call))
    assert refused["success"] is False
    assert "would hit it" in refused["error"]


@pytest.mark.parametrize(
    "distance", [0, 257, -257, float("nan"), float("inf"), "far", True, None]
)
def test_the_service_takes_a_real_distance(distance: object) -> None:
    with pytest.raises(vol.Invalid):
        SERVICE_MOVE_AXIS_SCHEMA({"entry_id": "x", "axis": "x", "distance": distance})


def test_the_service_takes_one_axis() -> None:
    for axis in ("e", "xyz", "", 1):
        with pytest.raises(vol.Invalid):
            SERVICE_MOVE_AXIS_SCHEMA({"entry_id": "x", "axis": axis, "distance": 1})
