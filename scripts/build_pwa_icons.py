"""Pure-Python stdlib PWA icon generator (zero Pillow dependency)."""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

# Signature colors as RGBA tuples
DEEP = (18, 48, 56, 255)       # #123038
TEAL = (63, 125, 140, 255)     # #3f7d8c
ORANGE = (224, 128, 76, 255)   # #e0804c
PAPER = (246, 242, 233, 255)   # #f6f2e9
SAND = (212, 198, 174, 255)    # #d4c6ae
TRANSPARENT = (0, 0, 0, 0)


def _point_in_triangle(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
    cx: float,
    cy: float,
) -> bool:
    d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
    d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
    d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
    has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
    has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
    return not (has_neg and has_pos)


def _in_rounded_rect(x: float, y: float, size: float, radius: float) -> bool:
    if radius <= x <= size - radius or radius <= y <= size - radius:
        return True
    corners = (
        (radius, radius),
        (size - radius, radius),
        (radius, size - radius),
        (size - radius, size - radius),
    )
    return any(math.hypot(x - cx, y - cy) <= radius for cx, cy in corners)


def _chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + chunk_type + data + struct.pack("!I", crc)


def _write_png(path: Path, size: int) -> None:
    raw = bytearray()
    radius = size * 0.20
    sun_cx, sun_cy, sun_r = size * 0.70, size * 0.30, size * 0.13

    for y in range(size):
        raw.append(0)  # PNG filter type 0 (None)
        ny = y / size
        for x in range(size):
            nx = x / size
            if not _in_rounded_rect(x + 0.5, y + 0.5, float(size), radius):
                raw.extend(TRANSPARENT)
                continue

            # Subtle diagonal teal sheen on deep teal background
            color = TEAL if (nx * 0.6 + ny * 0.4) > 0.85 else DEEP

            # Sun orb
            if math.hypot(x + 0.5 - sun_cx, y + 0.5 - sun_cy) <= sun_r:
                color = ORANGE

            # Low-poly island underside
            if _point_in_triangle(nx, ny, 0.18, 0.60, 0.82, 0.60, 0.50, 0.86):
                color = SAND if nx < 0.50 else (164, 148, 124, 255)

            # Island peaks (left white-paper facet, right teal facet)
            if _point_in_triangle(nx, ny, 0.18, 0.60, 0.46, 0.34, 0.58, 0.60):
                color = PAPER
            if _point_in_triangle(nx, ny, 0.46, 0.34, 0.68, 0.44, 0.58, 0.60):
                color = (223, 214, 195, 255)
            if _point_in_triangle(nx, ny, 0.54, 0.60, 0.68, 0.44, 0.82, 0.60):
                color = TEAL

            # Subtle horizon bar
            if 0.88 <= ny <= 0.91 and 0.24 <= nx <= 0.76:
                color = PAPER

            raw.extend(color)

    ihdr = struct.pack("!IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    png_bytes = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")
    path.write_bytes(png_bytes)


ICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" rx="102" fill="#123038"/>
  <polygon points="330,0 512,0 512,512 220,512" fill="#3f7d8c" opacity="0.28"/>
  <circle cx="358" cy="154" r="66" fill="#e0804c"/>
  <polygon points="92,307 420,307 256,440" fill="#d4c6ae"/>
  <polygon points="256,307 420,307 256,440" fill="#a4947c"/>
  <polygon points="92,307 236,174 297,307" fill="#f6f2e9"/>
  <polygon points="236,174 348,225 297,307" fill="#dfd6c3"/>
  <polygon points="276,307 348,225 420,307" fill="#3f7d8c"/>
  <line x1="124" y1="458" x2="388" y2="458" stroke="#f6f2e9" stroke-width="10" stroke-linecap="round" opacity="0.75"/>
</svg>
"""


def build_icons(icons_dir: Path) -> None:
    """Generate icon.svg, icon-192.png, and icon-512.png into icons_dir."""
    icons_dir.mkdir(parents=True, exist_ok=True)
    (icons_dir / "icon.svg").write_text(ICON_SVG, encoding="utf-8")
    _write_png(icons_dir / "icon-192.png", 192)
    _write_png(icons_dir / "icon-512.png", 512)


if __name__ == "__main__":
    default_dir = Path(__file__).resolve().parent.parent / "site" / "icons"
    build_icons(default_dir)
    print(f"Generated PWA icons in {default_dir}")
