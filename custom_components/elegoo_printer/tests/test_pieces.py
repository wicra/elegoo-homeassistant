"""Tests for the files that reach Home Assistant in pieces."""

from __future__ import annotations

import gzip
import tempfile
from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.elegoo_printer import _remove_quietly, _stage_upload, remote
from custom_components.elegoo_printer import pieces as module
from custom_components.elegoo_printer.pieces import ElegooUploadView, pieces_of

if TYPE_CHECKING:
    from pathlib import Path

GCODE = b"".join(b"G1 X%d Y%d E.1\n" % (i, i * 7 % 256) for i in range(5000))
PACKED = gzip.compress(GCODE)
HALF = len(PACKED) // 2


@pytest.fixture
def hass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Return a Home Assistant that keeps its temporary files in tmp_path."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    return MagicMock(
        data={}, async_add_executor_job=AsyncMock(side_effect=lambda job: job())
    )


async def _send(hass: MagicMock, *sent: tuple[int, bytes], size: int) -> str:
    upload_id = await pieces_of(hass).begin("part.gcode", size)
    for at, piece in sent:
        assert await pieces_of(hass).add(upload_id, at, piece) == HTTPStatus.OK
    return upload_id


async def test_a_file_is_put_together_again(hass: MagicMock, tmp_path: Path) -> None:
    """Also when a piece came twice, because its answer was lost."""
    upload_id = await _send(
        hass,
        (0, PACKED[:HALF]),
        (0, PACKED[:HALF]),
        (HALF, PACKED[HALF:]),
        size=len(GCODE),
    )
    name, staged, file = _stage_upload(hass, upload_id)
    assert name == "part.gcode"
    assert staged is not None
    assert file is not None
    assert staged.read_bytes() == GCODE
    assert file.size == len(GCODE)
    _remove_quietly(staged)
    assert list(tmp_path.iterdir()) == []
    # It can be used once
    with pytest.raises(ValueError, match="does not exist"):
        _stage_upload(hass, upload_id)


@pytest.mark.parametrize(
    ("sent", "size"),
    [
        (PACKED[:HALF], len(GCODE)),
        (PACKED, len(GCODE) + 1),
        (PACKED, len(GCODE) - 1),
        (b"", len(GCODE)),
        (b"not gzipped", 11),
    ],
    ids=["half", "shorter", "longer", "nothing", "something else"],
)
async def test_a_file_that_is_not_whole_is_refused(
    hass: MagicMock, tmp_path: Path, sent: bytes, size: int
) -> None:
    """Half a G-code would be printed as far as it goes."""
    upload_id = await _send(hass, *([(0, sent)] if sent else []), size=size)
    with pytest.raises(OSError):  # noqa: PT011
        _stage_upload(hass, upload_id)
    assert list(tmp_path.iterdir()) == []


async def test_pieces_come_in_order_and_not_without_end(hass: MagicMock) -> None:
    """What does not follow is refused, so that the app knows where it is."""
    upload_id = await _send(hass, (0, PACKED[:HALF]), size=10)
    add = pieces_of(hass).add
    assert await add(upload_id, HALF + 1, b"x") == HTTPStatus.CONFLICT
    assert await add(upload_id, HALF - 1, b"xy") == HTTPStatus.CONFLICT
    assert await add("pieces-other", 0, b"x") == HTTPStatus.NOT_FOUND
    much = bytes(module._MARGIN + 11)
    assert await add(upload_id, HALF, much) == HTTPStatus.REQUEST_ENTITY_TOO_LARGE


async def test_what_nobody_ends_is_dropped(
    hass: MagicMock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A phone that went away leaves nothing behind."""
    old = await _send(hass, (0, PACKED[:HALF]), size=len(GCODE))
    now = module.time.monotonic()
    monkeypatch.setattr(module.time, "monotonic", lambda: now + 4000)
    await _send(hass, size=5)
    assert await pieces_of(hass).add(old, HALF, b"x") == HTTPStatus.NOT_FOUND
    assert len(list(tmp_path.iterdir())) == 1


async def test_pieces_are_posted(hass: MagicMock) -> None:
    """Only someone signed in may, and a request that makes no sense is refused."""
    view = ElegooUploadView(hass)
    assert view.requires_auth
    upload_id = await _send(hass, size=len(GCODE))

    async def post(query: dict[str, str], body: bytes) -> int:
        request = MagicMock(query=query, read=AsyncMock(return_value=body))
        return (await view.post(request, upload_id)).status

    assert await post({"at": "0"}, PACKED[:HALF]) == HTTPStatus.OK
    assert await post({"at": str(HALF)}, PACKED[HALF:]) == HTTPStatus.OK
    for query, body in (({}, b"x"), ({"at": "x"}, b"x"), ({"at": "-1"}, b"x")):
        assert await post(query, body) == HTTPStatus.BAD_REQUEST
    assert await post({"at": "0"}, b"") == HTTPStatus.BAD_REQUEST


async def test_a_file_is_announced_for_a_printer(
    hass: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer holds the id to send it under."""
    connection = MagicMock()
    message = {"id": 7, "entry_id": "one", "filename": "a.gcode", "size": 5}
    monkeypatch.setattr(remote, "_client", lambda _entry: None)
    await remote._ws_upload.__wrapped__(hass, connection, message)
    connection.send_error.assert_called_once()

    monkeypatch.setattr(remote, "_client", lambda _entry: MagicMock())
    await remote._ws_upload.__wrapped__(hass, connection, message)
    upload_id = connection.send_result.call_args.args[1]["id"]
    assert module.is_in_pieces(upload_id)

    schema = remote._ws_upload._ws_schema
    asked = {"type": "elegoo_printer/upload", **message}
    assert schema(asked) == asked
    for wrong in ({"filename": "../a.gcode"}, {"filename": "a.txt"}, {"size": 0}):
        with pytest.raises(remote.vol.Invalid):
            schema({**asked, **wrong})
