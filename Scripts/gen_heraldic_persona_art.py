"""
Generate bespoke heraldic color + outline PNGs for the 4 new QUEST agent
personas, replacing the initial-letter placeholders currently shipped in
MSTeamsNotification.Module/TeamsAgentManifests/{persona}/{color,outline}.png.

Output: 1024x1024 RGBA PNG with transparent background, per the Teams +
M365 Copilot icon contract. Heraldic vocabulary:

- frontliners: a crescent of four interlocked rings (the fleet) on a bend
  over a chevron, signifying operators-in-formation.
- hardkore-team: a steel gauntlet gripping a ring-gear, signifying the
  engineering core holding the machinery closed.
- quantum-satellite-mesh: three concentric orbit rings with a central
  eight-point compass star, signifying the orbiting sensor mesh.
- general-benjii: a five-point sovereign commander's star inside a
  laurel crown, signifying non-delegable command authority.
"""

from __future__ import annotations

import math
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path("/home/ubuntu/repos/KoreNet/MSTeamsNotification.Module/TeamsAgentManifests")
SIZE = 1024
GOLD = (212, 175, 55, 255)
CREAM = (247, 239, 214, 255)
OUTLINE_INK = (30, 32, 38, 255)

PERSONAS = {
    "frontliners": {"hex": "#E67E22", "rgb": (230, 126, 34, 255)},
    "hardkore-team": {"hex": "#2C3E50", "rgb": (44, 62, 80, 255)},
    "quantum-satellite-mesh": {"hex": "#0B3D91", "rgb": (11, 61, 145, 255)},
    "general-benjii": {"hex": "#4E342E", "rgb": (78, 52, 46, 255)},
}


def shield_path(size: int) -> list[tuple[float, float]]:
    """Approximate a heraldic escutcheon: flat top with slight dimple,
    curving sides, coming to a point about 92% of the way down."""
    s = size
    pts: list[tuple[float, float]] = []
    # Top edge
    pts.append((s * 0.18, s * 0.12))
    pts.append((s * 0.82, s * 0.12))
    # Right side curving down
    for i in range(1, 20):
        t = i / 19
        x = s * 0.82 + (s * 0.08) * math.sin(t * math.pi / 2)
        y = s * 0.12 + (s * 0.55) * t
        pts.append((x, y))
    # Tapering to the point
    pts.append((s * 0.90, s * 0.70))
    pts.append((s * 0.50, s * 0.92))
    pts.append((s * 0.10, s * 0.70))
    # Left side curving back up
    for i in range(1, 20):
        t = i / 19
        x = s * 0.18 - (s * 0.08) * math.sin((1 - t) * math.pi / 2)
        y = s * 0.12 + (s * 0.55) * (1 - t)
        pts.append((x, y))
    return pts


def base_canvas() -> Image.Image:
    return Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))


def draw_shield(
    img: Image.Image,
    fill: tuple[int, int, int, int],
    outline: tuple[int, int, int, int],
    stroke: int = 10,
) -> None:
    draw = ImageDraw.Draw(img)
    draw.polygon(shield_path(SIZE), fill=fill, outline=outline)
    # redraw border a little thicker
    pts = shield_path(SIZE)
    for i in range(len(pts)):
        a = pts[i]
        b = pts[(i + 1) % len(pts)]
        draw.line([a, b], fill=outline, width=stroke)


def draw_inner_border(
    img: Image.Image, color: tuple[int, int, int, int], inset: float = 0.04
) -> None:
    draw = ImageDraw.Draw(img)
    pts = [
        (
            (1 - inset) * (x - SIZE / 2) + SIZE / 2,
            (1 - inset) * (y - SIZE / 2) + SIZE / 2,
        )
        for (x, y) in shield_path(SIZE)
    ]
    for i in range(len(pts)):
        a = pts[i]
        b = pts[(i + 1) % len(pts)]
        draw.line([a, b], fill=color, width=6)


def emblem_frontliners(
    img: Image.Image, ink: tuple[int, int, int, int], accent: tuple[int, int, int, int]
) -> None:
    """Bend + chevron + four interlocked rings."""
    draw = ImageDraw.Draw(img)
    # chevron (V) at lower third
    cy = SIZE * 0.62
    draw.polygon(
        [
            (SIZE * 0.22, cy + SIZE * 0.06),
            (SIZE * 0.50, cy - SIZE * 0.04),
            (SIZE * 0.78, cy + SIZE * 0.06),
            (SIZE * 0.72, cy + SIZE * 0.10),
            (SIZE * 0.50, cy + SIZE * 0.03),
            (SIZE * 0.28, cy + SIZE * 0.10),
        ],
        fill=accent,
        outline=ink,
    )
    # four interlocked rings above the chevron (hands-of-fleet)
    r = SIZE * 0.065
    cx0 = SIZE * 0.30
    ring_y = SIZE * 0.36
    for i, offset in enumerate([0, SIZE * 0.14, SIZE * 0.28, SIZE * 0.42]):
        cx = cx0 + offset
        col = accent if i % 2 == 0 else ink
        draw.ellipse([(cx - r, ring_y - r), (cx + r, ring_y + r)], outline=col, width=8)


def emblem_hardkore(
    img: Image.Image, ink: tuple[int, int, int, int], accent: tuple[int, int, int, int]
) -> None:
    """Gauntlet gripping a gear. Gauntlet = three vertical bars with knuckles; gear = ring with teeth."""
    draw = ImageDraw.Draw(img)
    cx, cy = SIZE * 0.50, SIZE * 0.48
    # gear ring
    outer = SIZE * 0.22
    inner = SIZE * 0.14
    # teeth
    n_teeth = 12
    for i in range(n_teeth):
        a = (i / n_teeth) * 2 * math.pi
        t_outer = outer + SIZE * 0.035
        x1 = cx + math.cos(a - 0.12) * outer
        y1 = cy + math.sin(a - 0.12) * outer
        x2 = cx + math.cos(a + 0.12) * outer
        y2 = cy + math.sin(a + 0.12) * outer
        x3 = cx + math.cos(a + 0.08) * t_outer
        y3 = cy + math.sin(a + 0.08) * t_outer
        x4 = cx + math.cos(a - 0.08) * t_outer
        y4 = cy + math.sin(a - 0.08) * t_outer
        draw.polygon([(x1, y1), (x4, y4), (x3, y3), (x2, y2)], fill=accent, outline=ink)
    # gear ring itself
    draw.ellipse(
        [(cx - outer, cy - outer), (cx + outer, cy + outer)], outline=ink, width=10
    )
    draw.ellipse(
        [(cx - inner, cy - inner), (cx + inner, cy + inner)],
        outline=ink,
        width=10,
        fill=None,
    )
    # gauntlet fingers (three bars reaching up to gear from below)
    bar_w = SIZE * 0.06
    top_y = cy + SIZE * 0.02
    bottom_y = SIZE * 0.80
    for offset in (-SIZE * 0.10, 0, SIZE * 0.10):
        gx = cx + offset
        draw.rectangle(
            [(gx - bar_w / 2, top_y), (gx + bar_w / 2, bottom_y)],
            fill=accent,
            outline=ink,
            width=6,
        )
        # knuckle
        k = SIZE * 0.025
        draw.ellipse(
            [(gx - k, top_y + SIZE * 0.06 - k), (gx + k, top_y + SIZE * 0.06 + k)],
            fill=ink,
        )


def emblem_quantum(
    img: Image.Image, ink: tuple[int, int, int, int], accent: tuple[int, int, int, int]
) -> None:
    """Three concentric orbits + eight-point compass star."""
    draw = ImageDraw.Draw(img)
    cx, cy = SIZE * 0.50, SIZE * 0.50
    # orbit rings at three tilts
    for ry, col, w in [
        (SIZE * 0.12, accent, 8),
        (SIZE * 0.17, accent, 6),
        (SIZE * 0.23, accent, 4),
    ]:
        draw.ellipse(
            [(cx - SIZE * 0.26, cy - ry), (cx + SIZE * 0.26, cy + ry)],
            outline=col,
            width=w,
        )
    # compass star 8 points
    points: list[tuple[float, float]] = []
    r_long = SIZE * 0.11
    r_short = SIZE * 0.045
    for i in range(16):
        r = r_long if i % 2 == 0 else r_short
        a = (i / 16) * 2 * math.pi - math.pi / 2
        points.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    draw.polygon(points, fill=accent, outline=ink)
    # satellite dots on outer orbit
    for a_deg in (30, 150, 270):
        a = math.radians(a_deg)
        sx = cx + math.cos(a) * SIZE * 0.26
        sy = cy + math.sin(a) * SIZE * 0.23
        s = SIZE * 0.015
        draw.ellipse([(sx - s, sy - s), (sx + s, sy + s)], fill=ink)


def emblem_benjii(
    img: Image.Image, ink: tuple[int, int, int, int], accent: tuple[int, int, int, int]
) -> None:
    """Sovereign five-point star inside a laurel wreath."""
    draw = ImageDraw.Draw(img)
    cx, cy = SIZE * 0.50, SIZE * 0.50
    # laurel wreath — two arcs of leaves
    for side in (-1, 1):
        for i in range(7):
            t = i / 6
            angle_deg = -85 + 170 * t
            if side < 0:
                angle_deg = 180 - angle_deg
            a = math.radians(angle_deg)
            lx = cx + math.cos(a) * SIZE * 0.20
            ly = cy + math.sin(a) * SIZE * 0.20
            leaf_w = SIZE * 0.04
            leaf_h = SIZE * 0.018
            # rotate via bounding-box rotation trick: draw small polygon
            draw.ellipse(
                [(lx - leaf_w, ly - leaf_h), (lx + leaf_w, ly + leaf_h)],
                fill=accent,
                outline=ink,
            )
    # five-point star
    r_long = SIZE * 0.12
    r_short = SIZE * 0.055
    points = []
    for i in range(10):
        r = r_long if i % 2 == 0 else r_short
        a = (i / 10) * 2 * math.pi - math.pi / 2
        points.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    draw.polygon(points, fill=accent, outline=ink)


EMBLEMS = {
    "frontliners": emblem_frontliners,
    "hardkore-team": emblem_hardkore,
    "quantum-satellite-mesh": emblem_quantum,
    "general-benjii": emblem_benjii,
}


def font_or_default(size: int) -> ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_banner(
    img: Image.Image,
    text: str,
    fill: tuple[int, int, int, int],
    ink: tuple[int, int, int, int],
) -> None:
    draw = ImageDraw.Draw(img)
    # banner ribbon under the shield base
    bx0, bx1 = SIZE * 0.14, SIZE * 0.86
    by0, by1 = SIZE * 0.84, SIZE * 0.94
    draw.polygon(
        [
            (bx0, by0),
            (bx1, by0),
            (bx1 - SIZE * 0.02, (by0 + by1) / 2),
            (bx1, by1),
            (bx0, by1),
            (bx0 + SIZE * 0.02, (by0 + by1) / 2),
        ],
        fill=fill,
        outline=ink,
    )
    font = font_or_default(38)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text(
        ((SIZE - tw) / 2, (by0 + by1) / 2 - th / 2 - 2), text, fill=ink, font=font
    )


def render_color(persona: str) -> Image.Image:
    img = base_canvas()
    rgb = PERSONAS[persona]["rgb"]
    draw_shield(img, fill=rgb, outline=GOLD, stroke=14)
    draw_inner_border(img, CREAM, inset=0.035)
    EMBLEMS[persona](img, ink=CREAM, accent=GOLD)
    draw_banner(img, persona.upper().replace("-", " "), fill=CREAM, ink=rgb)
    return img


def render_outline(persona: str) -> Image.Image:
    img = base_canvas()
    draw_shield(img, fill=(0, 0, 0, 0), outline=OUTLINE_INK, stroke=12)
    draw_inner_border(img, OUTLINE_INK, inset=0.035)
    # outline variant is monochrome line-art — use ink for both fill and
    # stroke so polygons drawn with fill=accent (gear teeth, chevron, laurel
    # leaves, orbit compass star) still render as solid black silhouettes
    # rather than disappearing behind a transparent fill.
    EMBLEMS[persona](img, ink=OUTLINE_INK, accent=OUTLINE_INK)
    return img


def main() -> None:
    for persona in PERSONAS:
        out_dir = ROOT / persona
        out_dir.mkdir(parents=True, exist_ok=True)
        color_img = render_color(persona)
        outline_img = render_outline(persona)
        color_img.save(out_dir / "color.png", "PNG")
        outline_img.save(out_dir / "outline.png", "PNG")
        print(f"wrote {out_dir}/color.png  {color_img.size}  {color_img.mode}")
        print(f"wrote {out_dir}/outline.png {outline_img.size} {outline_img.mode}")


if __name__ == "__main__":
    main()
