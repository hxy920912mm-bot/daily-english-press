"""Deterministic inline low-poly island SVG generator (100% offline)."""

from __future__ import annotations

import hashlib
import random

# Signature Daily English Press palette
PALETTE = {
    "deep": "#123038",
    "deep_mid": "#1b4450",
    "teal": "#3f7d8c",
    "teal_light": "#6aa1ad",
    "orange": "#e0804c",
    "orange_soft": "#f0a36e",
    "paper": "#f6f2e9",
    "sand": "#dfd6c3",
    "gold": "#d49a2a",
}

CATEGORY_ACCENTS = {
    "生活": ("#e0804c", "#f0a36e", "#6aa1ad", "#3f7d8c"),
    "科技": ("#3f7d8c", "#6aa1ad", "#e0804c", "#1b4450"),
    "兴趣": ("#d49a2a", "#e0804c", "#6aa1ad", "#3f7d8c"),
}


def generate_island_svg(
    seed_str: str, category: str = "生活", compact: bool = False, css_class: str = ""
) -> str:
    """Return a crisp, self-contained inline low-poly floating island SVG."""
    digest = hashlib.sha256(f"{seed_str}:{category}".encode("utf-8")).hexdigest()
    rng = random.Random(int(digest[:12], 16))
    acc1, acc2, hill1, hill2 = CATEGORY_ACCENTS.get(category, CATEGORY_ACCENTS["生活"])

    w, h = (280, 160) if compact else (420, 260)
    cx = w * 0.52 + rng.uniform(-12, 12)
    base_y = h * (0.60 if compact else 0.58)
    span_x = w * (0.36 if compact else 0.35)

    # Sun/moon orb position
    sun_x = w * rng.uniform(0.18, 0.34) if rng.random() < 0.5 else w * rng.uniform(0.70, 0.84)
    sun_y = h * rng.uniform(0.20, 0.32)
    sun_r = (20 if compact else 30) + rng.uniform(-3, 4)

    # Floating island underside facets
    left_x = cx - span_x
    right_x = cx + span_x
    mid_l = cx - span_x * rng.uniform(0.32, 0.48)
    mid_r = cx + span_x * rng.uniform(0.28, 0.46)
    tip_x = cx + rng.uniform(-14, 14)
    tip_y = base_y + h * rng.uniform(0.24, 0.30)
    belly_y = base_y + h * rng.uniform(0.13, 0.17)

    # Top terrain ridges
    p1_x, p1_y = cx - span_x * 0.72, base_y - h * rng.uniform(0.08, 0.14)
    p2_x, p2_y = cx - span_x * 0.22, base_y - h * rng.uniform(0.18, 0.27)
    p3_x, p3_y = cx + span_x * 0.26, base_y - h * rng.uniform(0.11, 0.20)
    p4_x, p4_y = cx + span_x * 0.68, base_y - h * rng.uniform(0.05, 0.11)

    # Geometric pine / tower accents on the island
    tree1_x = cx - span_x * rng.uniform(0.45, 0.56)
    tree1_y = base_y - h * 0.04
    tree2_x = cx + span_x * rng.uniform(0.38, 0.54)
    tree2_y = base_y - h * 0.03
    beacon_x = p3_x
    beacon_y = p3_y

    # Subtle faceted wave ribbons beneath island
    wave_y1 = h * 0.88
    wave_y2 = h * 0.94

    # Small birds
    bird_y = h * rng.uniform(0.18, 0.30)
    bird_x = w * (0.68 if sun_x < w / 2 else 0.24)
    bs = 0.75 if compact else 1.0

    # Unique gradient ID per seed
    grad_id = f"bg-{digest[:8]}-{'s' if compact else 'l'}"

    cls_attr = f' class="{css_class}"' if css_class else ""
    parts = [
        f'<svg{cls_attr} xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="低多边形岛屿插画">',
        "<defs>",
        f'<linearGradient id="{grad_id}" x1="0" y1="0" x2="1" y2="1">',
        f'<stop offset="0%" stop-color="{PALETTE["deep"]}"/>',
        f'<stop offset="65%" stop-color="{PALETTE["deep_mid"]}"/>',
        f'<stop offset="100%" stop-color="{PALETTE["teal"]}"/>',
        "</linearGradient>",
        "</defs>",
        # Sky backdrop
        f'<rect width="{w}" height="{h}" rx="{12 if compact else 18}" fill="url(#{grad_id})"/>',
        # Soft sky polygons
        f'<polygon points="0,0 {w*0.58:.1f},0 {w*0.30:.1f},{h*0.48:.1f} 0,{h*0.35:.1f}" fill="{PALETTE["teal"]}" opacity="0.22"/>',
        f'<polygon points="{w*0.58:.1f},0 {w},0 {w},{h*0.42:.1f} {w*0.72:.1f},{h*0.52:.1f}" fill="{PALETTE["teal_light"]}" opacity="0.16"/>',
        # Sun orb with soft halo
        f'<circle cx="{sun_x:.1f}" cy="{sun_y:.1f}" r="{sun_r*1.45:.1f}" fill="{acc2}" opacity="0.18"/>',
        f'<circle cx="{sun_x:.1f}" cy="{sun_y:.1f}" r="{sun_r:.1f}" fill="{acc1}" opacity="0.92"/>',
        # Minimal horizon clouds
        f'<polygon points="{w*0.06:.1f},{h*0.44:.1f} {w*0.20:.1f},{h*0.39:.1f} {w*0.32:.1f},{h*0.44:.1f}" fill="{PALETTE["paper"]}" opacity="0.14"/>',
        f'<polygon points="{w*0.66:.1f},{h*0.46:.1f} {w*0.80:.1f},{h*0.41:.1f} {w*0.95:.1f},{h*0.46:.1f}" fill="{PALETTE["paper"]}" opacity="0.12"/>',
        # Floating island underside low-poly facets
        f'<polygon points="{left_x:.1f},{base_y:.1f} {mid_l:.1f},{belly_y:.1f} {cx:.1f},{base_y:.1f}" fill="{PALETTE["sand"]}" opacity="0.88"/>',
        f'<polygon points="{mid_l:.1f},{belly_y:.1f} {tip_x:.1f},{tip_y:.1f} {cx:.1f},{base_y:.1f}" fill="#c8baa0"/>',
        f'<polygon points="{cx:.1f},{base_y:.1f} {tip_x:.1f},{tip_y:.1f} {mid_r:.1f},{belly_y:.1f}" fill="#9e8e76"/>',
        f'<polygon points="{cx:.1f},{base_y:.1f} {mid_r:.1f},{belly_y:.1f} {right_x:.1f},{base_y:.1f}" fill="#b7a78e"/>',
        # Thin shadow rim separating top and bottom
        f'<polygon points="{left_x:.1f},{base_y:.1f} {right_x:.1f},{base_y:.1f} {mid_r:.1f},{base_y+5:.1f} {mid_l:.1f},{base_y+4:.1f}" fill="{PALETTE["deep"]}" opacity="0.20"/>',
        # Upper terrain faceted peaks
        f'<polygon points="{left_x:.1f},{base_y:.1f} {p1_x:.1f},{p1_y:.1f} {cx-span_x*0.08:.1f},{base_y:.1f}" fill="{hill1}"/>',
        f'<polygon points="{p1_x:.1f},{p1_y:.1f} {p2_x:.1f},{p2_y:.1f} {cx:.1f},{base_y:.1f}" fill="{PALETTE["paper"]}" opacity="0.92"/>',
        f'<polygon points="{p2_x:.1f},{p2_y:.1f} {p3_x:.1f},{p3_y:.1f} {cx:.1f},{base_y:.1f}" fill="{PALETTE["sand"]}"/>',
        f'<polygon points="{p2_x:.1f},{p2_y:.1f} {cx+span_x*0.02:.1f},{p2_y+((base_y-p2_y)*0.38):.1f} {p3_x:.1f},{p3_y:.1f}" fill="{acc2}" opacity="0.45"/>',
        f'<polygon points="{p3_x:.1f},{p3_y:.1f} {p4_x:.1f},{p4_y:.1f} {right_x:.1f},{base_y:.1f}" fill="{hill2}"/>',
        f'<polygon points="{cx:.1f},{base_y:.1f} {p3_x:.1f},{p3_y:.1f} {right_x:.1f},{base_y:.1f}" fill="{PALETTE["teal_light"]}" opacity="0.82"/>',
        # Geometric trees
        f'<polygon points="{tree1_x-9*bs:.1f},{tree1_y:.1f} {tree1_x:.1f},{tree1_y-28*bs:.1f} {tree1_x+9*bs:.1f},{tree1_y:.1f}" fill="{PALETTE["deep"]}"/>',
        f'<polygon points="{tree1_x:.1f},{tree1_y-28*bs:.1f} {tree1_x+9*bs:.1f},{tree1_y:.1f} {tree1_x:.1f},{tree1_y:.1f}" fill="{PALETTE["teal"]}"/>',
        f'<polygon points="{tree2_x-7*bs:.1f},{tree2_y:.1f} {tree2_x:.1f},{tree2_y-22*bs:.1f} {tree2_x+7*bs:.1f},{tree2_y:.1f}" fill="{acc1}"/>',
        # Small lighthouse / study beacon
        f'<polygon points="{beacon_x-4*bs:.1f},{beacon_y+2:.1f} {beacon_x-2.5*bs:.1f},{beacon_y-16*bs:.1f} {beacon_x+2.5*bs:.1f},{beacon_y-16*bs:.1f} {beacon_x+4*bs:.1f},{beacon_y+2:.1f}" fill="{PALETTE["paper"]}"/>',
        f'<circle cx="{beacon_x:.1f}" cy="{beacon_y-19*bs:.1f}" r="{3.2*bs:.1f}" fill="{acc1}"/>',
        # Subtle birds
        f'<path d="M {bird_x:.1f} {bird_y:.1f} q {5*bs:.1f} {-4*bs:.1f} {10*bs:.1f} 0 q {5*bs:.1f} {-4*bs:.1f} {10*bs:.1f} 0" fill="none" stroke="{PALETTE["paper"]}" stroke-width="{1.6*bs:.1f}" stroke-linecap="round" opacity="0.72"/>',
        f'<path d="M {bird_x+22*bs:.1f} {bird_y+12*bs:.1f} q {4*bs:.1f} {-3*bs:.1f} {8*bs:.1f} 0 q {4*bs:.1f} {-3*bs:.1f} {8*bs:.1f} 0" fill="none" stroke="{PALETTE["paper"]}" stroke-width="{1.3*bs:.1f}" stroke-linecap="round" opacity="0.55"/>',
        # Reflection / calm geometric water bands
        f'<polygon points="0,{wave_y1:.1f} {w*0.35:.1f},{wave_y1-5:.1f} {w*0.68:.1f},{wave_y1+3:.1f} {w},{wave_y1-4:.1f} {w},{h} 0,{h}" fill="{PALETTE["deep"]}" opacity="0.45"/>',
        f'<polygon points="0,{wave_y2:.1f} {w*0.42:.1f},{wave_y2-4:.1f} {w*0.76:.1f},{wave_y2+2:.1f} {w},{wave_y2-2:.1f} {w},{h} 0,{h}" fill="{PALETTE["teal_light"]}" opacity="0.22"/>',
        f'<line x1="{cx-span_x*0.36:.1f}" y1="{tip_y+10*bs:.1f}" x2="{cx+span_x*0.36:.1f}" y2="{tip_y+10*bs:.1f}" stroke="{PALETTE["paper"]}" stroke-width="1.5" opacity="0.25" stroke-linecap="round"/>',
        "</svg>",
    ]
    return "".join(parts)
