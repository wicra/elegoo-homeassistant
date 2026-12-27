"""
The filaments a Canvas knows by name.

Method 2003 records what is in a tray, and the printer picks its load and purge
temperatures from it. It wants the filament by type, name and number, with the
range of nozzle temperatures; these are the ones of the list on Elegoo's own
device page.
"""

from __future__ import annotations

from typing import NamedTuple


class CanvasFilament(NamedTuple):
    """One entry of the list: its family, number and nozzle temperatures (°C)."""

    filament_type: str
    code: str
    min_temp: int
    max_temp: int


CANVAS_FILAMENTS: dict[str, CanvasFilament] = {
    "PLA": CanvasFilament("PLA", "0x0000", 190, 230),
    "PLA+": CanvasFilament("PLA", "0x0001", 190, 230),
    "PLA PRO": CanvasFilament("PLA", "0x0002", 190, 230),
    "PLA Silk": CanvasFilament("PLA", "0x0003", 190, 230),
    "PLA-CF": CanvasFilament("PLA", "0x0004", 210, 240),
    "PLA Carbon": CanvasFilament("PLA", "0x0005", 190, 230),
    "PLA Matte": CanvasFilament("PLA", "0x0006", 190, 230),
    "PLA Fluo": CanvasFilament("PLA", "0x0007", 190, 230),
    "PLA Wood": CanvasFilament("PLA", "0x0008", 190, 230),
    "PLA Basic": CanvasFilament("PLA", "0x0009", 190, 230),
    "RAPID PLA+": CanvasFilament("PLA", "0x000A", 190, 230),
    "PLA Marble": CanvasFilament("PLA", "0x000B", 190, 230),
    "PLA Galaxy": CanvasFilament("PLA", "0x000C", 190, 230),
    "PLA Red Copper": CanvasFilament("PLA", "0x000D", 190, 230),
    "PLA Sparkle": CanvasFilament("PLA", "0x000E", 190, 230),
    "PETG": CanvasFilament("PETG", "0x0100", 230, 260),
    "PETG-CF": CanvasFilament("PETG", "0x0101", 240, 270),
    "PETG-GF": CanvasFilament("PETG", "0x0102", 240, 270),
    "PETG PRO": CanvasFilament("PETG", "0x0103", 230, 260),
    "PETG Translucent": CanvasFilament("PETG", "0x0104", 230, 260),
    "RAPID PETG": CanvasFilament("PETG", "0x0105", 230, 260),
    "ABS": CanvasFilament("ABS", "0x0200", 240, 280),
    "ABS-GF": CanvasFilament("ABS", "0x0201", 240, 280),
    "TPU": CanvasFilament("TPU", "0x0300", 220, 240),
    "TPU 95A": CanvasFilament("TPU", "0x0301", 220, 240),
    "RAPID TPU 95A": CanvasFilament("TPU", "0x0302", 220, 240),
    "PA": CanvasFilament("PA", "0x0400", 260, 290),
    "PA-CF": CanvasFilament("PA", "0x0401", 260, 300),
    "PAHT-CF": CanvasFilament("PA", "0x0402", 280, 320),
    "PA6": CanvasFilament("PA", "0x0403", 260, 290),
    "PA6-CF": CanvasFilament("PA", "0x0404", 270, 310),
    "PA12": CanvasFilament("PA", "0x0405", 240, 270),
    "PA12-CF": CanvasFilament("PA", "0x0406", 260, 290),
    "CPE": CanvasFilament("CPE", "0x0500", 220, 250),
    "PC": CanvasFilament("PC", "0x0600", 260, 290),
    "PCTG": CanvasFilament("PC", "0x0601", 260, 290),
    "PC-FR": CanvasFilament("PC", "0x0602", 260, 290),
    "PVA": CanvasFilament("PVA", "0x0700", 180, 210),
    "ASA": CanvasFilament("ASA", "0x0800", 240, 280),
    "BVOH": CanvasFilament("BVOH", "0x0900", 190, 210),
    "EVA": CanvasFilament("EVA", "0x0A00", 180, 220),
    "HIPS": CanvasFilament("HIPS", "0x0B00", 220, 250),
    "PP": CanvasFilament("PP", "0x0C00", 210, 250),
    "PP-CF": CanvasFilament("PP", "0x0C01", 220, 260),
    "PP-GF": CanvasFilament("PP", "0x0C02", 230, 250),
    "PPA": CanvasFilament("PPA", "0x0D00", 290, 310),
    "PPA-CF": CanvasFilament("PPA", "0x0D01", 300, 320),
    "PPA-GF": CanvasFilament("PPA", "0x0D02", 290, 310),
    "PPS": CanvasFilament("PPS", "0x0E00", 330, 340),
    "PPS-CF": CanvasFilament("PPS", "0x0E01", 340, 360),
}
