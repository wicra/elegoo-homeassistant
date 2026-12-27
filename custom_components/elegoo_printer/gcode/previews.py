"""
Keep a light copy of the latest files of a printer, to draw them in 3D.

A Centauri Carbon 2 does not serve its files while it prints, which is when one
wants to see them. So a copy (gcode/preview.py) is made beforehand: of a file
that goes through Home Assistant, of the latest files while the printer is at
rest, and of a file right before Home Assistant starts it. The copies are in
``<config>/elegoo_printer/<entry id>``; losing them loses nothing.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from homeassistant.helpers.storage import Store

from custom_components.elegoo_printer.const import DOMAIN, LOGGER

from .parser import TAIL_SIZE, parse_gcode
from .preview import read_preview

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from homeassistant.core import HomeAssistant

    from custom_components.elegoo_printer.sdcp.models.file_info import PrinterFile

    from .download import CC2GCodeDownloader

_STORAGE_VERSION = 1
KEPT = 40
# How many of the latest files are read ahead while the printer is at rest
AHEAD = 5
# Beyond, Home Assistant would work for minutes on a small computer
LARGEST = 300 << 20
_TRIES = 2
LINES = ".3d"
PICTURE = ".png"


def _key(name: str, size: int) -> str:
    """Name a copy after its file: one of another size is another file."""
    return hashlib.sha256(f"{size} {name}".encode()).hexdigest()[:20]


class PreviewStore:
    """The copies of the files of one printer."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        downloader: CC2GCodeDownloader | None,
    ) -> None:
        """
        Keep copies for one config entry.

        Without a ``downloader``, only files that go through Home Assistant have
        one: the user does not want the printer to be asked for its files.
        """
        self._hass = hass
        self._downloader = downloader
        self.folder = Path(hass.config.path(DOMAIN, entry_id))
        self._store: Store[dict[str, Any]] = Store(
            hass, _STORAGE_VERSION, f"{DOMAIN}.{entry_id}.previews"
        )
        # key -> name, size, when it was made, and what _make found
        self._index: dict[str, dict[str, Any]] = {}
        self._tries: dict[str, int] = {}
        self._lock = asyncio.Lock()
        self._ahead: asyncio.Task | None = None
        # The file that is being read
        self.reading: str | None = None

    async def async_load(self) -> None:
        """Pick up the copies made before."""
        saved = await self._store.async_load()
        if isinstance(saved, dict):
            self._index = {k: v for k, v in saved.items() if isinstance(v, dict)}

    async def async_remove(self) -> None:
        """Forget everything: the printer is being removed."""
        self.stop()
        await self._store.async_remove()
        await self._hass.async_add_executor_job(
            lambda: shutil.rmtree(self.folder, ignore_errors=True)
        )

    def stop(self) -> None:
        """Stop reading ahead."""
        if self._ahead is not None:
            self._ahead.cancel()
            self._ahead = None

    def find(self, name: str, size: int | None = None) -> dict[str, Any] | None:
        """Return the copy of a file, the latest of that name if no size is known."""
        if size:
            key = _key(name, size)
            return {"key": key, **self._index[key]} if key in self._index else None
        same = [(v["made"], k) for k, v in self._index.items() if v["name"] == name]
        if not same:
            return None
        key = max(same)[1]
        return {"key": key, **self._index[key]}

    def path(self, key: str, suffix: str) -> Path | None:
        """Return where a part of a copy is, if there is such a copy."""
        return self.folder / f"{key}{suffix}" if key in self._index else None

    async def async_add(self, path: Path, name: str, size: int) -> bool:
        """Make a copy of a file that is on this computer."""
        if size > LARGEST:
            return False
        key = _key(name, size)
        try:
            made = await self._hass.async_add_executor_job(self._make, path, key, size)
        except (OSError, ValueError) as error:
            LOGGER.debug("No preview of %s: %r", name, error)
            return False
        if made is None:
            return False
        self._index[key] = {"name": name, "size": size, "made": time.time(), **made}
        old = sorted(self._index, key=lambda k: self._index[k]["made"])[:-KEPT]
        for one in old:
            del self._index[one]
        await self._hass.async_add_executor_job(self._delete, old)
        await self._store.async_save(self._index)
        return True

    def _make(self, path: Path, key: str, size: int) -> dict[str, Any] | None:
        with path.open("rb") as file:
            preview = read_preview(file, size)
            file.seek(max(0, size - TAIL_SIZE))
            usage = parse_gcode(
                b"", file.read(), tail_starts_mid_file=size > TAIL_SIZE
            ).filament
        if preview is None:
            return None
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / f"{key}{LINES}").write_bytes(preview.lines)
        if preview.picture:
            (self.folder / f"{key}{PICTURE}").write_bytes(preview.picture)
        return {
            "layers": preview.layers,
            "picture": bool(preview.picture),
            # what each filament of the file weighs
            "grams": usage.per_slot_grams,
        }

    def _delete(self, keys: list[str]) -> None:
        for key in keys:
            for suffix in (LINES, PICTURE):
                (self.folder / f"{key}{suffix}").unlink(missing_ok=True)

    async def async_fetch(self, file: PrinterFile) -> bool:
        """Have a copy of a file that is on the printer, which must be at rest."""
        key = _key(file.name, file.size)
        async with self._lock:
            if key in self._index:
                return True
            if (
                self._downloader is None
                or not 0 < file.size <= LARGEST
                or self._tries.get(key, 0) >= _TRIES
            ):
                return False
            self._tries[key] = self._tries.get(key, 0) + 1
            self.reading = file.name
            try:
                handle, temporary = await self._hass.async_add_executor_job(
                    lambda: tempfile.mkstemp(prefix="elegoo-preview-")
                )
                try:
                    with os.fdopen(handle, "wb") as target:
                        read = await self._downloader.copy(file.name, target)
                    if read != file.size:
                        return False
                    return await self.async_add(Path(temporary), file.name, file.size)
                finally:
                    await self._hass.async_add_executor_job(
                        lambda: Path(temporary).unlink(missing_ok=True)
                    )
            finally:
                self.reading = None

    def read_ahead(
        self, files: list[PrinterFile], at_rest: Callable[[], bool]
    ) -> Awaitable[None] | None:
        """Copy the latest files in the background, as long as nothing is printed."""
        if self._downloader is None or (self._ahead and not self._ahead.done()):
            return None
        latest = sorted(
            files, key=lambda file: file.created.timestamp() if file.created else 0
        )[-AHEAD:]
        missing = [f for f in latest if _key(f.name, f.size) not in self._index]
        if not missing:
            return None

        async def read() -> None:
            for file in reversed(missing):
                if not at_rest():
                    return
                with contextlib.suppress(OSError):
                    await self.async_fetch(file)

        self._ahead = self._hass.async_create_background_task(
            read(), f"{DOMAIN} previews"
        )
        return self._ahead
