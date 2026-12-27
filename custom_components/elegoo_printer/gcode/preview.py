"""
A light copy of a G-code file: what the printer lays down, layer by layer.

It is what the Remote page draws a print from. The moves that extrude are kept as
lines, without the points nobody would miss, in a file of its own that takes a
few percent of the G-code. The picture the slicer put in the file comes along.

The file is gzip-compressed and holds, little-endian:

- ``ELP1``, then the length of the header (uint32);
- the header, JSON padded with spaces to a multiple of 4 bytes: ``unit`` (mm per
  step of the coordinates) and ``layers``, a list of ``[z, height, start]`` with
  the top of each layer, its thickness and where its lines start in the numbers
  below;
- the lines, int16: how many points, ``kind + 16 * tool``, then x and y of each.
"""

from __future__ import annotations

import base64
import binascii
import contextlib
import gzip
import json
import math
import re
import struct
import sys
from array import array
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Iterable
    from typing import BinaryIO

MAGIC = b"ELP1"
# 0.02 mm: 655 mm fit in 16 bits
UNIT = 0.02
_CHUNK_SIZE = 1 << 20
# How far a line may stray from the original, by size of the file. A large file
# makes a large preview, and is a large print that is looked at from further.
_TOLERANCES = ((30 << 20, 0.05), (100 << 20, 0.1))
_COARSE = 0.2
# Points of one line, well within an int16
_LONGEST_LINE = 20_000
# Pictures are small; anything else is not one
_LARGEST_PICTURE = 2 << 20

(OUTER, INNER, INFILL, SOLID, SKIN, SUPPORT, EXTRA) = range(7)
# Words of the slicers' ";TYPE:" comments, the first that fits
_KINDS = (
    (b"support", SUPPORT),
    (b"iron", SKIN),
    (b"top", SKIN),
    (b"bottom", SKIN),
    (b"skin", SKIN),
    (b"overhang", OUTER),
    (b"outer", OUTER),
    (b"external", OUTER),
    (b"inner", INNER),
    (b"perimeter", INNER),
    (b"solid", SOLID),
    (b"bridge", SOLID),
    (b"gap", SOLID),
    (b"fill", INFILL),
)
_LINE = re.compile(
    rb"^(?:"
    rb"G([0-3])[ \t]+([^;\r\n]*)"
    rb"|;TYPE:([^\r\n]*)"
    rb"|(;LAYER_CHANGE)"
    rb"|;Z:([\d.]+)"
    rb"|;HEIGHT:([\d.]+)"
    rb"|T(\d+)(?!\w)"
    rb"|G92[ \t]+([^;\r\n]*)"
    rb"|M8([23])(?!\w)"
    rb"|; (thumbnail(?:_\w+)? begin[^\r\n]*)"
    rb"|(; thumbnail)(?:_\w+)? end"
    rb")",
    re.MULTILINE,
)
(_MOVE, _ARGS, _TYPE, _LAYER, _Z, _HEIGHT, _TOOL, _RESET, _MODE, _BEGIN, _END) = range(
    1, 12
)
_PNG = b"\x89PNG\r\n\x1a\n"


class Preview(NamedTuple):
    """What a G-code file looks like."""

    lines: bytes
    layers: int
    picture: bytes | None


def kind_of(name: bytes) -> int | None:
    """Return the kind of a ``;TYPE:`` comment; None for what is not the print."""
    name = name.strip().lower()
    if name == b"custom":
        return None
    return next((kind for word, kind in _KINDS if word in name), EXTRA)


def tolerance_for(size: int) -> float:
    """Return how much detail to keep of a file of that size."""
    return next((mm for largest, mm in _TOLERANCES if size <= largest), _COARSE)


def read_preview(file: BinaryIO, size: int) -> Preview | None:
    """Read a G-code file; None when nothing in it can be drawn."""
    reader = _Reader(tolerance_for(size))
    rest = b""
    while chunk := file.read(_CHUNK_SIZE):
        chunk = rest + chunk
        end = chunk.rfind(b"\n") + 1
        rest = chunk[end:]
        reader.read(chunk[:end])
    reader.read(rest + b"\n")
    return reader.result()


class _Reader:
    """Follows the print head, and notes the lines it lays down."""

    def __init__(self, tolerance: float) -> None:
        self._strays = (2 * tolerance) ** 2
        self._x = self._y = self._z = self._e = 0.0
        self._absolute_e = False
        self._tool = 0
        self._kind: int | None = OUTER
        self._numbers = array("h")
        self._layers: list[list[float]] = []
        self._announced = False
        # The line that is being drawn
        self._line: list[tuple[float, float]] = []
        self._area = 0.0
        # The largest picture so far
        self._picture: bytes | None = None
        self._encoded: list[bytes] | None = None

    def read(self, text: bytes) -> None:
        """Read whole lines of the file."""
        # A picture is base64 in comments, which hold no other line of interest
        at = 0
        for match in _LINE.finditer(text):
            if self._encoded is not None:
                self._encoded.append(text[at : match.start()])
                at = match.end()
            which = match.lastindex
            if which == _ARGS:
                self._move(match.group(_MOVE), match.group(_ARGS))
            else:
                self._note(which, match.group(which))
                at = match.end()
        if self._encoded is not None:
            self._encoded.append(text[at:])

    @property
    def _drawn(self) -> bool:
        """Whether something of the layer was drawn already."""
        return bool(self._line) or len(self._numbers) > self._layers[-1][2]

    def _note(self, which: int | None, value: bytes) -> None:
        """Take in a line that is not a move."""
        if which == _TYPE:
            self._break()
            self._kind = kind_of(value)
        elif which == _LAYER:
            self._break()
            self._announced = True
            self._layers.append([0.0, 0.2, len(self._numbers)])
        elif which == _Z and self._announced:
            self._layers[-1][0] = float(value)
        elif which == _HEIGHT and self._announced and not self._drawn:
            # A bridge is thicker than its layer: the first one counts
            self._layers[-1][1] = float(value)
        elif which == _TOOL:
            self._break()
            self._tool = int(value)
        elif which == _RESET:
            words = (w for w in value.split() if w[:1] == b"E")
            self._e = float(next(words, b"E%f" % self._e)[1:])
        elif which == _MODE:
            self._absolute_e = value == b"2"
        elif which == _BEGIN:
            self._encoded = []
        elif which == _END:
            self._keep_picture()

    def _move(self, how: bytes, words: bytes) -> None:
        at: dict[bytes, float] = {}
        for word in words.split():
            with contextlib.suppress(ValueError):
                at[word[:1]] = float(word[1:])
        x, y = at.get(b"X", self._x), at.get(b"Y", self._y)
        i, j = at.get(b"I", 0.0), at.get(b"J", 0.0)
        self._z = at.get(b"Z", self._z)
        moved = b"X" in at or b"Y" in at
        extruded = at.get(b"E", 0.0)
        if self._absolute_e and b"E" in at:
            extruded, self._e = extruded - self._e, extruded
        curved = how in b"23" and (i or j)
        if extruded > 0 and (moved or curved) and self._kind is not None:
            if not self._line:
                self._begin()
            if curved:
                for point in _arc((self._x, self._y), (x, y), (i, j), how == b"2"):
                    self._to(*point)
            self._to(x, y)
        elif moved:
            self._break()
        self._x, self._y = x, y

    def _begin(self) -> None:
        if not self._announced and (
            not self._layers or abs(self._layers[-1][0] - self._z) > UNIT
        ):
            # A slicer that does not announce its layers: the height does
            below = self._layers[-1][0] if self._layers else 0.0
            thick = self._z - below
            self._layers.append(
                [self._z, thick if 0 < thick < 1 else 0.2, len(self._numbers)]
            )
        self._line = [(self._x, self._y)]
        self._area = 0.0

    def _to(self, x: float, y: float) -> None:
        """
        Go on to a point, without the one before if it makes no difference.

        The area cut off since the last point that was kept tells how far the
        original strays, as Cura does it: each point alone would always do.
        """
        line = self._line
        if len(line) > 1:
            (ax, ay), (bx, by) = line[-2], line[-1]
            area = self._area + (bx - ax) * (y - ay) - (by - ay) * (x - ax)
            length = (x - ax) ** 2 + (y - ay) ** 2
            # Never back over itself: that would lose the turning point
            ahead = (bx - ax) * (x - bx) + (by - ay) * (y - by) >= 0
            if ahead and area * area <= self._strays * length:
                line[-1] = (x, y)
                self._area = area
                return
            self._area = 0.0
            if len(line) >= _LONGEST_LINE:
                self._break()
                self._line = line = [(bx, by)]
        line.append((x, y))

    def _break(self) -> None:
        """End the line: the head travels, or something else begins."""
        line, self._line = self._line, []
        if len(line) < 2 or not self._layers:  # noqa: PLR2004
            return
        limit = 32767 * UNIT
        if any(abs(x) > limit or abs(y) > limit for x, y in line):
            return
        numbers = self._numbers
        numbers.append(len(line))
        numbers.append((self._kind or 0) + 16 * min(self._tool, 255))
        for x, y in line:
            numbers.append(round(x / UNIT))
            numbers.append(round(y / UNIT))

    def _keep_picture(self) -> None:
        encoded, self._encoded = self._encoded, None
        if not encoded:
            return
        try:
            picture = base64.b64decode(re.sub(rb"[;\s]", b"", b"".join(encoded)))
        except (binascii.Error, ValueError):
            return
        if (
            picture.startswith(_PNG)
            and len(self._picture or b"") < len(picture) <= _LARGEST_PICTURE
        ):
            self._picture = picture

    def result(self) -> Preview | None:
        """Return what was read."""
        self._break()
        if not self._numbers:
            return None
        header = json.dumps(
            {"unit": UNIT, "layers": [[z, h, int(at)] for z, h, at in self._layers]},
            separators=(",", ":"),
        ).encode()
        header += b" " * (-len(header) % 4)
        if sys.byteorder == "big":
            self._numbers.byteswap()
        content = (
            MAGIC + struct.pack("<I", len(header)) + header + self._numbers.tobytes()
        )
        return Preview(
            gzip.compress(content, 6, mtime=0), len(self._layers), self._picture
        )


def _arc(
    start: tuple[float, float],
    end: tuple[float, float],
    centre: tuple[float, float],
    clockwise: bool,  # noqa: FBT001
) -> Iterable[tuple[float, float]]:
    """Return the points between the ends of an arc, close enough to look round."""
    cx, cy = start[0] + centre[0], start[1] + centre[1]
    radius = math.hypot(*centre)
    first = math.atan2(start[1] - cy, start[0] - cx)
    turn = math.atan2(end[1] - cy, end[0] - cx) - first
    if clockwise:
        turn = turn - math.tau if turn >= -1e-9 else turn  # noqa: PLR2004
    elif turn <= 1e-9:  # noqa: PLR2004
        turn += math.tau
    # 0.02 mm between the arc and its chord
    step = 2 * math.acos(max(0.0, 1 - 0.02 / radius)) if radius > 0.02 else 1  # noqa: PLR2004
    steps = min(720, max(1, math.ceil(abs(turn) / step)))
    for n in range(1, steps):
        angle = first + turn * n / steps
        yield cx + radius * math.cos(angle), cy + radius * math.sin(angle)
