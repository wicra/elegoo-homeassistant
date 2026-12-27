"""Tests for the history of the prints and what is left on the spools."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest

from custom_components.elegoo_printer import print_log
from custom_components.elegoo_printer.cc2.history import read_print_tasks
from custom_components.elegoo_printer.number import ElegooSpoolNumber
from custom_components.elegoo_printer.print_log import PrintLog
from custom_components.elegoo_printer.sdcp.models.printer import FileFilamentData

if TYPE_CHECKING:
    from collections.abc import Callable
    from unittest.mock import MagicMock

COLORS = ("#000000", "#FFFFFF", "#7C4C00", "#D2C5A3")


@pytest.fixture
def new_log(monkeypatch: pytest.MonkeyPatch) -> Callable[[], PrintLog]:
    """Build logs that share what is saved, as after a restart."""
    saved: dict[str, str] = {}

    class FakeStore:
        def __init__(self, _hass: object, _version: int, key: str) -> None:
            """Save under a key."""
            self._key = key

        async def async_load(self) -> Any:
            return json.loads(saved[self._key]) if self._key in saved else None

        async def async_save(self, data: Any) -> None:
            saved[self._key] = json.dumps(data)

        async def async_remove(self) -> None:
            saved.clear()

    monkeypatch.setattr(print_log, "Store", FakeStore)
    return lambda: PrintLog(None, "entry")  # type: ignore[arg-type]


def _task(task_id: str, status: int = 1, begin: int = 1000) -> dict[str, Any]:
    return {
        "task_id": task_id,
        "task_name": f"{task_id}.gcode",
        "begin_time": begin,
        "end_time": begin + 600,
        "task_status": status,
    }


class FakeClient:
    """What the log reads of a client."""

    def __init__(self, *, canvas: bool = True) -> None:
        """Begin at rest."""
        self.printer = SimpleNamespace(has_canvas=canvas)
        self.is_idle = True
        self.active_tray_id: int | None = None
        self.printer_data = SimpleNamespace(
            status=SimpleNamespace(
                print_info=SimpleNamespace(filename="", current_layer=0)
            ),
            print_tasks=[],
            gcode_filament_data=None,
            file_list={},
        )

    def tray(self, tray_id: int) -> SimpleNamespace:
        return SimpleNamespace(filament_color=COLORS[tray_id], filament_name="PLA")

    def history(self, *tasks: dict[str, Any]) -> None:
        self.printer_data.print_tasks = read_print_tasks(
            {"history_task_list": list(tasks)}
        )

    def printing(self, filename: str, layer: int, tray: int | None = None) -> None:
        self.is_idle = False
        self.active_tray_id = tray
        info = self.printer_data.status.print_info
        info.filename, info.current_layer = filename, layer

    def ended(
        self, task_id: str, grams: list[float], result: str, usage: str | None
    ) -> None:
        self.is_idle = True
        self.printer_data.status.print_info.filename = ""
        self.printer_data.gcode_filament_data = FileFilamentData(
            filename=f"{task_id}.gcode",
            per_slot_grams=grams,
            task_id=task_id,
            print_result=result,
            usage=usage,
        )


async def test_prints_are_kept_longer_than_by_the_printer(
    new_log: Callable[[], PrintLog],
) -> None:
    """The printer forgets, or is told to; the log does not."""
    log, client = new_log(), FakeClient()
    client.history(_task("a"), _task("b", 2, 5000), _task("running", 0, 9000))
    await log.async_update(client)
    assert [(p["name"], p["result"]) for p in log.prints] == [
        ("b", "stopped"),
        ("a", "complete"),
    ]
    # When these ended is only known by the printer's clock
    assert not any("ended" in p for p in log.prints)

    client.history(_task("c", 1, 20))
    await log.async_update(client)

    again = new_log()
    await again.async_load()
    assert [p["name"] for p in again.prints] == ["c", "b", "a"]
    assert again.prints[0]["ended"]
    assert again.prints[0]["minutes"] == 10


async def test_a_print_is_taken_off_its_spools_once(
    new_log: Callable[[], PrintLog],
) -> None:
    """Each filament off the tray it was given when it was started."""
    log, client = new_log(), FakeClient()
    await log.async_set_remaining(1, 500)
    await log.async_set_remaining(2, 5)
    log.started("a.gcode", {0: 1, 1: 2, 2: 3})
    client.printing("a.gcode", 1)
    await log.async_update(client)
    log = new_log()
    await log.async_load()  # Home Assistant restarts meanwhile

    client.ended("a", [10.04, 8.0, 1.0], "complete", None)
    await log.async_update(client)
    assert log.remaining == {1: 500, 2: 5}

    client.ended("a", [10.04, 8.0, 1.0], "complete", "whole_print")
    for _ in range(3):
        await log.async_update(client)
    log = new_log()
    await log.async_load()
    client.history(_task("a"))
    await log.async_update(client)

    # Never below nothing, and what nobody weighed stays unknown
    assert log.remaining == {1: 490.0, 2: 0.0}
    assert len(log.prints) == 1
    assert [(u["tray"], u["grams"], u["color"]) for u in log.prints[0]["used"]] == [
        (1, 10.0, COLORS[1]),
        (2, 8.0, COLORS[2]),
        (3, 1.0, COLORS[3]),
    ]


async def test_a_stopped_print_counts_for_what_it_used(
    new_log: Callable[[], PrintLog],
) -> None:
    """Not for what was planned."""
    log, client = new_log(), FakeClient()
    await log.async_set_remaining(3, 100)
    client.printing("a.gcode", 5, tray=3)
    await log.async_update(client)
    client.ended("a", [50.0], "stopped", "planned")
    await log.async_update(client)
    assert log.remaining == {3: 100}

    client.ended("a", [12.5], "stopped", "until_stop")
    await log.async_update(client)
    # Sliced for the first tool, fed from the tray that was at the head
    assert log.remaining == {3: 87.5}
    assert log.prints[0]["result"] == "stopped"


async def test_the_tray_of_the_last_print_is_not_the_one_of_the_next(
    new_log: Callable[[], PrintLog],
) -> None:
    """Until it prints, the head still holds the filament of before."""
    log, client = new_log(), FakeClient()
    client.printing("a.gcode", 0, tray=0)
    await log.async_update(client)
    client.printing("a.gcode", 4, tray=2)
    await log.async_update(client)

    assert log.trays_of("a.gcode", [0]) == {0: 2}
    # Not known: the slicer's own order
    assert log.trays_of("b.gcode", [0, 3, 7]) == {0: 0, 3: 3}


async def test_without_a_canvas_there_is_one_spool(
    new_log: Callable[[], PrintLog],
) -> None:
    """Whatever the tool the file was sliced for."""
    log, client = new_log(), FakeClient(canvas=False)
    await log.async_set_remaining(0, 300)
    client.ended("a", [0.0, 0.0, 25.0], "complete", "whole_print")
    await log.async_update(client)

    assert log.remaining == {0: 275.0}
    assert log.prints[0]["used"][0]["tray"] is None


async def test_colours_of_a_print(new_log: Callable[[], PrintLog]) -> None:
    """The spools of the running one, those it had for a past one."""
    log, client = new_log(), FakeClient()
    client.printer_data.file_list = {
        "a.gcode": SimpleNamespace(filaments=[{"t": 0, "color": "#123456"}])
    }
    assert log.colors_of(client, "a.gcode") == {0: "#123456"}
    log.started("a.gcode", {0: 2})
    assert log.colors_of(client, "a.gcode") == {0: COLORS[2]}
    client.ended("a", [3.0], "complete", "whole_print")
    await log.async_update(client)
    client.tray = lambda _tray: None  # type: ignore[method-assign]
    assert log.colors_of(client, "a.gcode") == {0: COLORS[2]}


async def test_weight_is_an_entity(
    new_log: Callable[[], PrintLog], entry: SimpleNamespace, hass: MagicMock
) -> None:
    """It can be read and put right, also while the printer is off."""
    log = new_log()
    coordinator = entry.runtime_data.coordinator
    coordinator.generate_unique_id = lambda key: f"id_{key}"
    spool = ElegooSpoolNumber(coordinator, log, 2)
    spool.hass = hass
    spool.async_write_ha_state = lambda: None

    assert spool.unique_id == "id_spool_remaining_a3"
    assert spool.available
    assert spool.native_value is None
    await spool.async_set_native_value(812.34)
    assert spool.native_value == 812.3
    assert ElegooSpoolNumber(coordinator, log, None).unique_id == "id_spool_remaining"

    await log.async_set_remaining(2, None)
    assert spool.native_value is None
    await log.async_remove()
