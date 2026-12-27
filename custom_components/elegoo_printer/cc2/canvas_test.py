"""
Try every tray of the Canvas, one after the other.

A tray that does not feed shows up in the middle of a print, hours later. This
finds it before: each tray that has filament is loaded to the head, as the
printer does during a colour change, and the last one is taken back out.
"""

from __future__ import annotations

import asyncio
import contextlib
from enum import StrEnum
from typing import TYPE_CHECKING

from custom_components.elegoo_printer.sdcp.exceptions import (
    PRINT_TRANSPORT_ERRORS,
    ElegooCommandRefusedError,
)

from .diagnosis import CC2Fault, fault_of

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from .client import ElegooCC2Client

TRAYS = 4
POLL_SECONDS = 2
# Elegoo's own page gives the printer this long to load a tray
TRAY_SECONDS = 300
# At rest, but not with the filament where it should be: the Canvas may say so late
SETTLE_SECONDS = 20
# Seen by the sensor of the head, then given up: the extruder did not take it
NOT_TAKEN = "not_taken"


class CanvasTest(StrEnum):
    """How the test went."""

    NOT_TESTED = "not_tested"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"


class CanvasTester:
    """Runs the test, and remembers what became of each tray."""

    def __init__(self, client: ElegooCC2Client) -> None:
        """Test the trays of one printer."""
        self._client = client

    @property
    def state(self) -> CanvasTest:
        """How the test is going."""
        return CanvasTest(self._client.printer_data.canvas_test_state)

    @state.setter
    def state(self, state: CanvasTest) -> None:
        self._client.printer_data.canvas_test_state = state.value

    @property
    def trays(self) -> dict[str, str]:
        """
        What became of each tray, by its name (a1-a4).

        "ok", "empty", "waiting", "loading", "not_tested" after a tray that left
        the printer stuck, "not_taken" when it reached the head for nothing,
        "no_answer", or the CC2Fault it ended with.
        """
        return self._client.printer_data.canvas_test_trays

    async def run(self) -> None:
        """Load each tray in turn; never raises."""
        client = self._client
        self.state = CanvasTest.RUNNING
        filled = []
        for tray_id in range(TRAYS):
            tray = client.tray(tray_id)
            full = tray is not None and tray.status != 0
            self.trays[_name(tray_id)] = "waiting" if full else "empty"
            if full:
                filled.append(tray_id)
        cold = not client.printer_data.status.temp_target_nozzle
        try:
            await self._try(filled)
            if cold:
                await self._cool()
        finally:
            # Also when it was cut short: what was not tried did not pass.
            for name, result in self.trays.items():
                if result in ("waiting", "loading"):
                    self.trays[name] = "not_tested"
            passed = filled and all(self.trays[_name(t)] == "ok" for t in filled)
            self.state = CanvasTest.PASSED if passed else CanvasTest.FAILED

    async def _try(self, filled: list[int]) -> None:
        # Out first: a tray that is at the head already would pass without moving.
        loaded = self._client.active_tray_id
        if loaded is not None and not await self._take_out(loaded):
            return
        loaded = None
        for tray_id in filled:
            self.trays[_name(tray_id)] = "loading"
            result = await self._move(self._client.load_tray(tray_id), tray_id)
            self.trays[_name(tray_id)] = result
            if result == "ok":
                loaded = tray_id
        # Leave the head as a finished print does: empty.
        if loaded is not None:
            await self._take_out(loaded)

    async def _cool(self) -> None:
        """Turn the nozzle off: the printer leaves it hot after a tray that fails."""
        if self._client.is_idle and self._client.printer_data.status.temp_target_nozzle:
            with contextlib.suppress(*PRINT_TRANSPORT_ERRORS):
                await self._client.set_target_nozzle_temp(0)

    async def _take_out(self, tray_id: int) -> bool:
        """Take the filament of a tray out of the head; note it if it stays."""
        if self._client.active_tray_id is None:
            return True
        result = await self._move(self._client.unload_tray(), None)
        if result not in ("ok", "not_tested"):
            self.trays[_name(tray_id)] = result
        return result == "ok"

    async def _move(self, order: Awaitable[int], target: int | None) -> str:
        """Send an order, and wait for the tray it should leave at the head."""
        before = self._codes()
        try:
            code = await order
        except ElegooCommandRefusedError:
            # Still busy with the tray before, which did not feed
            return "not_tested"
        except PRINT_TRANSPORT_ERRORS:
            return "no_answer"
        if code != 0:
            # The fault it raised says more than its answer
            new = [fault for fault in self._codes() if fault not in before]
            return fault_of([*new, code]).value
        return await self._arrival(target, before)

    async def _arrival(self, target: int | None, before: tuple[int, ...]) -> str:
        """Wait until that tray is at the head, or something says it will not be."""
        at_rest = 0
        emptied = reached = False
        for _ in range(TRAY_SECONDS // POLL_SECONDS):
            # The filament of the tray before may still be there at first
            at_head = self._client.printer_data.status.filament_at_toolhead
            emptied |= at_head is False
            reached |= emptied and at_head is True
            if self._client.is_idle:
                await self._ask()
                if self._client.active_tray_id == target:
                    return "ok"
                at_rest += POLL_SECONDS
            # A fault that was there before is the one of another tray.
            fault = fault_of(self._codes())
            if fault is not CC2Fault.NONE and self._codes() != before:
                return fault.value
            if at_rest > SETTLE_SECONDS:
                if target is None:
                    return CC2Fault.FILAMENT_NOT_UNLOADING.value
                return NOT_TAKEN if reached else CC2Fault.FILAMENT_NOT_FED.value
            await asyncio.sleep(POLL_SECONDS)
        return "no_answer"

    async def _ask(self) -> None:
        """Ask which tray is at the head: the Canvas does not say it by itself."""
        try:
            await self._client.get_canvas_status()
        except PRINT_TRANSPORT_ERRORS:
            return

    def _codes(self) -> tuple[int, ...]:
        return tuple(self._client.printer_data.status.fault_codes or ())


def _name(tray_id: int) -> str:
    return f"a{tray_id + 1}"
