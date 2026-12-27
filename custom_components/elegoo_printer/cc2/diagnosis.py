"""
What a Centauri Carbon 2 is doing, and what is wrong with it, by its numbers.

The numbers and their meaning are those of Elegoo's own device page (ElegooLink,
the one ElegooSlicer shows). Several of them mean the same thing to whoever
stands in front of the printer - three codes for a filament that does not come
out of the nozzle - so they are grouped, and the raw codes stay available as
attributes of the sensors.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Any

from .const import CC2_STATUS_IDLE, CC2_STATUS_PRINTING

if TYPE_CHECKING:
    from collections.abc import Iterable


class CC2Fault(StrEnum):
    """What ``machine_status.exception_status`` reports, in groups."""

    NONE = "none"
    BED_NOT_HEATING = "bed_not_heating"
    NOZZLE_NOT_HEATING = "nozzle_not_heating"
    TEMPERATURE_SENSOR = "temperature_sensor"
    OVERHEATED = "overheated"
    CHAMBER_TOO_HOT = "chamber_too_hot"
    FILAMENT_RUNOUT = "filament_runout"
    FILAMENT_NOT_FED = "filament_not_fed"
    FILAMENT_NOT_EXTRUDING = "filament_not_extruding"
    FILAMENT_NOT_UNLOADING = "filament_not_unloading"
    FILAMENT_LEFT_IN_TOOLHEAD = "filament_left_in_toolhead"
    FILAMENT_NOT_CUT = "filament_not_cut"
    CUTTER_STUCK = "cutter_stuck"
    CANVAS_DISCONNECTED = "canvas_disconnected"
    TOOLHEAD_COVER_OPEN = "toolhead_cover_open"
    TOOLHEAD_DISCONNECTED = "toolhead_disconnected"
    MOTOR_ERROR = "motor_error"
    HOMING_FAILED = "homing_failed"
    LEVELING_FAILED = "leveling_failed"
    SENSOR_ERROR = "sensor_error"
    FAN_ERROR = "fan_error"
    VENT_STUCK = "vent_stuck"
    PRINT_DEFECT = "print_defect"
    OBJECT_ON_PLATE = "object_on_plate"
    FILE_UNREADABLE = "file_unreadable"
    STORAGE_ERROR = "storage_error"
    UPDATE_FAILED = "update_failed"
    SYSTEM_ERROR = "system_error"
    OTHER = "other"


_FAULT_CODES: dict[CC2Fault, tuple[int, ...]] = {
    CC2Fault.BED_NOT_HEATING: (101,),
    CC2Fault.NOZZLE_NOT_HEATING: (103,),
    CC2Fault.TEMPERATURE_SENSOR: (102, 104, 105, 106, 205, 206),
    CC2Fault.OVERHEATED: (107, 108, 902, 903),
    CC2Fault.CHAMBER_TOO_HOT: (901, 907),
    # 109 without a Canvas, the other two from one of its trays
    CC2Fault.FILAMENT_RUNOUT: (109, 1202, 1211),
    # on its way from the tray to the toolhead
    CC2Fault.FILAMENT_NOT_FED: (1203, 1204, 1212, 1241, 1267),
    # at the toolhead, but not through the nozzle
    CC2Fault.FILAMENT_NOT_EXTRUDING: (1205, 1206, 1207, 1243, 1263, 1264),
    CC2Fault.FILAMENT_NOT_UNLOADING: (1208, 1209, 1242, 1251, 1252),
    CC2Fault.FILAMENT_LEFT_IN_TOOLHEAD: (1220, 1265, 1266),
    CC2Fault.FILAMENT_NOT_CUT: (709, 1231),
    CC2Fault.CUTTER_STUCK: (708, 1232, 1262),
    CC2Fault.CANVAS_DISCONNECTED: (1210,),
    CC2Fault.TOOLHEAD_COVER_OPEN: (707, 1261),
    CC2Fault.TOOLHEAD_DISCONNECTED: (704, 801),
    CC2Fault.MOTOR_ERROR: (302, 303, 1103, 1104, 1105, 1106),
    CC2Fault.HOMING_FAILED: (304,),
    CC2Fault.LEVELING_FAILED: (502,),
    CC2Fault.SENSOR_ERROR: (401, 605, 802),
    CC2Fault.FAN_ERROR: (701, 702, 703, 705, 706),
    CC2Fault.VENT_STUCK: (1101, 1102),
    CC2Fault.PRINT_DEFECT: (1301,),
    CC2Fault.OBJECT_ON_PLATE: (1302,),
    CC2Fault.FILE_UNREADABLE: (1300,),
    CC2Fault.STORAGE_ERROR: (904, 905),
    CC2Fault.UPDATE_FAILED: (906,),
    CC2Fault.SYSTEM_ERROR: (803,),
}
_FAULT_BY_CODE = {
    code: fault for fault, codes in _FAULT_CODES.items() for code in codes
}

# Elegoo's cloud cannot be reached: normal for a printer in LAN Only mode, which
# is the mode this integration needs, and nothing that touches a print.
_CLOUD_CODES = frozenset({2001, 2002, 2003, 2004})


def _codes(value: object) -> list[int]:
    """Read a list of codes, leaving out what is not a number."""
    if not isinstance(value, list):
        return []
    return [code for code in value if type(code) is int and code > 0]


def fault_codes(machine_status: dict[str, Any]) -> list[int]:
    """Return the fault codes the printer reports now, without the cloud's."""
    codes = _codes(machine_status.get("exception_status"))
    # The detection of loose strands pauses the print and gives its reason here.
    codes += [
        code
        for code in _codes([machine_status.get("sub_status_reason_code")])
        if code in _FAULT_BY_CODE and code not in codes
    ]
    return [code for code in codes if code not in _CLOUD_CODES]


def fault_of(codes: Iterable[int]) -> CC2Fault:
    """Return the first fault with a known meaning, or OTHER, or NONE."""
    codes = list(codes)
    if not codes:
        return CC2Fault.NONE
    return next(
        (_FAULT_BY_CODE[code] for code in codes if code in _FAULT_BY_CODE),
        CC2Fault.OTHER,
    )


class CC2Stage(StrEnum):
    """The step a printer is on, finer than its status."""

    IDLE = "idle"
    STARTING = "starting"
    HEATING_BED = "heating_bed"
    HEATING_NOZZLE = "heating_nozzle"
    COOLING = "cooling"
    HOMING = "homing"
    LEVELING = "leveling"
    CHECKING_PLATE = "checking_plate"
    PRINTING = "printing"
    COMPLETE = "complete"
    PAUSING = "pausing"
    PAUSED = "paused"
    RESUMING = "resuming"
    STOPPING = "stopping"
    STOPPED = "stopped"
    CUTTING_FILAMENT = "cutting_filament"
    UNLOADING_FILAMENT = "unloading_filament"
    LOADING_FILAMENT = "loading_filament"
    PURGING_FILAMENT = "purging_filament"
    FILAMENT_FAILED = "filament_failed"
    PID_TUNING = "pid_tuning"
    VIBRATION_TEST = "vibration_test"
    SELF_CHECK = "self_check"
    RECEIVING_FILE = "receiving_file"
    MAKING_TIMELAPSE = "making_timelapse"
    UPDATING = "updating"
    EMERGENCY_STOP = "emergency_stop"


_STAGE_SUB_STATUSES: dict[CC2Stage, tuple[int, ...]] = {
    CC2Stage.HEATING_BED: (1405,),
    CC2Stage.HEATING_NOZZLE: (1045, 1133, 1151, 1161),
    CC2Stage.COOLING: (1070, 1096, 1906),
    CC2Stage.HOMING: (2801, 2802),
    CC2Stage.LEVELING: (2901, 2902),
    CC2Stage.PRINTING: (2075, 2402),
    CC2Stage.COMPLETE: (2077,),
    CC2Stage.PAUSING: (2501,),
    CC2Stage.PAUSED: (2502, 2505),
    CC2Stage.RESUMING: (2401, 2405, 2406),
    CC2Stage.STOPPING: (2503,),
    CC2Stage.STOPPED: (2504,),
    CC2Stage.CUTTING_FILAMENT: (1143, 1153, 1163),
    # 1154 pulls the previous filament back before the next one is fed
    CC2Stage.UNLOADING_FILAMENT: (1062, 1064, 1144, 1145, 1154, 1160, 1162, 1164, 1165),
    CC2Stage.LOADING_FILAMENT: (1061, 1063, 1134, 1135, 1136, 1150, 1152, 1155, 1157),
    CC2Stage.PURGING_FILAMENT: (1156,),
    CC2Stage.FILAMENT_FAILED: (1158, 1166),
    CC2Stage.PID_TUNING: (1053, 1054, 1055, 1503, 1504, 1505),
    CC2Stage.VIBRATION_TEST: (5932, 5934, 5935),
    CC2Stage.RECEIVING_FILE: (3000, 3001, 3010, 3011),
    CC2Stage.MAKING_TIMELAPSE: (3020, 3021),
    CC2Stage.UPDATING: (2601, 2701, 2702, 2703, 2704, 3030, 3031),
}
_STAGE_BY_SUB_STATUS = {
    sub_status: stage
    for stage, sub_statuses in _STAGE_SUB_STATUSES.items()
    for sub_status in sub_statuses
}

# When the sub-status says nothing, the machine status does.
_STAGE_BY_STATUS = {
    0: CC2Stage.STARTING,
    2: CC2Stage.PRINTING,
    3: CC2Stage.LOADING_FILAMENT,
    4: CC2Stage.UNLOADING_FILAMENT,
    5: CC2Stage.LEVELING,
    6: CC2Stage.PID_TUNING,
    7: CC2Stage.VIBRATION_TEST,
    8: CC2Stage.SELF_CHECK,
    9: CC2Stage.UPDATING,
    10: CC2Stage.HOMING,
    11: CC2Stage.RECEIVING_FILE,
    12: CC2Stage.MAKING_TIMELAPSE,
    13: CC2Stage.LOADING_FILAMENT,
    14: CC2Stage.EMERGENCY_STOP,
    15: CC2Stage.RESUMING,
    16: CC2Stage.UPDATING,
    17: CC2Stage.CHECKING_PLATE,
}
# The end of a print stays in the sub-status of a printer at rest.
_OUTLIVES_THE_PRINT = frozenset({CC2Stage.COMPLETE, CC2Stage.STOPPED})


def stage_of(machine_status: dict[str, Any]) -> CC2Stage | None:
    """Return the step the printer is on, or None before it said anything."""
    status = machine_status.get("status")
    stage = _STAGE_BY_SUB_STATUS.get(machine_status.get("sub_status"))
    if status == CC2_STATUS_IDLE:
        return stage if stage in _OUTLIVES_THE_PRINT else CC2Stage.IDLE
    if stage in _OUTLIVES_THE_PRINT and status != CC2_STATUS_PRINTING:
        stage = None
    return stage or _STAGE_BY_STATUS.get(status)
