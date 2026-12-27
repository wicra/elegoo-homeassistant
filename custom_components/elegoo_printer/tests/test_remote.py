"""Tests for the remote control page of the Centauri Carbon 2."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components import frontend
from homeassistant.config_entries import ConfigEntryState

from custom_components.elegoo_printer import definitions, remote
from custom_components.elegoo_printer.cc2.client import ElegooCC2Client
from custom_components.elegoo_printer.cc2.diagnosis import CC2Fault
from custom_components.elegoo_printer.sdcp.exceptions import (
    ElegooPrinterConnectionError,
)
from custom_components.elegoo_printer.sdcp.models.file_info import PrinterFile
from custom_components.elegoo_printer.sdcp.models.printer import PrinterData

SCRIPT = (Path(remote.__file__).parent / "frontend" / "remote.js").read_text("utf-8")


# Services, answers and messages the page names besides its entities
NOT_ENTITIES = {
    "call_service",
    "delete_file",
    "elegoo_printer",
    "make_timelapse",
    "move_axis",
    "no_answer",
    "not_taken",
    "not_tested",
    "second_try",
    "select_option",
    "set_percentage",
    "set_value",
    "start_print",
    "turn_off",
    "turn_on",
}


def _entry(client: object, state: ConfigEntryState = ConfigEntryState.LOADED) -> object:
    return SimpleNamespace(
        entry_id="one",
        domain="elegoo_printer",
        title="Printer",
        data={"id": "abc"},
        state=state,
        runtime_data=SimpleNamespace(
            api=SimpleNamespace(client=client),
            coordinator=MagicMock(),
            previews=None,
            print_log=None,
        ),
    )


def _entity(key: str, name: str, disabled_by: str | None = None) -> object:
    return SimpleNamespace(
        unique_id=f"abc_{key}", entity_id=name, disabled_by=disabled_by
    )


def _list_printers(entry: object, entities: list[object]) -> dict:
    hass, connection = MagicMock(), MagicMock()
    hass.config_entries.async_entries.return_value = [entry]
    with patch.object(remote, "er") as registry:
        registry.async_entries_for_config_entry.return_value = entities
        remote._ws_remote(hass, connection, {"id": 7})
    connection.send_result.assert_called_once()
    message_id, result = connection.send_result.call_args.args
    assert message_id == 7
    return result


def test_page_learns_which_entity_is_which() -> None:
    """A renamed entity is still found, one the user disabled is left out."""
    entry = _entry(MagicMock(spec=ElegooCC2Client))
    result = _list_printers(
        entry,
        [
            _entity("fault", "sensor.renamed_by_the_user"),
            _entity("box_fan", "fan.box", disabled_by="user"),
        ],
    )

    assert result["printers"] == [
        {
            "entry_id": "one",
            "title": "Printer",
            "entities": {"fault": "sensor.renamed_by_the_user"},
        }
    ]
    # Someone is looking
    entry.runtime_data.coordinator.async_watch.assert_called_once()


@pytest.mark.parametrize(
    "entry",
    [
        _entry(MagicMock()),
        _entry(MagicMock(spec=ElegooCC2Client), ConfigEntryState.SETUP_RETRY),
    ],
    ids=["another printer", "not loaded"],
)
def test_page_only_shows_a_cc2_that_is_loaded(entry: object) -> None:
    """The page knows this printer's commands, not those of the others."""
    assert _list_printers(entry, [])["printers"] == []


async def test_page_is_added_once_and_taken_away() -> None:
    """Two printers, or a reload, do not add a second page."""
    hass = MagicMock()
    hass.data = {frontend.DATA_PANELS: {}}
    hass.http.async_register_static_paths = AsyncMock()
    hass.config.language = "fr"
    hass.async_add_executor_job = AsyncMock(side_effect=lambda job: job())

    async def register(*_: object, **panel: str) -> None:
        hass.data[frontend.DATA_PANELS][panel["frontend_url_path"]] = panel

    with (
        patch.object(remote.panel_custom, "async_register_panel", register),
        patch.object(remote.websocket_api, "async_register_command") as command,
        patch.object(remote.frontend, "async_remove_panel") as remove,
    ):
        await remote.async_show_remote(hass)
        await remote.async_show_remote(hass)
        panel = hass.data[frontend.DATA_PANELS][remote.PAGE]
        # Browsers keep a script: a new version needs a new address
        assert re.search(r"\?v=[0-9a-f]{8}$", panel["module_url"])
        assert panel["sidebar_title"] == "Imprimante 3D"
        hass.http.async_register_static_paths.assert_awaited_once()
        assert command.call_count == 6

        remote.async_hide_remote(hass)
        remove.assert_called_once_with(hass, remote.PAGE)


def _ask_about(entry: object, filename: str) -> MagicMock:
    hass, connection = MagicMock(), MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    remote._ws_file(
        hass, connection, {"id": 7, "entry_id": "one", "filename": filename}
    )
    return connection


def test_page_learns_what_a_file_is_made_of() -> None:
    """The colours of a file are what its trays are chosen by."""
    client = MagicMock(spec=ElegooCC2Client)
    client.printer_data = PrinterData()
    client.printer_data.file_list = {
        "two.gcode": PrinterFile(
            {
                "filename": "two.gcode",
                "layer": 12,
                "print_time": 3600,
                "total_filament_used": 8.5,
                "color_map": [
                    {"t": 0, "color": "#000000", "name": "PLA"},
                    {"t": 3, "color": "#FFFFFF", "name": "PETG"},
                    {"t": True, "color": "#123456"},
                    "?",
                ],
            }
        )
    }
    entry = _entry(client)

    _ask_about(entry, "two.gcode").send_result.assert_called_once_with(
        7,
        {
            "filaments": [
                {"t": 0, "color": "#000000", "name": "PLA"},
                {"t": 3, "color": "#FFFFFF", "name": "PETG"},
            ],
            "grams": 8.5,
            "seconds": 3600,
            "layers": 12,
            "weights": [],
        },
    )
    for unknown in (_ask_about(entry, "x"), _ask_about(None, "two.gcode")):
        unknown.send_result.assert_not_called()
        assert unknown.send_error.call_args.args[1] == "not_found"


def _copies(tmp_path: Path) -> MagicMock:
    """Return a store that has a copy of two.gcode only."""
    copies = MagicMock(reading=None)
    copies.find = lambda name, _size=None: (
        {"key": "abc", "picture": True, "grams": [1.5]} if name == "two.gcode" else None
    )
    copies.path = lambda key, suffix: (
        tmp_path / f"{key}{suffix}" if key == "abc" else None
    )
    return copies


def _ask(command: object, entry: object, **message: str) -> MagicMock:
    hass, connection = MagicMock(), MagicMock()
    hass.config_entries.async_get_entry.return_value = entry
    with patch.object(
        remote, "async_sign_path", lambda _hass, path, _for: f"{path}?signed"
    ):
        command(hass, connection, {"id": 7, "entry_id": "one", **message})
    return connection


def _printer_with_files(tmp_path: Path) -> tuple[MagicMock, SimpleNamespace]:
    client = MagicMock(spec=ElegooCC2Client, is_idle=True)
    client.printer_data = PrinterData()
    client.printer_data.file_list = {
        name: PrinterFile({"filename": name, "size": 9})
        for name in ("two.gcode", "new.gcode")
    }
    entry = _entry(client)
    entry.runtime_data.previews = _copies(tmp_path)
    entry.runtime_data.print_log = MagicMock(
        prints=[{"task_id": "t1", "name": "two", "result": "complete"}],
        colors_of=lambda _client, _file: {0: "#000000"},
    )
    return client, entry


def test_page_is_shown_the_way_to_a_copy(tmp_path: Path) -> None:
    """The print that runs, the last one, or any file on the printer."""
    client, entry = _printer_with_files(tmp_path)
    previews = entry.runtime_data.previews
    address = "/api/elegoo_printer/preview/one/abc.3d?signed"

    # Nothing is printed: the last print
    answer = _ask(remote._ws_preview, entry).send_result.call_args.args[1]
    assert answer == {
        "filename": "two.gcode",
        "reading": False,
        "lines": address,
        "colors": {0: "#000000"},
    }
    previews.read_ahead.assert_not_called()

    # One that was not read yet is read, but not while something is printed
    for idle in (True, False):
        client.is_idle = idle
        answer = _ask(remote._ws_preview, entry, filename="new.gcode")
        assert answer.send_result.call_args.args[1]["lines"] is None
    previews.read_ahead.assert_called_once()

    client.printer_data.status.print_info.filename = "new.gcode"
    answer = _ask(remote._ws_preview, entry).send_result.call_args.args[1]
    assert answer["filename"] == "new.gcode"

    _ask(remote._ws_preview, None).send_error.assert_called_once()


def test_page_is_told_the_past_prints(tmp_path: Path) -> None:
    """With their picture when there is one."""
    _, entry = _printer_with_files(tmp_path)

    answer = _ask(remote._ws_prints, entry).send_result.call_args.args[1]
    assert answer["prints"] == [
        {
            "task_id": "t1",
            "name": "two",
            "result": "complete",
            "timelapse": "none",
            "drawn": True,
            "picture": "/api/elegoo_printer/preview/one/abc.png?signed",
        }
    ]
    entry.runtime_data.print_log = None
    _ask(remote._ws_prints, entry).send_error.assert_called_once()


async def test_an_app_lists_all_files_at_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The latest first, with their picture when there is one."""
    client, entry = _printer_with_files(tmp_path)
    client.printer_data.file_list["new.gcode"].created = datetime(
        2026, 1, 2, tzinfo=UTC
    )
    client.get_file_list = AsyncMock(side_effect=ElegooPrinterConnectionError("off"))
    monkeypatch.setattr(
        remote, "async_sign_path", lambda _hass, path, _for: f"{path}?signed"
    )
    hass, connection = MagicMock(), MagicMock()
    hass.config_entries.async_get_entry = {"one": entry}.get
    ask = remote._ws_files.__wrapped__

    await ask(hass, connection, {"id": 7, "entry_id": "one"})
    files = connection.send_result.call_args.args[1]["files"]
    assert [file["name"] for file in files] == ["new.gcode", "two.gcode"]
    assert files[0]["picture"] is None
    assert files[0]["weights"] == []
    assert files[1]["picture"] == "/api/elegoo_printer/preview/one/abc.png?signed"
    assert files[1]["weights"] == [1.5]
    assert files[1]["size"] == 9

    await ask(hass, connection, {"id": 8, "entry_id": "two"})
    connection.send_error.assert_called_once()


async def test_only_copies_are_served(tmp_path: Path) -> None:
    """Whatever else is asked for is not there."""
    _, entry = _printer_with_files(tmp_path)
    (tmp_path / "abc.3d").write_bytes(b"lines")
    hass = MagicMock()
    hass.config_entries.async_get_entry = {"one": entry}.get
    hass.async_add_executor_job = AsyncMock(side_effect=lambda job: job())
    view = remote.ElegooPreviewView(hass)
    assert view.requires_auth

    found = await view.get(MagicMock(), "one", "abc.3d")
    assert found.status == 200
    assert found.headers["Content-Encoding"] == "gzip"
    for entry_id, name in (
        ("one", "abc.png"),  # none was made
        ("one", "abc.py"),
        ("one", "abc"),
        ("one", "xyz.3d"),
        ("two", "abc.3d"),
    ):
        assert (await view.get(MagicMock(), entry_id, name)).status == 404


def test_page_only_uses_entities_that_exist() -> None:
    """A renamed key would silently empty a part of the page."""
    code = SCRIPT[SCRIPT.index("class ElegooRemote") :]
    used = set(re.findall(r'"([a-z][a-z0-9]*_[a-z0-9_]+)"', code)) - NOT_ENTITIES
    known = {
        description.key
        for group in vars(definitions).values()
        if isinstance(group, tuple | list)
        for description in group
        if hasattr(description, "key")
    }
    # Entities that have their own class
    known |= {"canvas_auto_refill", "chamber_camera", "print_file", "print_tray"}
    known |= {"spool_remaining"}

    assert len(used) > 30
    assert used <= known, used - known


def test_page_says_the_same_in_each_language() -> None:
    """No word is missing, and advice is about faults that exist."""
    texts = SCRIPT[: SCRIPT.index("const STEPS")]
    languages = re.split(r"^  (?:en|fr): \{$", texts, flags=re.MULTILINE)[1:]
    words = [set(re.findall(r"^    (\w+):", text, re.MULTILINE)) for text in languages]
    advice = [
        set(re.findall(r"^      (\w+):", text, re.MULTILINE)) for text in languages
    ]

    assert len(languages) == 2
    assert words[0] == words[1]
    assert advice[0] == advice[1]
    assert advice[0] <= {fault.value for fault in CC2Fault}
