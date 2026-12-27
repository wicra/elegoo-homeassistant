"""Tests for the prints, videos and files a Centauri Carbon 2 keeps."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from homeassistant.components.media_player.errors import BrowseError
from homeassistant.components.media_source import Unresolvable
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core_config import Config
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.elegoo_printer import (
    SERVICE_DELETE_FILE_SCHEMA,
    SERVICE_MAKE_TIMELAPSE_SCHEMA,
    _async_delete_file,
    _async_make_timelapse,
    timelapse,
)
from custom_components.elegoo_printer.cc2.client import ElegooCC2Client
from custom_components.elegoo_printer.cc2.const import (
    CC2_CMD_DELETE_FILE,
    CC2_CMD_GET_DISK_INFO,
    CC2_CMD_GET_FILE_LIST,
    CC2_CMD_MAKE_TIMELAPSE,
    CC2_CMD_PRINT_TASK_LIST,
    CC2_STATUS_IDLE,
    CC2_STATUS_PRINTING,
)
from custom_components.elegoo_printer.cc2.history import (
    CC2Timelapse,
    read_print_tasks,
    read_storage,
)
from custom_components.elegoo_printer.const import DOMAIN
from custom_components.elegoo_printer.coordinator import ElegooDataUpdateCoordinator
from custom_components.elegoo_printer.definitions import (
    PRINTER_FDM_BUTTONS_CC2_ONLY,
    PRINTER_STATUS_CC2_STORAGE,
)
from custom_components.elegoo_printer.media_source import ElegooMediaSource
from custom_components.elegoo_printer.sdcp.exceptions import ElegooPrinterTimeoutError
from custom_components.elegoo_printer.sdcp.models.enums import PrinterType
from custom_components.elegoo_printer.sdcp.models.printer import Printer

if TYPE_CHECKING:
    from collections.abc import Callable

HISTORY = [
    {
        "task_id": "a",
        "task_name": "vase.gcode",
        "begin_time": 1000,
        "end_time": 12040,
        "task_status": 1,
        "time_lapse_video_status": 2,
        "time_lapse_video_url": "video/vase é.mp4",
        "time_lapse_video_duration": 12,
    },
    {
        "task_id": "b",
        "task_name": "cube.gcode",
        "begin_time": 20000,
        "end_time": 20600,
        "task_status": 2,
        "time_lapse_video_status": 1,
        "time_lapse_video_url": "picture/cube20000",
    },
    {"task_id": "c", "task_name": "old", "task_status": 0},
]
DISK = {"total_bytes": 8_000_000_000, "free_bytes": 4_000_000_000, "used_bytes": 4}
VIDEO = b"\0\0\0\x20ftypisom" + bytes(range(256)) * 9000
CODE = "s3cret code"


def _client(status: int = CC2_STATUS_IDLE, printing: str = "") -> ElegooCC2Client:
    """Return a client whose printer has two files and three prints."""
    printer = Printer()
    printer.printer_type = PrinterType.FDM
    printer.ip_address = "192.0.2.5"
    client = ElegooCC2Client("192.0.2.5", "TESTSN", access_code=CODE, printer=printer)
    client._cached_status = {
        "machine_status": {"status": status, "sub_status": 0},
        "print_status": {"filename": printing},
    }
    names = ["cube.gcode", "vase.gcode"]
    client.delete_answers = 0
    client.really_deletes = True

    async def answer(method: int, params: dict) -> dict[str, Any]:
        result: dict[str, Any] = {"error_code": 0}
        if method == CC2_CMD_PRINT_TASK_LIST:
            result["history_task_list"] = HISTORY
        elif method == CC2_CMD_GET_DISK_INFO:
            result |= DISK
        elif method == CC2_CMD_GET_FILE_LIST:
            result["file_list"] = [{"filename": n, "type": "file"} for n in names]
            result["total"] = len(names)
        elif method == CC2_CMD_DELETE_FILE:
            result["error_code"] = client.delete_answers
            if client.really_deletes:
                names.remove(params["file_path"][0])
        return {"result": result}

    client._send_command = AsyncMock(side_effect=answer)
    return client


def _hass(client: object, folder: Path = Path("unused")) -> MagicMock:
    entry = MagicMock(entry_id="e1", title="Printer", domain=DOMAIN)
    entry.state = ConfigEntryState.LOADED
    entry.runtime_data.api.client = client
    hass = MagicMock()
    hass.config_entries.async_get_entry.side_effect = {"e1": entry}.get
    hass.config_entries.async_entries.return_value = [entry]
    hass.config = Config(hass, str(folder))

    async def run(job: Callable, *args: object) -> object:
        return job(*args)

    hass.async_add_executor_job = run
    return hass


def _orders(client: ElegooCC2Client, method: int) -> list[dict]:
    return [
        c.args[1] for c in client._send_command.await_args_list if c.args[0] == method
    ]


def test_the_history_is_read_latest_first() -> None:
    cube, vase, old = read_print_tasks({"history_task_list": HISTORY})
    assert (cube.name, cube.result, cube.minutes) == ("cube", "stopped", 10)
    assert (vase.name, vase.result, vase.minutes) == ("vase", "complete", 184)
    assert [t.timelapse for t in (cube, vase, old)] == [
        CC2Timelapse.PICTURES,
        CC2Timelapse.READY,
        CC2Timelapse.NONE,
    ]
    assert (old.result, old.minutes, old.began) == (None, 0, None)


@pytest.mark.parametrize(
    "reply",
    [
        None,
        {},
        {"history_task_list": None},
        {"history_task_list": [None, "x", {}, {"task_id": ""}]},
    ],
)
def test_an_unreadable_history_is_empty(reply: object) -> None:
    assert read_print_tasks(reply) == []


def test_a_video_needs_its_address() -> None:
    row = {"task_id": "a", "begin_time": "?", "time_lapse_video_status": 2}
    assert read_print_tasks({"history_task_list": [row]})[0].timelapse == "none"


def test_the_sensors() -> None:
    client = _client()
    sensors = {d.key: d for d in PRINTER_STATUS_CC2_STORAGE}
    entity = MagicMock()
    entity.coordinator.data = client.printer_data
    # before the first answer
    for sensor in sensors.values():
        assert sensor.value_fn(client.printer_data) is None
        assert sensor.extra_attributes(entity) == {}
    asyncio.run(client.get_print_tasks())
    asyncio.run(client.get_storage())
    assert sensors["last_print"].value_fn(client.printer_data) == "cube"
    more = sensors["last_print"].extra_attributes(entity)
    assert (more["result"], more["task_id"]) == ("stopped", "b")
    assert [p["name"] for p in more["prints"]] == ["cube", "vase", "old"]
    assert sensors["free_space"].value_fn(client.printer_data) == DISK["free_bytes"]
    assert sensors["free_space"].extra_attributes(entity) == {
        "total_bytes": DISK["total_bytes"],
        "used_bytes": DISK["used_bytes"],
    }


@pytest.mark.parametrize(
    ("answer", "free"),
    [
        (DISK, 4_000_000_000),
        ({"total_bytes": 8.0e9, "free_bytes": "4000000000"}, 4_000_000_000),
        ({"total_bytes": 10, "used_bytes": 7}, 3),
        # as a real printer answered, with a USB drive in it
        (
            {
                "error_code": 0,
                "internal": {"total_bytes": 511647744, "used_bytes": 516096},
                "usb": {"total_bytes": 8036270080, "used_bytes": 1300656128},
            },
            511131648,
        ),
        ({"total_bytes": 10, "used_bytes": 10, "free_bytes": 0}, 0),
        ({"error_code": 1003}, None),
        ({"total_bytes": 10}, None),
        (None, None),
    ],
)
def test_free_space_is_read_or_left_unknown(answer: object, free: int | None) -> None:
    assert read_storage(answer).get("free_bytes") == free


def test_an_unreadable_storage_is_told_once() -> None:
    client = _client()
    client.logger = MagicMock()
    client._send_command = AsyncMock(return_value={"result": {"error_code": 1003}})
    asyncio.run(client.get_storage())
    asyncio.run(client.get_storage())
    client.logger.warning.assert_called_once()
    assert "1003" in str(client.logger.warning.call_args)


def test_the_history_is_read_again_when_a_print_ends() -> None:
    client = _client(CC2_STATUS_PRINTING, "vase.gcode")
    coordinator = MagicMock(spec=ElegooDataUpdateCoordinator)
    coordinator._last_file_list_check = None
    coordinator._was_idle = None
    coordinator._file_list_check_interval = timedelta(minutes=10)
    api = MagicMock(client=client)
    api.async_get_file_list = client.get_file_list
    now = datetime(2026, 1, 1, tzinfo=UTC)

    def poll(seconds: int) -> int:
        refresh = ElegooDataUpdateCoordinator._refresh_file_list_if_due
        asyncio.run(refresh(coordinator, api, now + timedelta(seconds=seconds)))
        return len(_orders(client, CC2_CMD_PRINT_TASK_LIST))

    assert poll(0) == 1
    assert poll(2) == 1
    client._cached_status["machine_status"]["status"] = CC2_STATUS_IDLE
    assert poll(4) == 2
    assert poll(6) == 2
    assert poll(700) == 3


def test_a_file_is_deleted_for_good() -> None:
    client = _client()
    assert asyncio.run(client.delete_unused_file("cube.gcode")) == 0
    assert _orders(client, CC2_CMD_DELETE_FILE) == [
        {"storage_media": "local", "file_path": ["cube.gcode"]}
    ]
    assert list(client.printer_data.file_list) == ["vase.gcode"]


def _delete(client: ElegooCC2Client, name: str) -> dict:
    call = MagicMock(
        data=SERVICE_DELETE_FILE_SCHEMA({"entry_id": "e1", "filename": name})
    )
    return asyncio.run(_async_delete_file(_hass(client), call))


def test_the_service_says_what_became_of_the_file() -> None:
    assert _delete(_client(), "cube.gcode")["success"] is True

    client = _client(CC2_STATUS_PRINTING, "cube.gcode")
    assert "is being printed" in _delete(client, "cube.gcode")["error"]
    assert "is not on the printer" in _delete(client, "other.gcode")["error"]
    assert _orders(client, CC2_CMD_DELETE_FILE) == []
    # another file can go while it prints
    assert _delete(client, "vase.gcode")["success"] is True

    client = _client()
    client.really_deletes = False
    assert "still has cube.gcode" in _delete(client, "cube.gcode")["error"]
    client.delete_answers = 1007
    assert _delete(client, "cube.gcode")["error_code"] == 1007

    client = _client()
    client._send_command = AsyncMock(return_value={"result": {"error_code": 1}})
    assert "cannot be read" in _delete(client, "cube.gcode")["error"]


def test_the_button_deletes_the_selected_file() -> None:
    button = next(
        d for d in PRINTER_FDM_BUTTONS_CC2_ONLY if d.key == "delete_selected_file"
    )
    client = _client(CC2_STATUS_PRINTING, "vase.gcode")
    assert not button.available_fn(client)
    asyncio.run(client.get_file_list())
    client.printer_data.selected_file = "vase.gcode"
    assert not button.available_fn(client)
    with pytest.raises(ServiceValidationError, match="being printed"):
        asyncio.run(button.action_fn(client))
    client.printer_data.selected_file = "cube.gcode"
    assert button.available_fn(client)
    asyncio.run(button.action_fn(client))
    assert not button.available_fn(client)
    client._send_command.side_effect = ElegooPrinterTimeoutError
    with pytest.raises(HomeAssistantError, match="does not answer"):
        asyncio.run(button.action_fn(client))


def test_a_video_is_made_of_the_pictures() -> None:
    def make(client: ElegooCC2Client, task_id: str) -> dict:
        data = SERVICE_MAKE_TIMELAPSE_SCHEMA({"entry_id": "e1", "task_id": task_id})
        return asyncio.run(_async_make_timelapse(_hass(client), MagicMock(data=data)))

    client = _client()
    assert make(client, "b")["success"] is True
    assert _orders(client, CC2_CMD_MAKE_TIMELAPSE) == [{"url": "picture/cube20000"}]
    for other in ("a", "c", "unknown"):
        assert "no pictures" in make(client, other)["error"]
    busy = _client(CC2_STATUS_PRINTING)
    assert "at rest" in make(busy, "b")["error"]
    assert _orders(busy, CC2_CMD_MAKE_TIMELAPSE) == []


def _web(answer: Callable[[httpx.Request], httpx.Response]) -> Any:
    web = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    return patch.object(timelapse, "get_async_client", return_value=web)


def test_a_video_is_copied_once(tmp_path: Path) -> None:
    asked = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(request.url)
        return httpx.Response(200, content=VIDEO)

    hass = _hass(_client(), tmp_path)
    with _web(answer):
        path = asyncio.run(timelapse.async_get_video(hass, "e1", "a"))
        assert asyncio.run(timelapse.async_get_video(hass, "e1", "a")) == path
    assert path.read_bytes() == VIDEO
    assert path.parent == tmp_path / ".cache" / DOMAIN
    assert [dict(url.params) for url in asked] == [
        {"X-Token": CODE, "file_name": "video/vase é.mp4"}
    ]


@pytest.mark.parametrize(
    "answer",
    [
        lambda _: httpx.Response(404, content=VIDEO),
        lambda _: httpx.Response(200, content=b"<html>not found</html>"),
        lambda _: httpx.Response(200, content=b""),
        MagicMock(side_effect=httpx.ReadTimeout("http://192.0.2.5/?X-Token=" + CODE)),
    ],
)
def test_a_failed_copy_leaves_nothing(answer: Callable, tmp_path: Path) -> None:
    with (
        _web(answer),
        pytest.raises(timelapse.TimelapseError) as failure,
    ):
        asyncio.run(timelapse.async_get_video(_hass(_client(), tmp_path), "e1", "a"))
    assert CODE not in str(failure.value)
    assert list((tmp_path / ".cache" / DOMAIN).iterdir()) == []


def test_no_video_no_download(tmp_path: Path) -> None:
    hass = _hass(_client(), tmp_path)
    with _web(MagicMock(side_effect=AssertionError)):
        for task_id in ("b", "c", "../../secrets", ""):
            with pytest.raises(timelapse.TimelapseError, match="no video"):
                asyncio.run(timelapse.async_get_video(hass, "e1", task_id))
    with pytest.raises(timelapse.TimelapseError, match="not available"):
        asyncio.run(timelapse.async_get_video(hass, "other", "a"))
    with pytest.raises(timelapse.TimelapseError, match="not available"):
        asyncio.run(timelapse.async_get_video(_hass(MagicMock()), "e1", "a"))


def test_the_oldest_copies_go(tmp_path: Path) -> None:
    for i in range(timelapse.MAX_COPIES + 3):
        part = tmp_path / "x.part"
        part.write_bytes(b"x")
        timelapse._keep(part, tmp_path / f"{i}.mp4")
        os.utime(tmp_path / f"{i}.mp4", (i, i))
    left = {int(p.stem) for p in tmp_path.iterdir()}
    assert len(left) <= timelapse.MAX_COPIES + 1
    assert 0 not in left
    assert timelapse.MAX_COPIES + 2 in left


def _browse(hass: MagicMock, identifier: str) -> Any:
    item = MagicMock(identifier=identifier)
    return asyncio.run(ElegooMediaSource(hass).async_browse_media(item))


def test_the_media_page(tmp_path: Path) -> None:
    hass = _hass(_client(), tmp_path)
    root = _browse(hass, "")
    assert [(c.title, c.can_expand) for c in root.children] == [("Printer", True)]
    videos = _browse(hass, "e1").children
    assert [(v.title, v.identifier, v.can_play) for v in videos] == [
        ("vase · 1970-01-01 00:16", "e1/a", True)
    ]
    with _web(lambda _: httpx.Response(200, content=VIDEO)):
        played = asyncio.run(
            ElegooMediaSource(hass).async_resolve_media(MagicMock(identifier="e1/a"))
        )
    assert (played.url, played.mime_type) == (
        "/api/elegoo_printer/timelapse/e1/a",
        "video/mp4",
    )
    with pytest.raises(Unresolvable, match="no video"):
        asyncio.run(
            ElegooMediaSource(hass).async_resolve_media(MagicMock(identifier="e1"))
        )
    with pytest.raises(BrowseError, match="not available"):
        _browse(hass, "other")
    silent = _client()
    silent._send_command.side_effect = ElegooPrinterTimeoutError
    with pytest.raises(BrowseError, match="does not answer"):
        _browse(_hass(silent), "e1")


def test_the_page_answers_with_the_reason(tmp_path: Path) -> None:
    view = timelapse.ElegooTimelapseView(_hass(_client(), tmp_path))
    assert view.requires_auth
    answer = asyncio.run(view.get(MagicMock(), "e1", "b"))
    assert answer.status == 404
    assert "no video" in answer.text
