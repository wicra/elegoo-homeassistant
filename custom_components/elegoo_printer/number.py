"""Number platform for Elegoo printer."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from custom_components.elegoo_printer.sdcp.models.enums import PrinterType

from .coordinator import ElegooDataUpdateCoordinator
from .definitions import PRINTER_NUMBER_TYPES, ElegooPrinterNumberEntityDescription
from .entity import ElegooPrinterEntity
from .print_log import TRAYS, PrintLog


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Asynchronously sets up Elegoo printer number entities in Home Assistant."""
    coordinator: ElegooDataUpdateCoordinator = config_entry.runtime_data.coordinator
    entities: list[NumberEntity] = []

    printer_type = coordinator.config_entry.runtime_data.api.printer.printer_type

    if printer_type == PrinterType.FDM:
        for description in PRINTER_NUMBER_TYPES:
            entities.append(ElegooNumber(coordinator, description))  # noqa: PERF401

        print_log = coordinator.config_entry.runtime_data.print_log
        printer = coordinator.config_entry.runtime_data.api.printer
        if isinstance(print_log, PrintLog):
            trays = range(TRAYS) if printer.has_canvas else (None,)
            entities += [
                ElegooSpoolNumber(coordinator, print_log, tray) for tray in trays
            ]

    if entities:
        async_add_entities(entities, update_before_add=True)


class ElegooNumber(ElegooPrinterEntity, NumberEntity):
    """Representation of an Elegoo printer number entity."""

    def __init__(
        self,
        coordinator: ElegooDataUpdateCoordinator,
        description: ElegooPrinterNumberEntityDescription,
    ) -> None:
        """Initialize an Elegoo printer number entity."""
        super().__init__(coordinator)
        self.entity_description: ElegooPrinterNumberEntityDescription = description

        self._api = None  # Initialize _api to None

        self._attr_unique_id = coordinator.generate_unique_id(description.key)
        self._attr_name = description.name
        self._attr_native_min_value = description.native_min_value
        self._attr_native_max_value = description.native_max_value
        self._attr_native_step = description.native_step
        self._attr_native_unit_of_measurement = description.native_unit_of_measurement
        self._attr_mode = description.mode

    async def async_added_to_hass(self) -> None:
        """Run when entity about to be added to hass."""
        await super().async_added_to_hass()
        self._api = self.coordinator.config_entry.runtime_data.api

    @property
    def native_value(self) -> None:
        """Returns the current value."""
        if self.coordinator.data:
            return self.entity_description.value_fn(self.coordinator.data)
        return None

    async def async_set_native_value(self, value: float) -> None:
        """Asynchronously sets the value."""
        if self._api:
            await self.entity_description.set_value_fn(self._api, int(value))
            await self.coordinator.async_request_refresh()


class ElegooSpoolNumber(ElegooPrinterEntity, NumberEntity):
    """
    What is left on a spool, in grams.

    Unknown until someone gives the weight of the filament. From then on, what a
    print used is taken off when it ends, and the weight can be put right.
    """

    _attr_icon = "mdi:printer-3d-nozzle-outline"
    _attr_native_min_value = 0
    _attr_native_max_value = 10_000
    _attr_native_step = 0.1
    _attr_native_unit_of_measurement = UnitOfMass.GRAMS
    _attr_mode = NumberMode.BOX

    def __init__(
        self,
        coordinator: ElegooDataUpdateCoordinator,
        print_log: PrintLog,
        tray: int | None,
    ) -> None:
        """Follow the spool of a Canvas tray, or the only one."""
        super().__init__(coordinator)
        self._print_log = print_log
        self._tray = tray or 0
        key = "spool_remaining"
        if tray is None:
            self._attr_translation_key = "spool_remaining"
        else:
            self._attr_translation_key = "tray_remaining"
            self._attr_translation_placeholders = {"tray": f"A{tray + 1}"}
            key = f"spool_remaining_a{tray + 1}"
        self._attr_unique_id = coordinator.generate_unique_id(key)

    @property
    def available(self) -> bool:
        """The spool is still there when the printer is off."""
        return True

    @property
    def native_value(self) -> float | None:
        """Return the grams left, if they are known."""
        return self._print_log.remaining.get(self._tray)

    async def async_set_native_value(self, value: float) -> None:
        """Take the user's word for it."""
        await self._print_log.async_set_remaining(self._tray, value)
        self.async_write_ha_state()
