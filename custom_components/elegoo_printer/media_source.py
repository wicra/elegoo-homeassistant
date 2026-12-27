"""The timelapse videos of a Centauri Carbon 2, in Home Assistant's Media page."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.media_player import MediaClass
from homeassistant.components.media_player.errors import BrowseError
from homeassistant.components.media_source import (
    BrowseMediaSource,
    MediaSource,
    MediaSourceItem,
    PlayMedia,
    Unresolvable,
)
from homeassistant.config_entries import ConfigEntryState

from .cc2.client import ElegooCC2Client
from .cc2.history import CC2PrintTask, CC2Timelapse
from .const import DOMAIN
from .sdcp.exceptions import PRINT_TRANSPORT_ERRORS
from .timelapse import VIEW_URL, TimelapseError, async_get_video, cc2_client

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

MP4 = "video/mp4"


async def async_get_media_source(hass: HomeAssistant) -> MediaSource:
    """Set up the videos of the printers."""
    return ElegooMediaSource(hass)


class ElegooMediaSource(MediaSource):
    """One folder per printer, the latest print first."""

    name = "Elegoo Printer"

    def __init__(self, hass: HomeAssistant) -> None:
        """Show the videos of this Home Assistant's printers."""
        super().__init__(DOMAIN)
        self.hass = hass

    async def async_resolve_media(self, item: MediaSourceItem) -> PlayMedia:
        """Copy the video, so that a failure is said rather than played."""
        entry_id, _, task_id = item.identifier.partition("/")
        try:
            await async_get_video(self.hass, entry_id, task_id)
        except TimelapseError as err:
            raise Unresolvable(str(err)) from err
        return PlayMedia(VIEW_URL.format(entry_id=entry_id, task_id=task_id), MP4)

    async def async_browse_media(self, item: MediaSourceItem) -> BrowseMediaSource:
        """List the printers, or the videos of one."""
        entries = [
            entry
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            if entry.state is ConfigEntryState.LOADED
            and isinstance(entry.runtime_data.api.client, ElegooCC2Client)
        ]
        if not item.identifier:
            folders = [_folder(entry.entry_id, entry.title) for entry in entries]
            return _folder(None, self.name, folders)
        title = next((e.title for e in entries if e.entry_id == item.identifier), "")
        try:
            tasks = await cc2_client(self.hass, item.identifier).get_print_tasks()
        except TimelapseError as err:
            raise BrowseError(str(err)) from err
        except PRINT_TRANSPORT_ERRORS as err:
            msg = "The printer does not answer"
            raise BrowseError(msg) from err
        videos = [
            _video(item.identifier, task)
            for task in tasks
            if task.timelapse is CC2Timelapse.READY
        ]
        return _folder(item.identifier, title, videos)


def _folder(
    identifier: str | None, title: str, children: list[BrowseMediaSource] | None = None
) -> BrowseMediaSource:
    return BrowseMediaSource(
        domain=DOMAIN,
        identifier=identifier,
        media_class=MediaClass.DIRECTORY,
        media_content_type="",
        title=title,
        can_play=False,
        can_expand=True,
        children=children,
        children_media_class=MediaClass.VIDEO,
    )


def _video(entry_id: str, task: CC2PrintTask) -> BrowseMediaSource:
    # The printer's own time, as on its screen: it is not worth converting.
    began = f" · {task.began:%Y-%m-%d %H:%M}" if task.began else ""
    return BrowseMediaSource(
        domain=DOMAIN,
        identifier=f"{entry_id}/{task.task_id}",
        media_class=MediaClass.VIDEO,
        media_content_type=MP4,
        title=f"{task.name}{began}",
        can_play=True,
        can_expand=False,
    )
