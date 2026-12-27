"""Tests for the test of the Canvas, on a stand-in printer that needs no waiting."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, Mock, patch

import pytest

from custom_components.elegoo_printer.cc2 import canvas_test
from custom_components.elegoo_printer.cc2.client import ElegooCC2Client
from custom_components.elegoo_printer.cc2.const import (
    CC2_CMD_GET_CANVAS_STATUS,
    CC2_CMD_LOAD_TRAY,
    CC2_CMD_START_PRINT,
    CC2_CMD_UNLOAD_TRAY,
    CC2_STATUS_IDLE,
    CC2_STATUS_PRINTING,
)
from custom_components.elegoo_printer.cc2.diagnosis import CC2Stage, fault_of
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

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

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
        # trays that feed at the second try
        self.second_try: set[str] = set()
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
            name = f"a{tray_id + 1}"
            trouble = self.trouble.get(name)
            if name in self.second_try and self.loaded.count(tray_id) > 1:
                trouble = None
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

    def run(self, order: Callable[[], Awaitable[int]]) -> int:
        """Give an order, and wait for what goes on after it."""

        async def press() -> int:
            code = await order()
            await self.client.canvas_tester.finished()
            return code

        with patch.object(canvas_test.asyncio, "sleep", self._look):
            return asyncio.run(press())

    @property
    def result(self) -> tuple[str, dict[str, str]]:
        data = self.client.printer_data
        return data.canvas_test_state, data.canvas_test_trays

    def test(self) -> tuple[str, dict[str, str]]:
        """Press the button, and wait for the end."""

        async def press() -> None:
            await self.client.start_canvas_test()
            with pytest.raises(ElegooCommandRefusedError, match="already"):
                await self.client.start_canvas_test()
            await self.client.canvas_tester.finished()

        with patch.object(canvas_test.asyncio, "sleep", self._look):
            asyncio.run(press())
        return self.result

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
        task = printer.client.canvas_tester._task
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


def test_a_second_try_is_often_enough() -> None:
    """As tray A4 of a real printer: given up at first, fed a minute later."""
    printer = FakePrinter(a2=(1241,), a4="not taken")
    printer.second_try = {"a2", "a4"}
    state, trays = printer.test()
    assert state == "passed"
    assert trays == {
        "a1": "ok",
        "a2": canvas_test.SECOND_TRY,
        "a3": "ok",
        "a4": canvas_test.SECOND_TRY,
    }
    assert printer.loaded == [0, 1, 1, 2, 3, 3]


def test_a_tray_loaded_by_hand_is_seen_through() -> None:
    printer = FakePrinter(a4="not taken")
    printer.second_try = {"a4"}
    assert printer.run(lambda: printer.client.load_tray(3)) == 0
    assert printer.loaded == [3, 3]
    # one tray is not a test of the Canvas
    assert printer.result == ("not_tested", {"a4": canvas_test.SECOND_TRY})


def test_a_load_that_fails_does_not_leave_the_nozzle_hot() -> None:
    printer = FakePrinter(a1="never")
    printer.client.set_target_nozzle_temp = AsyncMock()
    assert printer.run(lambda: printer.client.load_tray(0)) == 0
    assert printer.result[1] == {"a1": "filament_not_fed"}
    printer.client.set_target_nozzle_temp.assert_awaited_once_with(0)


def test_nobody_answers_for_a_load_that_was_refused() -> None:
    printer = FakePrinter(a1="refused")
    assert printer.run(lambda: printer.client.load_tray(0)) != 0
    assert printer.loaded == [0]
    assert printer.result[1] == {}


def test_loading_the_tray_that_failed_puts_the_test_right() -> None:
    printer = FakePrinter(empty=(3,), a1="never")
    assert printer.test()[0] == "failed"
    printer.trouble = {}
    printer.run(lambda: printer.client.load_tray(0))
    assert printer.result == (
        "passed",
        {"a1": "ok", "a2": "ok", "a3": "ok", "a4": "empty"},
    )


def test_a_print_resumed_at_the_printer_is_left_alone() -> None:
    """The fault of a print that goes on is not the one of the load before it."""
    printer = FakePrinter(a1="silent")
    printer.client.printer_data.status.stage = CC2Stage.PRINTING
    printer.run(lambda: printer.client.load_tray(0))
    assert printer.loaded == [0]
    assert printer.result[1] == {}


@pytest.mark.parametrize("order", ["load_tray", "unload_tray"])
def test_not_during_the_test(order: str) -> None:
    printer = FakePrinter()
    printer.client.printer_data.canvas_test_state = "running"
    with pytest.raises(ElegooCommandRefusedError, match="already"):
        asyncio.run(getattr(printer.client, order)(0))
    assert asyncio.run(printer.client.print_start("a.gcode")) == 1009
    assert printer.orders == []


def _started(printer: FakePrinter) -> list[dict]:
    calls = printer.client._send_command.await_args_list
    return [call.args[1] for call in calls if call.args[0] == CC2_CMD_START_PRINT]


def test_a_print_starts_once_its_trays_fed() -> None:
    printer = FakePrinter(a2="never")
    client = printer.client
    assert (
        printer.run(
            lambda: client.print_once_checked(
                "two.gcode",
                tool_map={0: 0, 3: 2},
                bed_leveling=False,
                timelapse=False,
                plate_side="B",
            )
        )
        == 0
    )
    # A2 does not feed, and is not needed
    assert printer.loaded == [0, 2]
    assert printer.result == ("passed", {"a1": "ok", "a3": "ok"})
    (sent,) = _started(printer)
    assert sent["filename"] == "two.gcode"
    assert sent["config"] == {
        "slot_map": [
            {"t": 0, "canvas_id": 0, "tray_id": 0},
            {"t": 3, "canvas_id": 0, "tray_id": 2},
        ],
        "printer_check": False,
        "delay_video": False,
        "print_layout": "B",
    }
    assert client.printer_data.canvas_test_file is None


def test_a_print_does_not_start_on_a_tray_that_does_not_feed() -> None:
    printer = FakePrinter(a2="never")
    client = printer.client
    client.set_target_nozzle_temp = AsyncMock()
    printer.run(lambda: client.print_once_checked("one.gcode", tray_id=1))
    assert printer.result == ("failed", {"a2": "filament_not_fed"})
    assert _started(printer) == []
    assert client.printer_data.canvas_test_file == "one.gcode"
    client.set_target_nozzle_temp.assert_awaited_once_with(0)
    # a test of the Canvas is not about that file any more
    printer.trouble = {}
    printer.test()
    assert client.printer_data.canvas_test_file is None


def test_every_tray_when_the_printer_picks_it() -> None:
    printer = FakePrinter(empty=(3,))
    printer.run(lambda: printer.client.print_once_checked("any.gcode"))
    assert printer.loaded == [0, 1, 2]
    assert len(_started(printer)) == 1


def test_an_empty_tray_stops_it_before_anything_moves() -> None:
    printer = FakePrinter(empty=(3,))
    with pytest.raises(ElegooCommandRefusedError, match="no filament in tray A4"):
        asyncio.run(
            printer.client.print_once_checked("two.gcode", tool_map={0: 0, 1: 3})
        )
    assert printer.orders == []
    assert printer.client.printer_data.canvas_test_state == "not_tested"


@pytest.mark.parametrize("answer", [1009, None])
def test_a_print_that_the_printer_refuses_after_all(answer: int | None) -> None:
    """No print, and the file is still there to say which one."""
    printer = FakePrinter()
    printer.client.print_start = AsyncMock(
        return_value=answer,
        side_effect=None if answer else ElegooPrinterNotConnectedError,
    )
    printer.run(lambda: printer.client.print_once_checked("a.gcode", tray_id=0))
    assert printer.client.printer_data.canvas_test_file == "a.gcode"


def test_the_sensor_names_the_file_that_waits() -> None:
    (sensor,) = PRINTER_STATUS_CC2_CANVAS_TEST
    entity = Mock()
    entity.coordinator.data = None
    assert sensor.extra_attributes(entity) == {}
    printer = FakePrinter(a2="never")
    printer.run(lambda: printer.client.print_once_checked("one.gcode", tray_id=1))
    entity.coordinator.data = printer.client.printer_data
    assert sensor.extra_attributes(entity) == {
        "a2": "filament_not_fed",
        "print_file": "one.gcode",
    }
