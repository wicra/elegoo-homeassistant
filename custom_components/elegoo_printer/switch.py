"""Switch platform for Elegoo printer."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .entity import ElegooPrinterEntity
from .sdcp.models.enums import PrinterType, ProtocolVersion

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .cc2.client import ElegooCC2Client
    from .coordinator import ElegooDataUpdateCoordinator
    from .data import ElegooPrinterConfigEntry

AUTO_REFILL = SwitchEntityDescription(
    key="canvas_auto_refill",
    translation_key="canvas_auto_refill",
    name="Canvas Auto-refill",
    icon="mdi:autorenew",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    config_entry: ElegooPrinterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the switches of a Centauri Carbon 2 with a Canvas."""
    printer = config_entry.runtime_data.api.printer
    if (
        printer.protocol_version == ProtocolVersion.CC2
        and printer.printer_type == PrinterType.FDM
        and printer.has_canvas
    ):
        async_add_entities(
            [ElegooAutoRefillSwitch(config_entry.runtime_data.coordinator)]
        )


class ElegooAutoRefillSwitch(ElegooPrinterEntity, SwitchEntity):
    """
    Carry on from a matching tray when one runs out.

    The printer applies the change at once but goes on reporting the old value
    for up to two minutes (1 min 55 s, measured by dunca). What was asked for is
    shown until the printer agrees, or until ``PENDING_FOR`` is over.
    """

    PENDING_FOR = 180  # seconds

    def __init__(self, coordinator: ElegooDataUpdateCoordinator) -> None:
        """Create the switch."""
        super().__init__(coordinator)
        self.entity_description = AUTO_REFILL
        self._attr_unique_id = coordinator.generate_unique_id(AUTO_REFILL.key)
        self._client: ElegooCC2Client = coordinator.config_entry.runtime_data.api.client
        self._asked: tuple[bool, float] | None = None

    @property
    def is_on(self) -> bool | None:
        """Return what was just asked for, or else what the printer reports."""
        ams = self.coordinator.data.ams_status if self.coordinator.data else None
        reported = bool(ams.auto_refill) if ams else None
        if self._asked is not None:
            wanted, since = self._asked
            if reported != wanted and time.monotonic() - since < self.PENDING_FOR:
                return wanted
            self._asked = None
        return reported

    async def async_turn_on(self, **kwargs: Any) -> None:  # noqa: ARG002
        """Carry on from a matching tray."""
        await self._set(enabled=True)

    async def async_turn_off(self, **kwargs: Any) -> None:  # noqa: ARG002
        """Pause when a tray runs out."""
        await self._set(enabled=False)

    async def _set(self, *, enabled: bool) -> None:
        code = await self._client.set_auto_refill(enabled=enabled)
        if code != 0:
            msg = f"The printer refused to change auto-refill (error_code {code})"
            raise HomeAssistantError(msg)
        self._asked = (enabled, time.monotonic())
        self.async_write_ha_state()
