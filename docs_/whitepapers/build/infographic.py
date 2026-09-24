"""
SVG infographic generator for KoreNet module white papers.

Produces a single-panel illustrated infographic per module with:
  - sovereign navy + gold palette
  - central shield emblem holding the module acronym
  - six-pillar capability ring around the central shield
  - five-stage operational pipeline strip beneath the ring
  - integration badges listing upstream / downstream modules
  - three headline metric tiles

The output is a self-contained SVG string (no external asset references)
so it can be inlined directly into the paper's HTML for PDF rendering.
"""

from __future__ import annotations

import math
from html import escape

# Palette — sovereign navy + gold with subtle ivory accents.
NAVY_DEEP = "#061633"
NAVY = "#0a2250"
NAVY_MID = "#12306a"
GOLD_DARK = "#8c6a1d"
GOLD = "#c8a24c"
GOLD_LIGHT = "#eccb6c"
IVORY = "#f7f0d8"
PAPER = "#fbf9f2"
INK = "#14213d"

W, H = 1400, 1020


def _defs() -> str:
    return f"""
    <defs>
      <linearGradient id="goldFill" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%"  stop-color="{GOLD_LIGHT}"/>
        <stop offset="55%" stop-color="{GOLD}"/>
        <stop offset="100%" stop-color="{GOLD_DARK}"/>
      </linearGradient>
      <linearGradient id="navyFill" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%"  stop-color="{NAVY_MID}"/>
        <stop offset="100%" stop-color="{NAVY_DEEP}"/>
      </linearGradient>
      <linearGradient id="paperFill" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%"  stop-color="#ffffff"/>
        <stop offset="100%" stop-color="{PAPER}"/>
      </linearGradient>
      <radialGradient id="shieldGlow" cx="50%" cy="42%" r="60%">
        <stop offset="0%"   stop-color="{NAVY_MID}"/>
        <stop offset="75%"  stop-color="{NAVY}"/>
        <stop offset="100%" stop-color="{NAVY_DEEP}"/>
      </radialGradient>
      <filter id="softShadow" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur in="SourceAlpha" stdDeviation="3"/>
        <feOffset dx="0" dy="2" result="off"/>
        <feComponentTransfer><feFuncA type="linear" slope="0.35"/></feComponentTransfer>
        <feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge>
      </filter>
      <pattern id="guilloche" x="0" y="0" width="28" height="28" patternUnits="userSpaceOnUse">
        <path d="M0 14 Q7 0 14 14 T28 14" fill="none" stroke="{GOLD}" stroke-opacity="0.18" stroke-width="0.6"/>
      </pattern>
    </defs>
    """


def _frame() -> str:
    # Outer sovereign frame: ivory paper, double gold rule, navy corner pips.
    return f"""
    <rect x="0" y="0" width="{W}" height="{H}" fill="url(#paperFill)"/>
    <rect x="8" y="8" width="{W-16}" height="{H-16}" fill="url(#guilloche)"/>
    <rect x="18" y="18" width="{W-36}" height="{H-36}" fill="none" stroke="{GOLD}" stroke-width="2.2"/>
    <rect x="28" y="28" width="{W-56}" height="{H-56}" fill="none" stroke="{GOLD_DARK}" stroke-width="0.8"/>
    <g fill="{NAVY}">
      <circle cx="30" cy="30" r="4"/><circle cx="{W-30}" cy="30" r="4"/>
      <circle cx="30" cy="{H-30}" r="4"/><circle cx="{W-30}" cy="{H-30}" r="4"/>
    </g>
    """


def _shield(cx: float, cy: float, r: float, label: str) -> str:
    # Stylised heraldic shield with crown bar and central monogram.
    top = cy - r
    bottom = cy + r * 1.15
    side = r * 0.9
    path = (
        f"M {cx-side} {top+10} "
        f"L {cx+side} {top+10} "
        f"L {cx+side} {cy+0.2*r} "
        f"Q {cx+side} {bottom-8} {cx} {bottom} "
        f"Q {cx-side} {bottom-8} {cx-side} {cy+0.2*r} Z"
    )
    stars = []
    for i, (dx, dy) in enumerate(
        [(-0.45, -0.35), (0.45, -0.35), (-0.45, 0.25), (0.45, 0.25)]
    ):
        sx = cx + dx * side
        sy = cy + dy * r
        stars.append(_star(sx, sy, 10, GOLD_LIGHT))
    crown = _crown(cx, top + 4, r * 0.9)
    return f"""
    <g filter="url(#softShadow)">
      <path d="{path}" fill="url(#shieldGlow)" stroke="{GOLD}" stroke-width="3"/>
      <path d="{path}" fill="none" stroke="{GOLD_LIGHT}" stroke-width="0.8" opacity="0.55"
            transform="translate(3 3)"/>
      <line x1="{cx}" y1="{top+14}" x2="{cx}" y2="{bottom-6}" stroke="{GOLD}" stroke-width="1" opacity="0.45"/>
      {''.join(stars)}
      <text x="{cx}" y="{cy+8}" text-anchor="middle" font-family="'Cinzel','Playfair Display',serif"
            font-weight="700" font-size="38" fill="{GOLD_LIGHT}" letter-spacing="3">{escape(label)}</text>
      <text x="{cx}" y="{cy+38}" text-anchor="middle" font-family="'Cinzel',serif"
            font-weight="400" font-size="12" fill="{IVORY}" letter-spacing="4" opacity="0.8">SOVEREIGN</text>
    </g>
    {crown}
    """


def _crown(cx: float, cy: float, w: float) -> str:
    half = w * 0.42
    base_y = cy
    pts = [
        (cx - half, base_y),
        (cx - half * 0.62, base_y - w * 0.18),
        (cx - half * 0.3, base_y - w * 0.06),
        (cx, base_y - w * 0.26),
        (cx + half * 0.3, base_y - w * 0.06),
        (cx + half * 0.62, base_y - w * 0.18),
        (cx + half, base_y),
    ]
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return f"""
    <g filter="url(#softShadow)">
      <polygon points="{poly}" fill="url(#goldFill)" stroke="{GOLD_DARK}" stroke-width="1.4"/>
      <rect x="{cx-half}" y="{base_y+1}" width="{2*half}" height="6" fill="url(#goldFill)" stroke="{GOLD_DARK}" stroke-width="0.8"/>
      <circle cx="{cx}" cy="{base_y-w*0.30}" r="3.2" fill="{GOLD_LIGHT}" stroke="{GOLD_DARK}" stroke-width="0.6"/>
    </g>
    """


def _star(cx: float, cy: float, r: float, fill: str) -> str:
    pts = []
    for i in range(10):
        angle = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(angle), cy + rr * math.sin(angle)))
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return f'<polygon points="{poly}" fill="{fill}" stroke="{GOLD_DARK}" stroke-width="0.4"/>'


def _wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w_ in words:
        if len(cur) + 1 + len(w_) <= width:
            cur = (cur + " " + w_).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def _pillar_ring(
    cx: float, cy: float, r_inner: float, r_outer: float, pillars: list[tuple[str, str]]
) -> str:
    n = len(pillars)
    parts: list[str] = []
    # Connector arc behind everything.
    parts.append(
        f'<circle cx="{cx}" cy="{cy}" r="{(r_inner+r_outer)/2:.1f}" fill="none" '
        f'stroke="{GOLD}" stroke-width="0.8" stroke-dasharray="2 5" opacity="0.55"/>'
    )
    for i, (title, desc) in enumerate(pillars):
        angle = -math.pi / 2 + i * 2 * math.pi / n
        px = cx + (r_outer + 12) * math.cos(angle)
        py = cy + (r_outer + 12) * math.sin(angle)
        # connector line from ring to tile
        tx = cx + r_outer * math.cos(angle)
        ty = cy + r_outer * math.sin(angle)
        parts.append(
            f'<line x1="{tx:.1f}" y1="{ty:.1f}" x2="{px:.1f}" y2="{py:.1f}" '
            f'stroke="{GOLD}" stroke-width="1.1"/>'
        )
        parts.append(
            f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="5" fill="{GOLD}" stroke="{NAVY}" stroke-width="1"/>'
        )
        # pillar tile
        tw, th = 240, 70
        # position tile so it stays within frame, alternating around ring
        anchor_x = px
        anchor_y = py
        if anchor_x < cx:
            tile_x = anchor_x - tw + 6
            text_anchor = "end"
            text_x = tile_x + tw - 14
        else:
            tile_x = anchor_x - 6
            text_anchor = "start"
            text_x = tile_x + 14
        tile_y = anchor_y - th / 2
        parts.append(
            f'<rect x="{tile_x:.1f}" y="{tile_y:.1f}" width="{tw}" height="{th}" rx="8" '
            f'fill="url(#navyFill)" stroke="{GOLD}" stroke-width="1.2" filter="url(#softShadow)"/>'
        )
        parts.append(
            f'<rect x="{tile_x:.1f}" y="{tile_y:.1f}" width="{tw}" height="4" rx="2" fill="url(#goldFill)"/>'
        )
        parts.append(
            f'<text x="{text_x:.1f}" y="{tile_y+26:.1f}" text-anchor="{text_anchor}" '
            f'font-family="\'Cinzel\',\'Playfair Display\',serif" font-weight="700" font-size="14" '
            f'fill="{GOLD_LIGHT}" letter-spacing="1.4">{escape(title.upper())}</text>'
        )
        # wrap description
        desc_lines = _wrap(desc, 34)[:2]
        for j, line in enumerate(desc_lines):
            parts.append(
                f'<text x="{text_x:.1f}" y="{tile_y+46+j*14:.1f}" text-anchor="{text_anchor}" '
                f'font-family="\'Source Serif Pro\',Georgia,serif" font-size="11.5" '
                f'fill="{IVORY}">{escape(line)}</text>'
            )
    return "\n".join(parts)


def _pipeline(cx: float, y: float, width: float, stages: list[str]) -> str:
    n = len(stages)
    gap = 14
    stage_w = (width - gap * (n - 1)) / n
    parts = [f'<g transform="translate({cx-width/2:.1f} {y:.1f})">']
    for i, s in enumerate(stages):
        x = i * (stage_w + gap)
        # chevron-style pill
        notch = 14
        pts = (
            (
                f"{x},0 "
                f"{x+stage_w-notch},0 "
                f"{x+stage_w},22 "
                f"{x+stage_w-notch},44 "
                f"{x},44 "
                f"{x+notch},22"
            )
            if i > 0
            else (
                f"{x},0 "
                f"{x+stage_w-notch},0 "
                f"{x+stage_w},22 "
                f"{x+stage_w-notch},44 "
                f"{x},44"
            )
        )
        fill = "url(#navyFill)"
        parts.append(
            f'<polygon points="{pts}" fill="{fill}" stroke="{GOLD}" stroke-width="1.2"/>'
        )
        parts.append(
            f'<text x="{x+stage_w/2:.1f}" y="28" text-anchor="middle" '
            f'font-family="\'Cinzel\',serif" font-weight="700" font-size="14" '
            f'fill="{GOLD_LIGHT}" letter-spacing="2">{escape(s.upper())}</text>'
        )
        parts.append(
            f'<text x="{x+stage_w/2:.1f}" y="-8" text-anchor="middle" '
            f'font-family="\'Cinzel\',serif" font-size="11" fill="{NAVY}" letter-spacing="2">'
            f"STAGE {i+1:02d}</text>"
        )
    parts.append("</g>")
    return "\n".join(parts)


def _integrations(cx: float, y: float, integrations: list[str]) -> str:
    label = "INTEGRATION MESH"
    parts = [
        f'<text x="{cx:.1f}" y="{y:.1f}" text-anchor="middle" '
        f'font-family="\'Cinzel\',serif" font-weight="700" font-size="12" '
        f'fill="{NAVY}" letter-spacing="4">{label}</text>'
    ]
    # layout badges in a row
    n = len(integrations)
    badge_w = 150
    gap = 12
    total = n * badge_w + (n - 1) * gap
    start_x = cx - total / 2
    for i, name in enumerate(integrations):
        x = start_x + i * (badge_w + gap)
        by = y + 14
        parts.append(
            f'<rect x="{x:.1f}" y="{by:.1f}" width="{badge_w}" height="34" rx="17" '
            f'fill="{PAPER}" stroke="{GOLD}" stroke-width="1.2"/>'
        )
        parts.append(
            f'<circle cx="{x+17:.1f}" cy="{by+17:.1f}" r="9" fill="url(#goldFill)" stroke="{GOLD_DARK}" stroke-width="0.8"/>'
        )
        parts.append(
            f'<text x="{x+34:.1f}" y="{by+21:.1f}" font-family="\'Cinzel\',serif" '
            f'font-weight="700" font-size="12" fill="{NAVY}" letter-spacing="1.6">{escape(name.upper())}</text>'
        )
    return "\n".join(parts)


def _metric_tiles(cx: float, y: float, metrics: list[tuple[str, str, str]]) -> str:
    parts = []
    tile_w = 290
    tile_h = 96
    gap = 24
    total = len(metrics) * tile_w + (len(metrics) - 1) * gap
    start_x = cx - total / 2
    for i, (label, value, note) in enumerate(metrics):
        x = start_x + i * (tile_w + gap)
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{tile_w}" height="{tile_h}" rx="10" '
            f'fill="url(#paperFill)" stroke="{GOLD}" stroke-width="1.5" filter="url(#softShadow)"/>'
        )
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="6" height="{tile_h}" rx="3" fill="url(#goldFill)"/>'
        )
        parts.append(
            f'<text x="{x+22:.1f}" y="{y+26:.1f}" font-family="\'Cinzel\',serif" font-weight="700" '
            f'font-size="12" fill="{NAVY}" letter-spacing="2.2">{escape(label.upper())}</text>'
        )
        parts.append(
            f'<text x="{x+22:.1f}" y="{y+62:.1f}" font-family="\'Cinzel\',\'Playfair Display\',serif" '
            f'font-weight="700" font-size="28" fill="{NAVY_DEEP}" letter-spacing="1">{escape(value)}</text>'
        )
        # note wrapped
        for j, line in enumerate(_wrap(note, 36)[:2]):
            parts.append(
                f'<text x="{x+22:.1f}" y="{y+82+j*14:.1f}" font-family="\'Source Serif Pro\',Georgia,serif" '
                f'font-style="italic" font-size="11.5" fill="{INK}" opacity="0.75">{escape(line)}</text>'
            )
    return "\n".join(parts)


def render_infographic(slug: str, meta: dict) -> str:
    title = meta["name"]
    tagline = meta["tagline"]
    classification = meta["classification"]
    reference = meta["reference"]
    pillars = meta["pillars"]
    flow = meta["flow"]
    integrations = meta["integrations"][:6]  # clamp to 6 badges for layout
    metrics = meta["metrics"]

    # Acronym for shield: capital letters only, or prefix.
    letters = "".join(c for c in title if c.isalpha() and c.isupper())
    if len(letters) < 2:
        letters = title[:3].upper()
    shield_label = letters[:5]

    header = f"""
    <g>
      <rect x="40" y="40" width="{W-80}" height="80" fill="url(#navyFill)" stroke="{GOLD}" stroke-width="1.4"/>
      <rect x="40" y="40" width="{W-80}" height="6" fill="url(#goldFill)"/>
      <rect x="40" y="114" width="{W-80}" height="6" fill="url(#goldFill)"/>
      <text x="64" y="78" font-family="'Cinzel','Playfair Display',serif" font-weight="700" font-size="26"
            fill="{GOLD_LIGHT}" letter-spacing="4">{escape(title.upper())}</text>
      <text x="64" y="104" font-family="'Source Serif Pro',Georgia,serif" font-style="italic"
            font-size="14" fill="{IVORY}">{escape(tagline)}</text>
      <text x="{W-64}" y="78" text-anchor="end" font-family="'Cinzel',serif" font-weight="700"
            font-size="13" fill="{GOLD_LIGHT}" letter-spacing="3">{escape(reference)}</text>
      <text x="{W-64}" y="104" text-anchor="end" font-family="'Cinzel',serif"
            font-size="11" fill="{IVORY}" letter-spacing="3" opacity="0.85">{escape(classification.upper())}</text>
    </g>
    """

    center_x, center_y = W / 2, 400
    shield = _shield(center_x, center_y, 116, shield_label)
    ring = _pillar_ring(center_x, center_y, 130, 195, pillars)
    pipeline = _pipeline(center_x, 680, 1180, flow)
    integrations_panel = _integrations(center_x, 772, integrations)
    metric_tiles = _metric_tiles(center_x, 864, metrics)

    footer = f"""
    <g>
      <line x1="40" y1="{H-58}" x2="{W-40}" y2="{H-58}" stroke="{GOLD}" stroke-width="1.2"/>
      <text x="64" y="{H-32}" font-family="'Cinzel',serif" font-size="11" fill="{NAVY}" letter-spacing="3.6">
        KORENATION · SOVEREIGN AUTHORITY · KORE COLLECTIVE (PTY) LTD · REG. 2020/118214/07
      </text>
      <text x="{W-64}" y="{H-32}" text-anchor="end" font-family="'Cinzel',serif" font-size="11"
            fill="{NAVY}" letter-spacing="3.6">FIG. 1 — {escape(title.upper())} ARCHITECTURE</text>
    </g>
    """

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" preserveAspectRatio="xMidYMid meet">
{_defs()}
{_frame()}
{header}
{shield}
{ring}
{pipeline}
{integrations_panel}
{metric_tiles}
{footer}
</svg>"""
