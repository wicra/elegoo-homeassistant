"""
The prints a Centauri Carbon 2 remembers (method 1036), and their videos.

The printer's clock is not synchronised on a LAN-only printer: its times order
the prints and give their duration, and must not be compared with ours.
See "Timelapse Videos over LAN" in docs/CC2_PROTOCOL.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from .const import CC2_TASK_STATUS_RESULTS


class CC2Timelapse(StrEnum):
    """What became of the pictures taken during a print."""

    NONE = "none"
    # Pictures only: the printer has not made a video of them
    PICTURES = "pictures"
    READY = "ready"


def _number(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


@dataclass(frozen=True, slots=True)
class CC2PrintTask:
    """One print of the printer's history."""

    task_id: str
    file_name: str
    begin_time: int
    end_time: int
    # "complete", "stopped", or None when the printer did not say
    result: str | None
    timelapse: CC2Timelapse
    timelapse_url: str
    timelapse_seconds: int

    @property
    def name(self) -> str:
        """Return the name of the file, without its extension."""
        return self.file_name.removesuffix(".gcode")

    @property
    def minutes(self) -> int:
        """Return how long it took."""
        return max(0, round((self.end_time - self.begin_time) / 60))

    @property
    def began(self) -> datetime | None:
        """Return when it began, by the printer's clock."""
        return datetime.fromtimestamp(self.begin_time, UTC) if self.begin_time else None

    def as_dict(self) -> dict[str, Any]:
        """Return it as shown to the user."""
        return {
            "name": self.name,
            "result": self.result,
            "began": self.began.isoformat() if self.began else None,
            "minutes": self.minutes,
            "timelapse": self.timelapse.value,
            "task_id": self.task_id,
        }


def _timelapse(status: int, url: str) -> CC2Timelapse:
    """Trust the status only with the address that goes with it."""
    if status == 2 and url.startswith("video/"):  # noqa: PLR2004
        return CC2Timelapse.READY
    if status == 1 and url.startswith("picture/"):
        return CC2Timelapse.PICTURES
    return CC2Timelapse.NONE


def read_storage(answer: Any) -> dict[str, int]:
    """Read how full the storage is (method 1048), nothing when it does not say."""
    if not isinstance(answer, dict):
        return {}
    # Firmware 02.01.01.04 answers for every storage at once, under "internal"
    # and "usb", and leaves out what is free.
    if isinstance(answer.get("internal"), dict):
        answer = answer["internal"]
    total, free, used = (
        _number(answer.get(key)) for key in ("total_bytes", "free_bytes", "used_bytes")
    )
    if total <= 0 or (free <= 0 and used <= 0):
        return {}
    return {
        "total_bytes": total,
        "free_bytes": total - used if answer.get("free_bytes") is None else free,
        "used_bytes": total - free if answer.get("used_bytes") is None else used,
    }


def read_print_tasks(result: Any) -> list[CC2PrintTask]:
    """Read the reply to method 1036, the latest print first."""
    rows = result.get("history_task_list") if isinstance(result, dict) else None
    tasks = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not row.get("task_id"):
            continue
        url = str(row.get("time_lapse_video_url") or "")
        tasks.append(
            CC2PrintTask(
                task_id=str(row["task_id"]),
                file_name=str(row.get("task_name") or ""),
                begin_time=_number(row.get("begin_time")),
                end_time=_number(row.get("end_time")),
                result=CC2_TASK_STATUS_RESULTS.get(row.get("task_status")),
                timelapse=_timelapse(_number(row.get("time_lapse_video_status")), url),
                timelapse_url=url,
                timelapse_seconds=_number(row.get("time_lapse_video_duration")),
            )
        )
    return sorted(tasks, key=lambda task: task.begin_time, reverse=True)
