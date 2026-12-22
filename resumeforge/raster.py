"""Compare raw RGB scanlines from Poppler, without a second image decoder."""

from contextlib import ExitStack
from pathlib import Path
from typing import BinaryIO


def _header(stream: BinaryIO) -> tuple[int, int]:
    # Accept only the P6 format emitted by pdftoppm, not arbitrary image inputs.
    if stream.readline(8) != b"P6\n":
        raise ValueError("Unexpected raster format")
    width, height = map(int, stream.readline(32).split())
    if not (0 < width <= 4000 and 0 < height <= 4000) or stream.readline(8) != b"255\n":
        raise ValueError("Invalid raster dimensions or color depth")
    return width, height


def compare_pages(before: Path, after: Path, box: tuple[float, ...] | None) -> None:
    """Require an actual change, confined to the authorized rectangle at 144 dpi."""
    with ExitStack() as stack:
        a, b = [stack.enter_context(path.open("rb")) for path in (before, after)]
        width, height = _header(a)
        if _header(b) != (width, height):
            raise ValueError("Rendered geometry changed")
        left, top, right, bottom = (round(point * 2) for point in (box or (0, 0, 0, 0)))
        changed = False
        for y in range(height):
            x1, x2 = a.read(width * 3), b.read(width * 3)
            if len(x1) != width * 3 or len(x2) != width * 3:
                raise ValueError("Incomplete raster")
            if x1 == x2:
                continue
            changed = True
            end = (right + 1) * 3
            if (box is None or not top <= y <= bottom or x1[:left * 3] != x2[:left * 3]
                    or x1[end:] != x2[end:]):
                raise ValueError("Pixels changed outside approved region")
        if a.read(1) or b.read(1):
            raise ValueError("Unexpected raster data")
        if box is not None and not changed:
            raise ValueError("Replacement did not render")
