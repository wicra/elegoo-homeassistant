"""Tests for what a Centauri Carbon 2 says it is doing, and what is wrong."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from custom_components.elegoo_printer.cc2 import const
from custom_components.elegoo_printer.cc2.client import ElegooCC2Client
from custom_components.elegoo_printer.cc2.diagnosis import (
    CC2Fault,
    CC2Stage,
    fault_codes,
    fault_of,
    stage_of,
)
from custom_components.elegoo_printer.cc2.models import CC2StatusMapper
from custom_components.elegoo_printer.definitions import (
    PRINTER_BINARY_STATUS_CC2,
    PRINTER_STATUS_CC2,
)
from custom_components.elegoo_printer.sdcp.models.printer import Printer, PrinterData
from custom_components.elegoo_printer.sdcp.models.status import PrinterStatus

TRANSLATIONS = Path(__file__).parent.parent / "translations"


def _machine(status: int = 2, sub_status: int = 2502, **more: Any) -> dict[str, Any]:
    return {"status": status, "sub_status": sub_status, **more}


@pytest.mark.parametrize(
    ("codes", "fault"),
    [
        ([], CC2Fault.NONE),
        ([1241], CC2Fault.FILAMENT_NOT_FED),
        ([1242], CC2Fault.FILAMENT_NOT_UNLOADING),
        ([1243], CC2Fault.FILAMENT_NOT_EXTRUDING),
        ([1211], CC2Fault.FILAMENT_RUNOUT),
        ([109], CC2Fault.FILAMENT_RUNOUT),
        # a number nobody knows still says that something is wrong
        ([4242], CC2Fault.OTHER),
        # and does not hide the one that explains it
        ([4242, 1210], CC2Fault.CANVAS_DISCONNECTED),
        # the first known one wins
        ([1242, 1243], CC2Fault.FILAMENT_NOT_UNLOADING),
    ],
)
def test_fault_of_codes(codes: list[int], fault: CC2Fault) -> None:
    assert fault_of(codes) is fault


def test_elegoos_cloud_is_no_fault() -> None:
    """A printer in LAN Only mode reports it for as long as it is on."""
    assert fault_codes(_machine(exception_status=[2002])) == []
    assert fault_codes(_machine(exception_status=[2002, 1210])) == [1210]


def test_loose_strands_are_reported_beside_the_list() -> None:
    assert fault_codes(_machine(exception_status=[], sub_status_reason_code=1301)) == [
        1301
    ]
    # said twice, listed once
    assert fault_codes(
        _machine(exception_status=[1301], sub_status_reason_code=1301)
    ) == [1301]
    # the reason of an ordinary pause is not a fault
    assert fault_codes(_machine(exception_status=[], sub_status_reason_code=7)) == []


@pytest.mark.parametrize(
    "value", [None, "1242", 1242, {}, ["1242"], [None], [0], [True], [[1242]]]
)
def test_an_unreadable_list_is_no_fault(value: object) -> None:
    assert fault_codes(_machine(exception_status=value)) == []


@pytest.mark.parametrize(
    ("status", "sub_status", "stage"),
    [
        (1, 0, CC2Stage.IDLE),
        (2, 1405, CC2Stage.HEATING_BED),
        (2, 1045, CC2Stage.HEATING_NOZZLE),
        (2, 2075, CC2Stage.PRINTING),
        # one colour change, in the order the printer goes through it
        (2, 1153, CC2Stage.CUTTING_FILAMENT),
        (2, 1154, CC2Stage.UNLOADING_FILAMENT),
        (2, 1155, CC2Stage.LOADING_FILAMENT),
        (2, 1156, CC2Stage.PURGING_FILAMENT),
        (2, 1158, CC2Stage.FILAMENT_FAILED),
        (2, 2501, CC2Stage.PAUSING),
        (2, 2502, CC2Stage.PAUSED),
        (2, 2505, CC2Stage.PAUSED),
        (2, 2401, CC2Stage.RESUMING),
        # a filament moved while nothing prints
        (4, 1163, CC2Stage.CUTTING_FILAMENT),
        (13, 1062, CC2Stage.UNLOADING_FILAMENT),
        # an unknown detail leaves what the machine status says
        (2, 1066, CC2Stage.PRINTING),
        (3, 9999, CC2Stage.LOADING_FILAMENT),
        (14, 0, CC2Stage.EMERGENCY_STOP),
        # how the last print ended, kept by a printer at rest
        (1, 2077, CC2Stage.COMPLETE),
        (1, 2504, CC2Stage.STOPPED),
        (10, 2504, CC2Stage.HOMING),
        # any other leftover detail says nothing about a printer at rest
        (1, 2075, CC2Stage.IDLE),
        (99, 0, None),
    ],
)
def test_stage(status: int, sub_status: int, stage: CC2Stage | None) -> None:
    assert stage_of(_machine(status, sub_status)) is stage


def test_no_stage_before_the_printer_said_anything() -> None:
    assert stage_of({}) is None


def test_every_machine_status_has_a_stage() -> None:
    statuses = {
        value for name, value in vars(const).items() if name.startswith("CC2_STATUS_")
    }
    for status in {value for value in statuses if isinstance(value, int)}:
        assert stage_of({"status": status}) is not None, status


def _data(cc2: dict[str, Any]) -> PrinterData:
    data = PrinterData()
    data.status = CC2StatusMapper.map_status(cc2)
    return data


def _values(data: PrinterData) -> dict[str, Any]:
    return {
        description.key: description.value_fn(data)
        for description in (*PRINTER_STATUS_CC2, *PRINTER_BINARY_STATUS_CC2)
    }


def test_sensors_explain_a_pause() -> None:
    data = _data(
        {
            "machine_status": _machine(exception_status=[1242]),
            "extruder": {"filament_detected": 0, "filament_detect_enable": 1},
        }
    )
    assert _values(data) == {
        "fault": "filament_not_unloading",
        "stage": "paused",
        "filament_at_toolhead": False,
    }
    entity = MagicMock()
    entity.coordinator.data = data
    assert PRINTER_STATUS_CC2[0].extra_attributes(entity) == {"codes": [1242]}


def test_a_fault_that_lasts_two_seconds_is_remembered() -> None:
    """As code 1242 did on a real printer, after a tray that did not feed."""
    client = ElegooCC2Client("192.0.2.5", "TESTSN", printer=Printer())

    def report(*codes: int) -> dict[str, Any]:
        client._cached_status = {
            "machine_status": _machine(1, 0, exception_status=list(codes))
        }
        client._update_printer_status()
        entity = MagicMock()
        entity.coordinator.data = client.printer_data
        return PRINTER_STATUS_CC2[0].extra_attributes(entity)

    assert report() == {"codes": []}
    first = report(1242)
    assert first["codes"] == first["last_codes"] == [1242]
    assert first["last_fault"] == "filament_not_unloading"
    assert datetime.fromisoformat(first["last_time"]).tzinfo
    assert report() == {**first, "codes": []}
    # the time is that of its beginning
    client.printer_data.last_fault["last_time"] = "then"
    client._update_printer_status()
    assert report(1210)["last_time"] != "then"
    client.printer_data.last_fault["last_time"] = "then"
    assert report(1210)["last_time"] == "then"


def test_sensors_of_a_printer_that_is_fine() -> None:
    data = _data(
        {
            "machine_status": _machine(1, 0, exception_status=[]),
            "extruder": {"filament_detected": 1},
        }
    )
    assert _values(data) == {
        "fault": "none",
        "stage": "idle",
        "filament_at_toolhead": True,
    }


def test_sensors_do_not_guess_for_a_printer_that_says_nothing() -> None:
    data = PrinterData()
    data.status = PrinterStatus()
    assert set(_values(data).values()) == {None}


@pytest.mark.parametrize(
    "locale", sorted(TRANSLATIONS.glob("*.json")), ids=lambda path: path.stem
)
def test_every_state_has_its_words(locale: Path) -> None:
    """A state without words is shown as its raw key."""
    sensors = json.loads(locale.read_text(encoding="utf-8"))["entity"]["sensor"]
    for description in PRINTER_STATUS_CC2:
        words = sensors[description.translation_key]["state"]
        assert set(words) == set(description.options or [])
