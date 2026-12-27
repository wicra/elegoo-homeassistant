"""Tests for the test of the Canvas, on a stand-in printer that needs no waiting."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.elegoo_printer.cc2 import canvas_test
from custom_components.elegoo_printer.cc2.client import ElegooCC2Client
from custom_components.elegoo_printer.cc2.const import (
    CC2_CMD_GET_CANVAS_STATUS,
    CC2_CMD_LOAD_TRAY,
    CC2_CMD_UNLOAD_TRAY,
    CC2_STATUS_IDLE,
    CC2_STATUS_PRINTING,
)
from custom_components.elegoo_printer.cc2.diagnosis import fault_of
from custom_components.elegoo_printer.definitions import (
    PRINTER_FDM_BUTTONS_CC2_CANVAS,
    PRINTER_STATUS_CC2_CANVAS_TEST,
)
from custom_components.elegoo_printer.sdcp.exceptions import (
    ElegooCommandRefusedError,
    ElegooPrinterNotConnectedError,
)
from custom_components.elegoo_printer.sdcp.models.ams import (
    AMSBox,
    AMSStatus,
    AMSTray,
)
from custom_components.elegoo_printer.sdcp.models.enums import PrinterType
from custom_components.elegoo_printer.sdcp.models.printer import Printer

BUSY = 3


class FakePrinter:
    """Four trays, some of which misbehave."""

    def __init__(
        self, *, empty: tuple[int, ...] = (), active: int = -1, **trouble: object
    ) -> None:
        """Stand at rest, with the filament of one tray at the head or none."""
        printer = Printer()
        printer.printer_type = PrinterType.FDM
        self.client = ElegooCC2Client("192.0.2.5", "TESTSN", printer=printer)
        # tray -> fault codes, "silent" or "never"
        self.trouble = trouble
        self.orders: list[tuple[int, int]] = []
        self.active = active
        self.empty = empty
        self.stuck = False
        # what the printer shows from one look to the next: status, sensor of the head
        self.script: list[tuple[int, bool]] = []
        self._show(CC2_STATUS_IDLE)
        self._canvas()
        self.client._send_command = AsyncMock(side_effect=self._answer)

    def _show(self, status: int, codes: tuple[int, ...] = ()) -> None:
        machine = {"status": status, "sub_status": 0, "exception_status": list(codes)}
        self.client._cached_status = {"machine_status": machine}
        self.client.printer_data.status.fault_codes = codes

    def _canvas(self) -> None:
        box = AMSBox()
        box.connected = True
        box.tray_list = []
        for i in range(4):
            tray = AMSTray()
            tray.id = f"0{i}"
            tray.status = 0 if i in self.empty else 2 if i == self.active else 1
            box.tray_list.append(tray)
        ams = AMSStatus()
        ams.ams_boxes = [box]
        ams.ams_current_enabled = {"TrayId": str(self.active).zfill(2)}
        self.client.printer_data.ams_status = ams

    async def _answer(self, method: int, params: dict | None = None) -> dict:
        if method == CC2_CMD_GET_CANVAS_STATUS:
            self._canvas()
        if method in (CC2_CMD_LOAD_TRAY, CC2_CMD_UNLOAD_TRAY):
            tray_id = params["tray_id"]
            self.orders.append((method, tray_id))
            trouble = self.trouble.get(f"a{tray_id + 1}")
            if method == CC2_CMD_UNLOAD_TRAY:
                if not self.trouble.get("stays"):
                    self.active = -1
            elif trouble == "gone":
                raise ElegooPrinterNotConnectedError
            elif trouble == "refused":
                return {"result": {"error_code": 1009}}
            elif trouble == "refused with its reason":
                self._show(CC2_STATUS_IDLE, (1242,))
                return {"result": {"error_code": 1200}}
            elif trouble == "silent":
                self._show(BUSY)
            elif trouble in ("never", "not taken"):
                # as a real printer did: no fault, and the nozzle left hot
                seen = trouble == "not taken"
                self.active = -1
                self._show(BUSY)
                self.script = [
                    (BUSY, True),
                    (BUSY, False),
                    (BUSY, seen),
                    (CC2_STATUS_IDLE, False),
                ]
                self.client.printer_data.status.temp_target_nozzle = 230
            elif trouble:
                self._show(BUSY if self.trouble.get("blocks") else 1, trouble)
            else:
                self._show(CC2_STATUS_IDLE, self.client.printer_data.status.fault_codes)
                self.active = tray_id
        return {"result": {"error_code": 0}}

    async def _look(self, _seconds: float) -> None:
        if self.script:
            status, seen = self.script.pop(0)
            self._show(status)
            self.client.printer_data.status.filament_at_toolhead = seen

    def test(self) -> tuple[str, dict[str, str]]:
        """Press the button, and wait for the end."""

        async def press() -> None:
            await self.client.start_canvas_test()
            with pytest.raises(ElegooCommandRefusedError, match="already"):
                await self.client.start_canvas_test()
            await self.client._canvas_test_task

        with patch.object(canvas_test.asyncio, "sleep", self._look):
            asyncio.run(press())
        data = self.client.printer_data
        return data.canvas_test_state, data.canvas_test_trays

    @property
    def loaded(self) -> list[int]:
        return [tray for method, tray in self.orders if method == CC2_CMD_LOAD_TRAY]


def test_all_four_feed() -> None:
    printer = FakePrinter()
    assert printer.test() == ("passed", dict.fromkeys(("a1", "a2", "a3", "a4"), "ok"))
    assert printer.loaded == [0, 1, 2, 3]
    # the head is left empty
    assert printer.orders[-1] == (CC2_CMD_UNLOAD_TRAY, 3)


def test_an_empty_tray_is_left_out() -> None:
    printer = FakePrinter(empty=(1, 3))
    state, trays = printer.test()
    assert state == "passed"
    assert trays == {"a1": "ok", "a2": "empty", "a3": "ok", "a4": "empty"}
    assert printer.loaded == [0, 2]


def test_nothing_to_test_is_no_success() -> None:
    printer = FakePrinter(empty=(0, 1, 2, 3))
    assert printer.test()[0] == "failed"
    assert printer.orders == []


def test_a_tray_that_does_not_feed_is_named() -> None:
    printer = FakePrinter(a1=(1242,), a3=(1243,))
    state, trays = printer.test()
    assert state == "failed"
    # what A1 left behind is not held against A2 and A4
    assert trays == {
        "a1": fault_of((1242,)),
        "a2": "ok",
        "a3": fault_of((1243,)),
        "a4": "ok",
    }


def test_reaching_the_head_is_not_enough() -> None:
    """
    Two trays that failed on a real printer, which raised no fault for either.

    One never got to the head. The other did, and was given up half a minute later.
    """
    printer = FakePrinter(a1="never", a4="not taken")
    printer.client.set_target_nozzle_temp = AsyncMock()
    state, trays = printer.test()
    assert state == "failed"
    assert trays == {
        "a1": "filament_not_fed",
        "a2": "ok",
        "a3": "ok",
        "a4": canvas_test.NOT_TAKEN,
    }
    printer.client.set_target_nozzle_temp.assert_awaited_once_with(0)


def test_a_nozzle_that_was_hot_stays_hot() -> None:
    """Someone else turned it on."""
    printer = FakePrinter()
    printer.client.printer_data.status.temp_target_nozzle = 220
    printer.client.set_target_nozzle_temp = AsyncMock()
    printer.test()
    printer.client.set_target_nozzle_temp.assert_not_awaited()


def test_a_tray_already_loaded_is_really_tried() -> None:
    printer = FakePrinter(active=0, a1="never")
    state, trays = printer.test()
    assert printer.orders[0] == (CC2_CMD_UNLOAD_TRAY, 0)
    assert (state, trays["a1"]) == ("failed", "filament_not_fed")


def test_filament_that_does_not_come_out() -> None:
    printer = FakePrinter(active=2, stays=True)
    state, trays = printer.test()
    assert state == "failed"
    assert trays == {
        "a1": "not_tested",
        "a2": "not_tested",
        "a3": "filament_not_unloading",
        "a4": "not_tested",
    }
    assert printer.loaded == []

    printer = FakePrinter(stays=True)
    state, trays = printer.test()
    assert (state, trays["a4"]) == ("failed", "filament_not_unloading")
    assert trays["a1"] == "ok"


def test_each_kind_of_trouble() -> None:
    for trouble, expected in (
        ("never", "filament_not_fed"),
        ("refused", "other"),
        ("refused with its reason", "filament_not_unloading"),
        ("silent", "no_answer"),
        ("gone", "no_answer"),
    ):
        printer = FakePrinter(empty=(1, 2, 3), a1=trouble)
        assert printer.test() == (
            "failed",
            {"a1": expected, "a2": "empty", "a3": "empty", "a4": "empty"},
        )


def test_a_stuck_printer_is_not_pushed_further() -> None:
    printer = FakePrinter(a2=(1243,), blocks=True)
    state, trays = printer.test()
    assert state == "failed"
    assert trays["a1"] == "ok"
    assert trays["a3"] == trays["a4"] == "not_tested"
    assert printer.loaded == [0, 1]


def test_only_at_rest() -> None:
    printer = FakePrinter()
    printer._show(CC2_STATUS_PRINTING)
    with pytest.raises(ElegooCommandRefusedError, match="at rest"):
        asyncio.run(printer.client.start_canvas_test())
    assert printer.client.printer_data.canvas_test_state == "not_tested"


def test_leaving_ends_it() -> None:
    printer = FakePrinter(a1="silent")

    async def leave() -> None:
        await printer.client.start_canvas_test()
        await asyncio.sleep(0.01)
        task = printer.client._canvas_test_task
        assert printer.client.printer_data.canvas_test_trays["a1"] == "loading"
        await printer.client.disconnect()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(leave())
    assert printer.client.printer_data.canvas_test_state == "failed"


def test_the_button_and_its_sensor() -> None:
    assert "test_canvas" in {d.key for d in PRINTER_FDM_BUTTONS_CC2_CANVAS}
    (sensor,) = PRINTER_STATUS_CC2_CANVAS_TEST
    printer = FakePrinter()
    assert sensor.value_fn(printer.client.printer_data) == "not_tested"
    printer.test()
    assert sensor.value_fn(printer.client.printer_data) == "passed"
    assert "passed" in sensor.options
