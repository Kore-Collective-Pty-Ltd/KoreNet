"""Artistic infographic rendering for global sovereign mesh topology atlases."""
from __future__ import annotations

import math
import random
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageFont

from korenet_infrastructure.sovereign.corridor_topology_diagram import _fmt_money
from korenet_infrastructure.sovereign.global_topology_atlas import (
    CONTINENT_COLORS,
    CONTINENT_LABELS,
    CONTINENT_ORDER,
    CREST_PATH,
    GOLD,
    HUB_EDGE_ID,
    NAVY,
    PLATFORM_VERSION,
    SLATE,
    AtlasEdge,
    AtlasNode,
)

DEEP_SPACE = (8, 18, 38)
COSMOS = (15, 32, 68)
AURORA_TEAL = (45, 212, 191)
AURORA_VIOLET = (139, 92, 246)
STAR_MIST = (148, 163, 184)
GOLD_BRIGHT = (252, 211, 77)
GOLD_DIM = (180, 142, 87)
HUB_CORE = (255, 248, 220)

ARTISTIC_HEADER_H = 132
ARTISTIC_FOOTER_H = 42
DIAGRAM_PAD = 14
# Landscape A4 aspect (points)  keeps PDF mesh pages edge-to-edge without letterboxing.
A4_LANDSCAPE_ASPECT = 842.0 / 595.0


def _font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = (
        ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf"]
    )
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _lerp(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def _compact_money(amount: float, currency: str = "USD") -> str:
    sym = {"USD": "$", "ZAR": "R", "EUR": "EUR ", "GBP": "GBP "}.get(currency, "")
    if amount >= 1_000_000_000_000:
        return f"{sym}{amount / 1_000_000_000_000:.1f}T"
    if amount >= 1_000_000_000:
        return f"{sym}{amount / 1_000_000_000:.1f}B"
    if amount >= 1_000_000:
        return f"{sym}{amount / 1_000_000:.1f}M"
    if amount >= 1_000:
        return f"{sym}{amount / 1_000:.1f}K"
    return _fmt_money(amount, currency)


def _bezier4(
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    p3: Tuple[float, float],
    steps: int = 48,
) -> List[Tuple[float, float]]:
    pts: List[Tuple[float, float]] = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def _diagram_bounds(height: int, header_h: int = ARTISTIC_HEADER_H, footer_h: int = ARTISTIC_FOOTER_H) -> Tuple[int, int]:
    top = header_h + DIAGRAM_PAD
    bottom = height - footer_h - DIAGRAM_PAD
    return top, bottom


def _clamp_nodes_to_diagram(nodes: List[AtlasNode], top: int, bottom: int) -> None:
    for n in nodes:
        if n.y < top:
            n.y = top
        if n.y + n.h > bottom:
            n.y = max(top, bottom - n.h)


def _expand_layout_to_fill_diagram(
    nodes: List[AtlasNode],
    *,
    width: int,
    top: int,
    bottom: int,
    side_pad: int = 24,
    fill: float = 0.92,
    max_scale: float = 1.42,
) -> None:
    """Uniform scale + center so entities occupy most of the diagram zone."""
    if not nodes:
        return
    xs = [n.x for n in nodes] + [n.x + n.w for n in nodes]
    ys = [n.y for n in nodes] + [n.y + n.h for n in nodes]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    box_w = max(max_x - min_x, 1.0)
    box_h = max(max_y - min_y, 1.0)
    target_w = max(width - 2 * side_pad, 1.0)
    target_h = max((bottom - top) * fill, 1.0)
    scale = min(target_w / box_w, target_h / box_h, max_scale)
    if scale <= 1.02:
        return
    cx0 = (min_x + max_x) / 2
    cy0 = (min_y + max_y) / 2
    tcx = width / 2
    tcy = top + (bottom - top) * 0.50
    for n in nodes:
        ncx = n.x + n.w / 2
        ncy = n.y + n.h / 2
        n.w = int(n.w * scale)
        n.h = int(n.h * scale)
        n.x = tcx + (ncx - cx0) * scale - n.w / 2
        n.y = tcy + (ncy - cy0) * scale - n.h / 2
    _clamp_nodes_to_diagram(nodes, top, bottom)


def layout_global_artistic(
    nodes: List[AtlasNode],
    width: int,
    height: int,
    *,
    header_h: int = ARTISTIC_HEADER_H,
    footer_h: int = ARTISTIC_FOOTER_H,
) -> None:
    """Arc-orbit layout confined below the header band."""
    top, bottom = _diagram_bounds(height, header_h, footer_h)
    diagram_h = bottom - top
    cx = width / 2
    cy = top + diagram_h / 2
    orbit_r = min(width * 0.34, diagram_h * 0.40)

    hub = next((n for n in nodes if n.is_hub), None)
    by_continent: Dict[str, List[AtlasNode]] = {c: [] for c in CONTINENT_ORDER}
    for n in nodes:
        if n.is_hub:
            n.w, n.h = 200, 74
        else:
            by_continent.setdefault(n.continent, []).append(n)

    ring_angles = {
        "europe": -math.pi / 2 + 0.22,
        "africa": math.pi * 0.72,
        "americas": math.pi * 1.05,
        "asia_pacific": math.pi * 0.08,
        "middle_east": -math.pi / 6 + 0.12,
    }

    for cont, group in by_continent.items():
        if not group:
            continue
        center_a = ring_angles.get(cont, 0)
        span = min(math.pi * 1.02, max(0.52, len(group) * 0.12))
        for i, n in enumerate(group):
            n.w = 182
            n.h = max(68, n.h)
            t = i / max(len(group) - 1, 1)
            a = center_a - span / 2 + span * t
            jitter = math.sin(i * 2.1) * 8
            r = orbit_r + jitter
            n.x = cx + r * math.cos(a) - n.w / 2
            n.y = cy + r * math.sin(a) - n.h / 2

    if hub:
        hub.x, hub.y = cx - hub.w / 2, cy - hub.h / 2
    _clamp_nodes_to_diagram(nodes, top, bottom)


def layout_continent_artistic(
    nodes: List[AtlasNode],
    width: int,
    height: int,
    *,
    header_h: int = ARTISTIC_HEADER_H,
    footer_h: int = ARTISTIC_FOOTER_H,
) -> None:
    """Regional fan layout below header with hub at top of diagram zone."""
    top, bottom = _diagram_bounds(height, header_h, footer_h)
    hub = next((n for n in nodes if n.is_hub), None)
    banks = [n for n in nodes if not n.is_hub]

    if hub:
        hub.w, hub.h = 228, 82
        hub.x = width / 2 - hub.w / 2
        hub.y = top + 6

    cols = max(1, min(5, int(math.ceil(math.sqrt(max(1, len(banks)))))))
    gap = 12
    grid_y0 = top + (78 if hub else 8)
    for i, n in enumerate(banks):
        row, col = divmod(i, cols)
        n.w = 178
        n.h = max(66, n.h)
        total_w = cols * n.w + (cols - 1) * gap
        x0 = (width - total_w) / 2
        n.x = x0 + col * (n.w + gap)
        n.y = grid_y0 + row * (n.h + gap)

    _expand_layout_to_fill_diagram(nodes, width=width, top=top, bottom=bottom)
    _clamp_nodes_to_diagram(nodes, top, bottom)


def create_artistic_canvas(
    width: int,
    height: int,
    hub_xy: Tuple[float, float],
    *,
    header_h: int = ARTISTIC_HEADER_H,
    footer_h: int = ARTISTIC_FOOTER_H,
) -> Image.Image:
    """Deep-space background; effects only in diagram zone (not header)."""
    img = Image.new("RGB", (width, height), DEEP_SPACE)
    draw = ImageDraw.Draw(img)
    hx, hy = hub_xy
    top, bottom = _diagram_bounds(height, header_h, footer_h)

    for y in range(height):
        t = y / max(height - 1, 1)
        col = _lerp(DEEP_SPACE, COSMOS, t * 0.85)
        draw.line([(0, y), (width, y)], fill=col)

    draw.rectangle((0, 0, width, header_h), fill=NAVY)

    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    max_glow = min(380, int((bottom - top) * 0.55))
    for r in range(max_glow, 40, -16):
        alpha = max(3, int(50 * (1 - r / max(max_glow, 1))))
        gd.ellipse((hx - r, hy - r, hx + r, hy + r), fill=(60, 100, 180, alpha))
    img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
    draw = ImageDraw.Draw(img)

    orbit_r = min(width, bottom - top) * 0.36
    for ring, col in ((orbit_r, (50, 80, 140)), (orbit_r * 1.1, (40, 65, 110))):
        draw.ellipse(
            (hx - ring, hy - ring * 0.92, hx + ring, hy + ring * 0.92),
            outline=col,
            width=1,
        )

    rng = random.Random(7)
    for _ in range(70):
        px = rng.randint(20, width - 20)
        py = rng.randint(top + 10, bottom - 10)
        br = rng.randint(80, 200)
        draw.ellipse((px, py, px + 1, py + 1), fill=(br, br, br + 20))

    return img


def draw_artistic_header(
    draw: ImageDraw.ImageDraw,
    img: Image.Image,
    *,
    width: int,
    title: str,
    subtitle: str,
    accent: Tuple[int, int, int],
    kpis: Sequence[Tuple[str, str]],
) -> int:
    bar_h = ARTISTIC_HEADER_H
    for y in range(bar_h):
        t = y / max(bar_h - 1, 1)
        col = _lerp(accent, (20, 40, 80), t * 0.5)
        draw.line([(0, y), (width, y)], fill=col)
    draw.rectangle((0, bar_h - 4, width, bar_h), fill=GOLD_BRIGHT)

    if CREST_PATH.is_file():
        try:
            crest = Image.open(CREST_PATH).convert("RGBA")
            crest = crest.resize((76, 76), Image.Resampling.LANCZOS)
            img.paste(crest, (26, 22), crest)
        except OSError:
            pass

    tx = 116 if CREST_PATH.is_file() else 28
    draw.text((tx, 20), title, fill="white", font=_font(32, bold=True))
    draw.text((tx, 56), subtitle, fill=GOLD_BRIGHT, font=_font(14))
    draw.text(
        (width - 28, 56),
        datetime.now(timezone.utc).strftime("%d %b %Y  %H:%M UTC"),
        fill=STAR_MIST,
        font=_font(11),
        anchor="ra",
    )

    px = tx
    for label, value in kpis[:4]:
        pw = max(120, len(label) * 7 + len(value) * 9)
        draw.rounded_rectangle((px, 88, px + pw, 118), radius=16, fill=(25, 45, 85), outline=GOLD_DIM, width=1)
        draw.text((px + 14, 92), label.upper(), fill=STAR_MIST, font=_font(8))
        draw.text((px + 14, 102), value, fill="white", font=_font(12, bold=True))
        px += pw + 14
    return bar_h


def draw_artistic_footer(draw: ImageDraw.ImageDraw, width: int, height: int, text: str) -> None:
    fh = ARTISTIC_FOOTER_H
    draw.rectangle((0, height - fh, width, height), fill=(5, 12, 28))
    draw.line([(0, height - fh), (width, height - fh)], fill=GOLD_DIM, width=2)
    draw.text((28, height - 28), text[:150], fill=STAR_MIST, font=_font(10))
    draw.text((width - 28, height - 28), f"v{PLATFORM_VERSION}", fill=GOLD_BRIGHT, font=_font(10), anchor="ra")


def draw_artistic_legend(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    lx, ly = width - 280, height - ARTISTIC_FOOTER_H - 108
    draw.rounded_rectangle((lx, ly, width - 20, ly + 96), radius=14, fill=(20, 35, 65), outline=GOLD_DIM, width=1)
    draw.text((lx + 16, ly + 12), "LEGEND", fill=GOLD_BRIGHT, font=_font(11, bold=True))
    rows = [
        (GOLD_BRIGHT, "Sovereign hub spoke"),
        (AURORA_TEAL, "Live balance"),
        (NAVY, "Control nucleus"),
    ]
    y = ly + 34
    for col, lbl in rows:
        draw.ellipse((lx + 16, y + 2, lx + 28, y + 14), fill=col)
        draw.text((lx + 36, y), lbl, fill=(220, 228, 240), font=_font(9))
        y += 20


def _node_anchor(n: AtlasNode, toward: Tuple[float, float]) -> Tuple[float, float]:
    cx, cy = n.x + n.w / 2, n.y + n.h / 2
    tx, ty = toward
    dx, dy = tx - cx, ty - cy
    if abs(dx) > abs(dy):
        return (n.x + n.w if dx > 0 else n.x, cy)
    return (cx, n.y + n.h if dy > 0 else n.y)


def draw_artistic_edge(
    draw: ImageDraw.ImageDraw,
    src: AtlasNode,
    dst: AtlasNode,
    *,
    hub_spoke: bool,
    diagram_top: int,
) -> None:
    if hub_spoke and not (src.is_hub or dst.is_hub):
        return
    sx, sy = _node_anchor(src, (dst.x + dst.w / 2, dst.y + dst.h / 2))
    dx, dy = _node_anchor(dst, (src.x + src.w / 2, src.y + src.h / 2))
    if min(sy, dy) < diagram_top + 4:
        return
    mx = (sx + dx) / 2
    my = (sy + dy) / 2 - (42 if src.is_hub or dst.is_hub else 18)
    pts = _bezier4((sx, sy), (sx + (mx - sx) * 0.4, sy + (my - sy) * 0.6), (dx + (mx - dx) * 0.4, dy + (my - dy) * 0.6), (dx, dy))
    is_hub = src.is_hub or dst.is_hub
    glow_col = (80, 60, 30) if is_hub else (25, 45, 75)
    line_col = GOLD_BRIGHT if is_hub else AURORA_VIOLET
    lw = 7 if is_hub else 4
    for w, c in ((lw + 4, glow_col), (lw, line_col)):
        draw.line(pts, fill=c, width=w, joint="curve")


def draw_artistic_cluster_zones(
    overlay: ImageDraw.ImageDraw,
    nodes: List[AtlasNode],
    continent: str,
    *,
    diagram_top: int,
) -> None:
    group = [n for n in nodes if n.continent == continent and not n.is_hub]
    if not group:
        return
    pad = 28
    xs = [n.x for n in group] + [n.x + n.w for n in group]
    ys = [n.y for n in group] + [n.y + n.h for n in group]
    color = CONTINENT_COLORS.get(continent, (100, 116, 139))
    x0, y0, x1, y1 = min(xs) - pad, max(diagram_top, min(ys) - pad - 22), max(xs) + pad, max(ys) + pad
    overlay.rounded_rectangle((x0, y0, x1, y1), radius=28, fill=(*color, 22), outline=(*color, 70), width=2)


def draw_artistic_hub(draw: ImageDraw.ImageDraw, node: AtlasNode) -> None:
    cx, cy = node.x + node.w / 2, node.y + node.h / 2
    for r in (54, 40, 26):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=GOLD_DIM, width=1)
    x, y, w, h = int(node.x), int(node.y), node.w, node.h
    draw.rounded_rectangle((x + 4, y + 5, x + w + 4, y + h + 5), radius=18, fill=(10, 20, 45))
    draw.rounded_rectangle((x, y, x + w, y + h), radius=18, fill=HUB_CORE, outline=GOLD_BRIGHT, width=3)
    draw.text((x + 16, y + 14), node.label, fill=NAVY, font=_font(15, bold=True))
    draw.text((x + 16, y + 36), node.sublabel[:34], fill=SLATE, font=_font(10))
    draw.text((x + 16, y + 52), "SOVEREIGN NUCLEUS", fill=GOLD_DIM, font=_font(8, bold=True))


def draw_artistic_bank(draw: ImageDraw.ImageDraw, node: AtlasNode, accent: Tuple[int, int, int]) -> None:
    x, y, w, h = int(node.x), int(node.y), node.w, node.h
    draw.rounded_rectangle((x + 3, y + 4, x + w + 3, y + h + 4), radius=12, fill=(8, 16, 35))
    draw.rounded_rectangle((x, y, x + w, y + h), radius=12, fill=(245, 248, 255), outline=accent, width=2)
    draw.rounded_rectangle((x + 2, y + 2, x + 10, y + h - 2), radius=8, fill=accent)
    ty = y + 9
    draw.text((x + 14, ty), node.label[:20], fill=(12, 20, 40), font=_font(12, bold=True))
    ty += 17
    if node.sublabel:
        draw.text((x + 14, ty), node.sublabel[:26], fill=SLATE, font=_font(9))
        ty += 14
    if node.balance_line:
        pw = min(w - 18, len(node.balance_line) * 7 + 18)
        draw.rounded_rectangle((x + 12, ty, x + 12 + pw, ty + 20), radius=10, fill=(16, 50, 45), outline=AURORA_TEAL, width=1)
        draw.text((x + 18, ty + 4), node.balance_line[:28], fill=AURORA_TEAL, font=_font(9, bold=True))


def compose_infographic_frame(
    nodes: List[AtlasNode],
    edges: List[AtlasEdge],
    *,
    width: int,
    height: int,
    title: str,
    subtitle: str,
    accent: Tuple[int, int, int],
    kpis: Sequence[Tuple[str, str]],
    footer: str,
    global_view: bool,
    local_ids: Optional[set[str]] = None,
) -> Image.Image:
    header_h = ARTISTIC_HEADER_H
    footer_h = ARTISTIC_FOOTER_H
    top, bottom = _diagram_bounds(height, header_h, footer_h)

    if global_view:
        layout_global_artistic(nodes, width, height, header_h=header_h, footer_h=footer_h)
    else:
        layout_continent_artistic(nodes, width, height, header_h=header_h, footer_h=footer_h)

    hub = next((n for n in nodes if n.is_hub), None)
    hx = hub.x + hub.w / 2 if hub else width / 2
    hy = hub.y + hub.h / 2 if hub else top + (bottom - top) / 2

    img = create_artistic_canvas(width, height, (hx, hy), header_h=header_h, footer_h=footer_h)
    draw = ImageDraw.Draw(img)
    draw_artistic_header(draw, img, width=width, title=title, subtitle=subtitle, accent=accent, kpis=kpis)

    rgba = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    od = ImageDraw.Draw(rgba)
    if global_view:
        for cont in CONTINENT_ORDER:
            draw_artistic_cluster_zones(od, nodes, cont, diagram_top=top)
    img = Image.alpha_composite(img.convert("RGBA"), rgba).convert("RGB")
    draw = ImageDraw.Draw(img)

    if global_view:
        for cont in CONTINENT_ORDER:
            group = [n for n in nodes if n.continent == cont and not n.is_hub]
            if not group:
                continue
            pad = 28
            xs = [n.x for n in group] + [n.x + n.w for n in group]
            ys = [n.y for n in group] + [n.y + n.h for n in group]
            color = CONTINENT_COLORS.get(cont, (100, 116, 139))
            x0, y0 = min(xs) - pad, max(top, min(ys) - pad - 22)
            badge = CONTINENT_LABELS.get(cont, cont)[:14].upper()
            bw = len(badge) * 8 + 28
            draw.rounded_rectangle((x0 + 10, y0 + 8, x0 + 10 + bw, y0 + 34), radius=12, fill=color)
            draw.text((x0 + 22, y0 + 14), badge, fill="white", font=_font(11, bold=True))

    by_id = {n.node_id: n for n in nodes}
    for e in edges:
        if local_ids is not None and (e.src not in local_ids or e.dst not in local_ids):
            continue
        s, d = by_id.get(e.src), by_id.get(e.dst)
        if s and d:
            draw_artistic_edge(draw, s, d, hub_spoke=global_view, diagram_top=top)

    for n in nodes:
        if local_ids is not None and n.node_id not in local_ids:
            continue
        if n.is_hub:
            draw_artistic_hub(draw, n)
        else:
            draw_artistic_bank(draw, n, CONTINENT_COLORS.get(n.continent, (100, 116, 139)))

    draw_artistic_legend(draw, width, height)
    draw_artistic_footer(draw, width, height, footer)
    return img


def continent_kpis(
    nodes: List[AtlasNode],
    continent: str,
    balance_map: Optional[Dict[Tuple[str, str], Tuple[float, str]]],
) -> List[Tuple[str, str]]:
    banks = [n for n in nodes if n.continent == continent and not n.is_hub]
    ccys: set[str] = set()
    total = 0.0
    primary_ccy = "USD"
    for n in banks:
        ccys.update(n.currencies)
        if n.currencies:
            primary_ccy = n.currencies[0]
        if balance_map and n.bic:
            for c in n.currencies:
                entry = balance_map.get((n.bic.upper(), c.upper()))
                if entry:
                    total += entry[0]
    return [
        ("Banks", str(len(banks))),
        ("Currencies", str(len(ccys))),
        ("Live total", _compact_money(total, primary_ccy) if total else "n/a"),
        ("Hub", HUB_EDGE_ID[-8:]),
    ]
