"""
Load the trays of the Canvas, and find out whether they really feed.

The printer takes the order and says no more: a tray that does not feed shows up
in the middle of a print, hours later. The test finds it before: each tray that
has filament is loaded to the head, as the printer does during a colour change,
and the last one is taken back out. A tray that fails is tried once more, which
is often enough, and the nozzle is not left hot after one that does not feed.
"""

from __future__ import annotations

import asyncio
import contextlib
from enum import StrEnum
from typing import TYPE_CHECKING

from custom_components.elegoo_printer.const import LOGGER
from custom_components.elegoo_printer.sdcp.exceptions import (
    PRINT_TRANSPORT_ERRORS,
    ElegooCommandRefusedError,
)

from .diagnosis import CC2Fault, CC2Stage, fault_of

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Collection, Coroutine

    from .client import ElegooCC2Client

TRAYS = 4
POLL_SECONDS = 2
# Elegoo's own page gives the printer this long to load a tray
TRAY_SECONDS = 300
# At rest, but not with the filament where it should be: the Canvas may say so late
SETTLE_SECONDS = 20
START_SECONDS = 6
OK = "ok"
# Fed at the second try only: it works, but the filament or its path needs a look
SECOND_TRY = "second_try"
# Seen by the sensor of the head, then given up: the extruder did not take it
NOT_TAKEN = "not_taken"
_FED = (OK, SECOND_TRY)
_NOT_YET = ("waiting", "loading")
# What a second try can put right
_WORTH_A_RETRY = (
    NOT_TAKEN,
    CC2Fault.FILAMENT_NOT_FED.value,
    CC2Fault.FILAMENT_NOT_EXTRUDING.value,
    CC2Fault.FILAMENT_NOT_UNLOADING.value,
)
# Resumed at the printer: whatever comes next is no longer about this load
_PRINT_GOES_ON = (CC2Stage.RESUMING, CC2Stage.PRINTING, CC2Stage.LEVELING)


class CanvasTest(StrEnum):
    """How the test went."""

    NOT_TESTED = "not_tested"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"


class CanvasTester:
    """Loads trays, and remembers what became of each."""

    def __init__(self, client: ElegooCC2Client) -> None:
        """Test the trays of one printer."""
        self._client = client
        self._task: asyncio.Task | None = None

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

        "ok", "second_try", "empty", "waiting", "loading", "not_tested" after a
        tray that left the printer stuck, "not_taken" when it reached the head
        for nothing, "no_answer", or the CC2Fault it ended with.
        """
        return self._client.printer_data.canvas_test_trays

    def start(
        self,
        trays: Collection[int] | None = None,
        then: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        """
        Try every tray that has filament, or those asked for, in the background.

        ``then`` is called once all of them fed, and not at all otherwise.
        """
        self.require_free()
        self._client.printer_data.canvas_test_file = None
        # Set here, so that a second press finds it running
        self.state = CanvasTest.RUNNING
        self._go(self._run(trays, then))

    async def load(self, tray_id: int) -> int:
        """
        Load one tray, and see it through in the background.

        Returns the printer's answer to the order, as ``feed_tray`` does.
        """
        self.require_free()
        cold, before = self._cold, self._codes()
        code = await self._client.feed_tray(tray_id)
        if code == 0:
            self._go(self._follow(tray_id, before, cold=cold))
        return code

    def require_free(self) -> None:
        """Refuse an order that would work against the test."""
        if self.state is CanvasTest.RUNNING:
            msg = "The Canvas is being tested already"
            raise ElegooCommandRefusedError(msg)

    def leave(self) -> None:
        """Stop following: the user, or the end of the connection, took over."""
        # The print that a test starts leaves it, from inside
        if self._task is not None and self._task is not asyncio.current_task():
            self._task.cancel()
            self._task = None

    async def finished(self) -> None:
        """Wait for what runs in the background, if anything does."""
        if self._task is not None:
            await self._task

    def _go(self, work: Coroutine[None, None, None]) -> None:
        self.leave()
        self._task = asyncio.create_task(work)

    async def _run(
        self,
        trays: Collection[int] | None,
        then: Callable[[], Awaitable[None]] | None,
    ) -> None:
        """Load each tray in turn."""
        filled = []
        self.trays.clear()
        for tray_id in range(TRAYS):
            tray = self._client.tray(tray_id)
            if trays is not None and tray_id not in trays:
                continue
            full = tray is not None and tray.status != 0
            self.trays[_name(tray_id)] = "waiting" if full else "empty"
            if full:
                filled.append(tray_id)
        cold = self._cold
        fed = False
        try:
            await self._try(filled)
            # A tray that was asked for and has nothing to feed is a failure too.
            wanted = filled if trays is None else trays
            fed = bool(wanted) and all(self.trays.get(_name(t)) in _FED for t in wanted)
            if cold and not (fed and then):
                await self._cool()
        finally:
            # Also when it was cut short: what was not tried did not pass.
            for name, result in self.trays.items():
                if result in _NOT_YET:
                    self.trays[name] = "not_tested"
            self.state = CanvasTest.PASSED if fed else CanvasTest.FAILED
        if fed and then:
            await then()

    async def _try(self, filled: list[int]) -> None:
        # Out first: a tray that is at the head already would pass without moving.
        loaded = self._client.active_tray_id
        if loaded is not None and not await self._take_out(loaded):
            return
        loaded = None
        for tray_id in filled:
            self.trays[_name(tray_id)] = "loading"
            before = self._codes()
            result = await self._move(self._client.feed_tray(tray_id), tray_id)
            result = await self._again(tray_id, result, before)
            self.trays[_name(tray_id)] = result
            if result in _FED:
                loaded = tray_id
        # Leave the head as a finished print does: empty.
        if loaded is not None:
            await self._take_out(loaded)

    async def _follow(
        self, tray_id: int, before: tuple[int, ...], *, cold: bool
    ) -> None:
        """Say what became of a tray that was loaded by hand."""
        name = _name(tray_id)
        self.trays.pop(name, None)
        # The tray at the head can be loaded again: let the printer begin
        for _ in range(START_SECONDS // POLL_SECONDS):
            if not self._client.can_change_filament:
                break
            await asyncio.sleep(POLL_SECONDS)
        result = await self._arrival(tray_id, before)
        result = await self._again(tray_id, result, before)
        if result != "no_answer":
            self.trays[name] = result
        if self.state is not CanvasTest.NOT_TESTED:
            # Loading the tray that failed again is how a test is put right.
            good = all(r in (*_FED, "empty") for r in self.trays.values())
            self.state = CanvasTest.PASSED if good else CanvasTest.FAILED
        if cold and result not in _FED:
            await self._cool()

    async def _again(self, tray_id: int, result: str, before: tuple[int, ...]) -> str:
        """Load a tray that did not feed a second time, and return the outcome."""
        if result not in _WORTH_A_RETRY or not await self._at_rest():
            return result
        LOGGER.debug("Canvas tray %d: %s, trying once more", tray_id, result)
        second = await self._move(self._client.feed_tray(tray_id), tray_id, before)
        return SECOND_TRY if second == OK else result

    async def _at_rest(self) -> bool:
        """Give the printer time to end a load that failed."""
        for _ in range(SETTLE_SECONDS // POLL_SECONDS):
            if self._client.can_change_filament:
                return True
            await asyncio.sleep(POLL_SECONDS)
        return False

    @property
    def _cold(self) -> bool:
        return not self._client.printer_data.status.temp_target_nozzle

    async def _cool(self) -> None:
        """Turn the nozzle off: the printer leaves it hot after a tray that fails."""
        if self._client.is_idle and not self._cold:
            with contextlib.suppress(*PRINT_TRANSPORT_ERRORS):
                await self._client.set_target_nozzle_temp(0)

    async def _take_out(self, tray_id: int) -> bool:
        """Take the filament of a tray out of the head; note it if it stays."""
        if self._client.active_tray_id is None:
            return True
        result = await self._move(self._client.pull_tray(), None)
        if result not in (OK, "not_tested"):
            self.trays[_name(tray_id)] = result
        return result == OK

    async def _move(
        self,
        order: Awaitable[int],
        target: int | None,
        before: tuple[int, ...] | None = None,
    ) -> str:
        """Send an order, and wait for the tray it should leave at the head."""
        if before is None:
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
            if self._client.can_change_filament:
                await self._ask()
                if self._client.active_tray_id == target:
                    return OK
                at_rest += POLL_SECONDS
            else:
                at_rest = 0
            # A fault that was there before is the one of another tray.
            fault = fault_of(self._codes())
            if fault is not CC2Fault.NONE and self._codes() != before:
                return fault.value
            if self._client.printer_data.status.stage in _PRINT_GOES_ON:
                break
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
