"""
What was printed, with how much of which spool.

A Centauri Carbon 2 remembers its last prints, but not what they used, nor what
is left of a spool. Both are kept here, in Home Assistant's own storage: a print
that ended gets the weight the slicer gave for each filament, or what was used by
the layer it stopped at, and that weight is taken off the spool in its tray.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .gcode import USAGE_UNTIL_STOP, USAGE_WHOLE_PRINT

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .cc2.client import ElegooCC2Client
    from .sdcp.models.printer import FileFilamentData

_STORAGE_VERSION = 1
KEPT = 300
TRAYS = 4


class PrintLog:
    """The prints and the spools of one printer."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Keep them for one config entry."""
        self._store: Store[dict[str, Any]] = Store(
            hass, _STORAGE_VERSION, f"{DOMAIN}.{entry_id}.prints"
        )
        # The latest first
        self.prints: list[dict[str, Any]] = []
        # Grams left on the spool of a tray (0-3), once the user gave them
        self.remaining: dict[int, float] = {}
        # Which tray each filament of the running print comes from, if known
        self._started: dict[str, Any] = {}
        self._changed = False

    async def async_load(self) -> None:
        """Pick up what was kept."""
        saved = await self._store.async_load()
        if not isinstance(saved, dict):
            return
        self.prints = [p for p in saved.get("prints", []) if isinstance(p, dict)]
        self.remaining = {
            int(tray): float(grams)
            for tray, grams in (saved.get("remaining") or {}).items()
        }
        self._started = saved.get("started") or {}

    async def async_remove(self) -> None:
        """Forget everything: the printer is being removed."""
        await self._store.async_remove()

    async def async_set_remaining(self, tray: int, grams: float | None) -> None:
        """Take the user's word for what is left on a spool."""
        if grams is None:
            self.remaining.pop(tray, None)
        else:
            self.remaining[tray] = round(grams, 1)
        await self._save()

    async def _save(self) -> None:
        self._changed = False
        await self._store.async_save(
            {
                "prints": self.prints,
                "remaining": {str(k): v for k, v in self.remaining.items()},
                "started": self._started,
            }
        )

    def started(self, filename: str, trays: dict[int, int] | None) -> None:
        """Remember which tray (0-3) each tool of a print was given."""
        self._started = {
            "filename": filename,
            "trays": {str(tool): tray for tool, tray in (trays or {}).items()},
        }
        self._changed = True

    def trays_of(self, filename: str, tools: list[int]) -> dict[int, int]:
        """
        Return the tray each tool of a print is fed from, as far as is known.

        The printer does not say. A print that was started from here told it. For
        another one, the tray at the head tells for a single filament, and the
        slicer gives several the order of the trays.
        """
        known = self._started if self._started.get("filename") == filename else {}
        given = known.get("trays") or {}
        at_head = known.get("at_head")
        if not given and len(tools) == 1 and at_head is not None:
            return {tools[0]: at_head}
        return {
            tool: given.get(str(tool), tool)
            for tool in tools
            if given.get(str(tool), tool) < TRAYS
        }

    def colors_of(self, client: ElegooCC2Client, filename: str) -> dict[int, str]:
        """Return the colour of each tool of a print, from its spools."""
        file = client.printer_data.file_list.get(filename)
        # What the slicer was set to, for want of better
        colors = {one["t"]: one["color"] for one in file.filaments} if file else {}
        if self._started.get("filename") == filename:
            for tool, tray_id in self.trays_of(filename, sorted(colors) or [0]).items():
                tray = client.tray(tray_id)
                if tray is not None and tray.filament_color:
                    colors[tool] = tray.filament_color
            return colors
        latest = next((p for p in self.prints if p.get("file") == filename), {})
        for one in latest.get("used", []):
            if one["color"]:
                colors[one["tool"]] = one["color"]
        return colors

    async def async_update(self, client: ElegooCC2Client) -> None:
        """Take in what the printer says now."""
        self._watch(client)
        self._take_history(client)
        data = client.printer_data.gcode_filament_data
        if data is not None:
            self._take_usage(client, data)
        if self._changed:
            await self._save()

    def _watch(self, client: ElegooCC2Client) -> None:
        """Note the tray a print is fed from."""
        status = client.printer_data.status
        filename = status.print_info.filename
        if client.is_idle or not filename:
            return
        if self._started.get("filename") != filename:
            self._started = {"filename": filename}
            self._changed = True
        at_head = client.active_tray_id
        # Only once it prints: before, the tray of the last print is at the head
        if (
            at_head is not None
            and (status.print_info.current_layer or 0) > 1
            and self._started.get("at_head") != at_head
        ):
            self._started["at_head"] = at_head
            self._changed = True

    def _take_history(self, client: ElegooCC2Client) -> None:
        known = {one["task_id"]: one for one in self.prints}
        first = not self.prints
        for task in reversed(client.printer_data.print_tasks):
            if task.result is None:
                # Still running, or lost: it is not over
                continue
            row = {
                "name": task.name,
                "result": task.result,
                "minutes": task.minutes,
                "began": task.began.isoformat() if task.began else None,
            }
            one = known.get(task.task_id)
            if one is None:
                one = {"task_id": task.task_id}
                if not first:
                    # The printer's clock may be wrong, this one is not
                    one["ended"] = _now()
                self.prints.insert(0, one)
                known[task.task_id] = one
            if any(one.get(key) != value for key, value in row.items()):
                one.update(row)
                self._changed = True
        del self.prints[KEPT:]

    def _take_usage(self, client: ElegooCC2Client, data: FileFilamentData) -> None:
        """Note what a print used, once, and take it off the spools."""
        if (
            not data.task_id
            or not data.print_result
            or data.usage not in (USAGE_WHOLE_PRINT, USAGE_UNTIL_STOP)
            or not any(data.per_slot_grams)
        ):
            return
        one = next((p for p in self.prints if p["task_id"] == data.task_id), None)
        if one is not None and "used" in one:
            return
        if one is None:
            name = (data.filename or "").removesuffix(".gcode")
            one = {"task_id": data.task_id, "name": name, "ended": _now()}
            self.prints.insert(0, one)
        one["result"] = one.get("result") or data.print_result
        one["file"] = data.filename
        grams = {
            tool: weight for tool, weight in enumerate(data.per_slot_grams) if weight
        }
        trays = self.trays_of(data.filename or "", list(grams))
        one["used"] = []
        for tool, weight in grams.items():
            tray = trays.get(tool)
            if not client.printer.has_canvas:
                tray = None
            spool = client.tray(tray) if tray is not None else None
            one["used"].append(
                {
                    "tool": tool,
                    "tray": tray,
                    "grams": round(weight, 1),
                    "color": spool.filament_color if spool else None,
                    "name": spool.filament_name if spool else None,
                }
            )
            # Without a Canvas there is one spool, and it is the first
            holder = tray if client.printer.has_canvas else 0
            if holder in self.remaining:
                left = max(0.0, self.remaining[holder] - weight)
                self.remaining[holder] = round(left, 1)
        # The next print of the same file may be fed from other trays
        self._started = {}
        self._changed = True


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
