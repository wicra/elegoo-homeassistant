"""Home Assistant refuses a sensor that suggests a unit it cannot convert to."""

from __future__ import annotations

from homeassistant.components.sensor.const import UNIT_CONVERTERS

from custom_components.elegoo_printer import definitions


def _sensors() -> dict[str, definitions.ElegooPrinterSensorEntityDescription]:
    found = {}
    for group in vars(definitions).values():
        for item in group if isinstance(group, (tuple, list)) else ():
            if isinstance(item, definitions.ElegooPrinterSensorEntityDescription):
                found[item.key] = item
    return found


def test_every_suggested_unit_can_be_converted_to() -> None:
    sensors = _sensors()
    assert "a1_length_millimeters" in sensors
    for key, sensor in sensors.items():
        if sensor.suggested_unit_of_measurement is None:
            continue
        converter = UNIT_CONVERTERS.get(sensor.device_class)
        assert converter is not None, key
        assert sensor.native_unit_of_measurement in converter.VALID_UNITS, key
        assert sensor.suggested_unit_of_measurement in converter.VALID_UNITS, key
