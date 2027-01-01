"""Deterministic offline low-poly bookplate island SVG (Editorial Notebook palette)."""

from __future__ import annotations

import hashlib
import random

# Harmonized with Personal Design Studio: editorial-notebook
INK = "#1C1917"
INK_SOFT = "#3A342F"
INDIGO = "#2B4C7E"
INDIGO_LIGHT = "#5C7FA8"
TERRACOTTA = "#B5482F"
TERRACOTTA_SOFT = "#E07A5F"
SAGE = "#2A6F4E"
SAGE_LIGHT = "#5A9B7B"
PAPER = "#FAF8F5"
PAPER_ALT = "#EFEAE1"
SAND = "#D4CBBF"
STONE = "#B3A89A"

CATEGORY_ACCENTS = {
    "生活": (TERRACOTTA, TERRACOTTA_SOFT, SAGE_LIGHT, SAGE),
    "科技": (INDIGO, INDIGO_LIGHT, TERRACOTTA_SOFT, INK_SOFT),
    "兴趣": ("#B8550A", TERRACOTTA_SOFT, SAGE_LIGHT, INDIGO),
}


def generate_island_svg(
    seed_str: str, category: str = "生活", compact: bool = False, css_class: str = ""
) -> str:
    """Return an inline bookplate low-poly island SVG in Editorial Notebook palette."""
    digest = hashlib.sha256(f"{seed_str}:{category}".encode("utf-8")).hexdigest()
    rng = random.Random(int(digest[:12], 16))
    acc1, acc2, hill1, hill2 = CATEGORY_ACCENTS.get(category, CATEGORY_ACCENTS["生活"])

    w, h = (280, 172) if compact else (400, 270)
    cx = w * 0.51 + rng.uniform(-10, 10)
    base_y = h * (0.60 if compact else 0.59)
    span_x = w * 0.35

    sun_x = w * rng.uniform(0.20, 0.32) if rng.random() < 0.5 else w * rng.uniform(0.70, 0.82)
    sun_y = h * rng.uniform(0.23, 0.33)
    sun_r = (20 if compact else 28) + rng.uniform(-2, 3)

    left_x, right_x = cx - span_x, cx + span_x
    mid_l = cx - span_x * rng.uniform(0.32, 0.46)
    mid_r = cx + span_x * rng.uniform(0.28, 0.44)
    tip_x = cx + rng.uniform(-12, 12)
    tip_y = base_y + h * rng.uniform(0.22, 0.28)
    belly_y = base_y + h * rng.uniform(0.12, 0.16)

    p1_x, p1_y = cx - span_x * 0.72, base_y - h * rng.uniform(0.08, 0.13)
    p2_x, p2_y = cx - span_x * 0.20, base_y - h * rng.uniform(0.18, 0.26)
    p3_x, p3_y = cx + span_x * 0.26, base_y - h * rng.uniform(0.11, 0.19)
    p4_x, p4_y = cx + span_x * 0.68, base_y - h * rng.uniform(0.05, 0.11)

    t1_x, t1_y = cx - span_x * rng.uniform(0.45, 0.56), base_y - h * 0.03
    t2_x, t2_y = cx + span_x * rng.uniform(0.38, 0.54), base_y - h * 0.02
    bx, by = p3_x, p3_y
    bs = 0.72 if compact else 1.0

    bird_x = w * (0.66 if sun_x < w / 2 else 0.22)
    bird_y = h * rng.uniform(0.20, 0.30)
    cls_attr = f' class="{css_class}"' if css_class else ""

    parts = [
        f'<svg{cls_attr} xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="藏书票风格低多边形岛屿插画">',
        # Warm paper plate with crisp double ink bookplate border
        f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="2" fill="{PAPER_ALT}" stroke="{INK}" stroke-width="1.5"/>',
        f'<rect x="7" y="7" width="{w-14}" height="{h-14}" rx="1" fill="{PAPER}" stroke="{STONE}" stroke-width="0.8"/>',
        # Soft sky wash polygons
        f'<polygon points="8,8 {w*0.58:.1f},8 {w*0.30:.1f},{h*0.50:.1f} 8,{h*0.38:.1f}" fill="{INDIGO_LIGHT}" opacity="0.10"/>',
        f'<polygon points="{w*0.58:.1f},8 {w-8},8 {w-8},{h*0.44:.1f} {w*0.70:.1f},{h*0.52:.1f}" fill="{TERRACOTTA_SOFT}" opacity="0.09"/>',
        # Subtle latitude engraving line
        f'<line x1="16" y1="{base_y+14:.1f}" x2="{w-16}" y2="{base_y+14:.1f}" stroke="{SAND}" stroke-width="0.8" stroke-dasharray="3 4"/>',
        # Engraved sun disc
        f'<circle cx="{sun_x:.1f}" cy="{sun_y:.1f}" r="{sun_r*1.32:.1f}" fill="{acc2}" opacity="0.16"/>',
        f'<circle cx="{sun_x:.1f}" cy="{sun_y:.1f}" r="{sun_r:.1f}" fill="{acc1}" opacity="0.90"/>',
        # Geometric clouds
        f'<polygon points="{w*0.09:.1f},{h*0.43:.1f} {w*0.21:.1f},{h*0.38:.1f} {w*0.33:.1f},{h*0.43:.1f}" fill="{SAND}" opacity="0.45"/>',
        f'<polygon points="{w*0.66:.1f},{h*0.46:.1f} {w*0.79:.1f},{h*0.41:.1f} {w*0.91:.1f},{h*0.46:.1f}" fill="{SAND}" opacity="0.40"/>',
        # Island underside facets (ink & warm stone engraving)
        f'<polygon points="{left_x:.1f},{base_y:.1f} {mid_l:.1f},{belly_y:.1f} {cx:.1f},{base_y:.1f}" fill="{SAND}"/>',
        f'<polygon points="{mid_l:.1f},{belly_y:.1f} {tip_x:.1f},{tip_y:.1f} {cx:.1f},{base_y:.1f}" fill="{STONE}"/>',
        f'<polygon points="{cx:.1f},{base_y:.1f} {tip_x:.1f},{tip_y:.1f} {mid_r:.1f},{belly_y:.1f}" fill="#8C8073"/>',
        f'<polygon points="{cx:.1f},{base_y:.1f} {mid_r:.1f},{belly_y:.1f} {right_x:.1f},{base_y:.1f}" fill="#A4988A"/>',
        # Top peaks
        f'<polygon points="{left_x:.1f},{base_y:.1f} {p1_x:.1f},{p1_y:.1f} {cx-span_x*0.08:.1f},{base_y:.1f}" fill="{hill1}" opacity="0.88"/>',
        f'<polygon points="{p1_x:.1f},{p1_y:.1f} {p2_x:.1f},{p2_y:.1f} {cx:.1f},{base_y:.1f}" fill="{PAPER_ALT}"/>',
        f'<polygon points="{p2_x:.1f},{p2_y:.1f} {p3_x:.1f},{p3_y:.1f} {cx:.1f},{base_y:.1f}" fill="{SAND}" opacity="0.85"/>',
        f'<polygon points="{p2_x:.1f},{p2_y:.1f} {cx+span_x*0.02:.1f},{p2_y+(base_y-p2_y)*0.36:.1f} {p3_x:.1f},{p3_y:.1f}" fill="{acc2}" opacity="0.48"/>',
        f'<polygon points="{p3_x:.1f},{p3_y:.1f} {p4_x:.1f},{p4_y:.1f} {right_x:.1f},{base_y:.1f}" fill="{hill2}" opacity="0.92"/>',
        f'<polygon points="{cx:.1f},{base_y:.1f} {p3_x:.1f},{p3_y:.1f} {right_x:.1f},{base_y:.1f}" fill="{INDIGO}" opacity="0.84"/>',
        # Crisp horizon ink outline across island rim
        f'<line x1="{left_x:.1f}" y1="{base_y:.1f}" x2="{right_x:.1f}" y2="{base_y:.1f}" stroke="{INK}" stroke-width="1.3"/>',
        # Minimal trees & beacon
        f'<polygon points="{t1_x-8*bs:.1f},{t1_y:.1f} {t1_x:.1f},{t1_y-26*bs:.1f} {t1_x+8*bs:.1f},{t1_y:.1f}" fill="{INK}"/>',
        f'<polygon points="{t1_x:.1f},{t1_y-26*bs:.1f} {t1_x+8*bs:.1f},{t1_y:.1f} {t1_x:.1f},{t1_y:.1f}" fill="{INDIGO}"/>',
        f'<polygon points="{t2_x-6*bs:.1f},{t2_y:.1f} {t2_x:.1f},{t2_y-20*bs:.1f} {t2_x+6*bs:.1f},{t2_y:.1f}" fill="{acc1}"/>',
        f'<polygon points="{bx-3.5*bs:.1f},{by+2:.1f} {bx-2*bs:.1f},{by-15*bs:.1f} {bx+2*bs:.1f},{by-15*bs:.1f} {bx+3.5*bs:.1f},{by+2:.1f}" fill="{PAPER}" stroke="{INK}" stroke-width="0.9"/>',
        f'<circle cx="{bx:.1f}" cy="{by-18*bs:.1f}" r="{3*bs:.1f}" fill="{acc1}"/>',
        # Engraved birds
        f'<path d="M {bird_x:.1f} {bird_y:.1f} q {5*bs:.1f} {-4*bs:.1f} {10*bs:.1f} 0 q {5*bs:.1f} {-4*bs:.1f} {10*bs:.1f} 0" fill="none" stroke="{INK_SOFT}" stroke-width="{1.3*bs:.1f}" stroke-linecap="round" opacity="0.68"/>',
        f'<path d="M {bird_x+20*bs:.1f} {bird_y+11*bs:.1f} q {4*bs:.1f} {-3*bs:.1f} {8*bs:.1f} 0 q {4*bs:.1f} {-3*bs:.1f} {8*bs:.1f} 0" fill="none" stroke="{INK_SOFT}" stroke-width="{1.1*bs:.1f}" stroke-linecap="round" opacity="0.52"/>',
        # Subtle water ripple rules beneath island tip
        f'<line x1="{cx-span_x*0.42:.1f}" y1="{tip_y+11*bs:.1f}" x2="{cx+span_x*0.42:.1f}" y2="{tip_y+11*bs:.1f}" stroke="{INK_SOFT}" stroke-width="1" opacity="0.45"/>',
        f'<line x1="{cx-span_x*0.24:.1f}" y1="{tip_y+18*bs:.1f}" x2="{cx+span_x*0.24:.1f}" y2="{tip_y+18*bs:.1f}" stroke="{TERRACOTTA}" stroke-width="0.9" opacity="0.55"/>',
        "</svg>",
    ]
    return "".join(parts)
