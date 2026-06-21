"""Render KoreNet global sovereign mesh topology atlas (world + per-continent PNGs)."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from PIL import Image, ImageDraw, ImageFont

from korenet_infrastructure.sovereign.mesh_live_balances import (
    format_node_balance_line,
    resolve_mesh_balance_map,
)
from korenet_infrastructure.sovereign.sealed_bank_registry import (
    corridor_activation_rows,
    primary_corridors,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
EDGE_ROUTES_PATH = REPO_ROOT / "config" / "edge-routing" / "regional-edge-routes.json"
DEFAULT_ATLAS_DIR = REPO_ROOT / "deployments" / "sovereign_evidence" / "topology_atlas"
CREST_PATH = REPO_ROOT / "assets" / "branding" / "korenation_crest.png"
PLATFORM_VERSION = "7.7.7"

HUB_EDGE_ID = "edge-usa-eastus"

CONTINENT_ORDER = (
    "africa",
    "americas",
    "europe",
    "asia_pacific",
    "middle_east",
)

CONTINENT_LABELS = {
    "africa": "Africa",
    "americas": "Americas",
    "europe": "Europe",
    "asia_pacific": "Asia-Pacific",
    "middle_east": "Middle East",
}

CONTINENT_COLORS: Dict[str, Tuple[int, int, int]] = {
    "africa": (180, 83, 9),
    "americas": (30, 64, 175),
    "europe": (91, 33, 182),
    "asia_pacific": (4, 120, 87),
    "middle_east": (190, 24, 93),
}

NAVY = (11, 31, 58)
GOLD = (197, 165, 114)
MIST_BG = (241, 245, 249)
SLATE = (71, 85, 105)
GREEN_BAL = (5, 150, 105)

REGION_TO_CONTINENT: Dict[str, str] = {
    "south_africa": "africa",
    "usa": "americas",
    "us_correspondent": "americas",
    "canada": "americas",
    "emea": "europe",
    "apac": "asia_pacific",
    "middle_east": "middle_east",
    "uae": "middle_east",
}

SWIFT_COUNTRY_CONTINENT: Dict[str, str] = {
    "ZA": "africa",
    "UG": "africa",
    "KE": "africa",
    "NG": "africa",
    "US": "americas",
    "CA": "americas",
    "GB": "europe",
    "DE": "europe",
    "NL": "europe",
    "CH": "europe",
    "IT": "europe",
    "FR": "europe",
    "LU": "europe",
    "AE": "middle_east",
    "PH": "asia_pacific",
    "CN": "asia_pacific",
    "HK": "asia_pacific",
    "JP": "asia_pacific",
    "AU": "asia_pacific",
    "SG": "asia_pacific",
    "NZ": "asia_pacific",
}


@dataclass
class AtlasNode:
    node_id: str
    label: str
    sublabel: str = ""
    balance_line: str = ""
    continent: str = ""
    is_hub: bool = False
    currencies: List[str] = field(default_factory=list)
    bic: str = ""
    x: float = 0.0
    y: float = 0.0
    w: int = 118
    h: int = 44


@dataclass
class AtlasEdge:
    src: str
    dst: str
    corridor: str = ""


def _font(size: int, *, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _swift_country(bic: str) -> str:
    bic = (bic or "").upper()
    if len(bic) >= 6:
        return bic[4:6]
    return ""


def continent_for_node(node: Dict[str, Any]) -> str:
    region = str(node.get("region") or "").lower()
    if region in REGION_TO_CONTINENT:
        return REGION_TO_CONTINENT[region]
    bic = str(node.get("bic") or "").upper()
    cc = _swift_country(bic)
    if cc in SWIFT_COUNTRY_CONTINENT:
        return SWIFT_COUNTRY_CONTINENT[cc]
    edge_id = str(node.get("edgeId") or "")
    if edge_id == HUB_EDGE_ID:
        return "americas"
    if "canada" in edge_id:
        return "americas"
    if "uae" in edge_id or "emirates" in edge_id:
        return "middle_east"
    return "americas"


def load_edge_mesh(path: Path | None = None) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    p = path or EDGE_ROUTES_PATH
    data = json.loads(p.read_text(encoding="utf-8"))
    return list(data.get("nodes") or []), list(data.get("routes") or [])


def build_atlas_graph(
    mesh_nodes: Optional[List[Dict[str, Any]]] = None,
    routes: Optional[List[Dict[str, Any]]] = None,
    *,
    balance_map: Optional[Dict[Tuple[str, str], Tuple[float, str]]] = None,
) -> Tuple[List[AtlasNode], List[AtlasEdge]]:
    if mesh_nodes is None or routes is None:
        mesh_nodes, routes = load_edge_mesh()

    activation_by_swift: Dict[str, Set[str]] = {}
    for row in corridor_activation_rows():
        swift = str(row.get("swift", "")).upper()
        ccy = str(row.get("currency", "USD")).upper()
        if swift:
            activation_by_swift.setdefault(swift, set()).add(ccy)

    nodes: List[AtlasNode] = []
    seen: Set[str] = set()

    for raw in mesh_nodes:
        edge_id = str(raw.get("edgeId") or "")
        if not edge_id:
            continue
        bic = str(raw.get("bic") or "").upper()
        is_hub = edge_id == HUB_EDGE_ID
        if not bic and not is_hub and edge_id not in ("edge-canada-canadacentral", "edge-uae-uaenorth"):
            continue
        if edge_id in seen:
            continue
        seen.add(edge_id)

        bank = str(raw.get("corridorBank") or raw.get("edgeId") or edge_id)
        ccys = sorted(activation_by_swift.get(bic) or set(raw.get("currencies") or []))

        if is_hub:
            label = "KoreNet Hub"
            sub = "eastus | Fedwire | SWIFT mesh"
            bal_line = ""
        elif bic:
            label = bank[:24]
            sub = f"{bic} | {','.join(ccys[:4])}" if ccys else bic
            bal_line = (
                format_node_balance_line(bic, ccys, balance_map or {}, max_parts=3)
                if balance_map
                else ""
            )
        else:
            label = edge_id.replace("edge-", "")[:24]
            sub = str(raw.get("currency") or "")
            bal_line = ""

        nodes.append(
            AtlasNode(
                node_id=edge_id,
                label=label,
                sublabel=sub,
                balance_line=bal_line,
                continent=continent_for_node(raw),
                is_hub=is_hub,
                currencies=ccys,
                bic=bic,
                h=56 if bal_line else 44,
            )
        )

    edges: List[AtlasEdge] = []
    edge_seen: Set[Tuple[str, str]] = set()
    for r in routes:
        a, b = str(r.get("from") or ""), str(r.get("to") or "")
        if not a or not b:
            continue
        key = tuple(sorted((a, b)))
        if key in edge_seen:
            continue
        edge_seen.add(key)
        edges.append(AtlasEdge(src=a, dst=b, corridor=str(r.get("corridor") or "")))

    return nodes, edges


def _layout_global(nodes: List[AtlasNode], width: int, height: int, *, coffee_table: bool) -> None:
    top_pad = 150 if coffee_table else 54
    cx, cy = width / 2, (height + top_pad) / 2
    cluster_r = min(width, height - top_pad - 90) * (0.36 if coffee_table else 0.34)

    by_continent: Dict[str, List[AtlasNode]] = {c: [] for c in CONTINENT_ORDER}
    hub: Optional[AtlasNode] = None
    for n in nodes:
        if n.is_hub:
            hub = n
            n.w, n.h = (200, 72) if coffee_table else (150, 56)
            n.x, n.y = cx - n.w / 2, cy - n.h / 2
        else:
            by_continent.setdefault(n.continent, []).append(n)

    angles = {
        "africa": math.radians(135),
        "americas": math.radians(200),
        "europe": math.radians(270),
        "asia_pacific": math.radians(20),
        "middle_east": math.radians(330),
    }

    for cont, group in by_continent.items():
        if not group:
            continue
        angle = angles.get(cont, 0)
        gx = cx + cluster_r * math.cos(angle)
        gy = cy + cluster_r * math.sin(angle)
        cols = max(1, min(4, int(math.ceil(math.sqrt(len(group))))))
        for i, n in enumerate(group):
            row, col = divmod(i, cols)
            n.w = 150 if coffee_table else 112
            n.h = max(n.h, 56 if coffee_table and n.balance_line else (50 if coffee_table else 40))
            ox = (col - (cols - 1) / 2) * (n.w + 14)
            oy = row * (n.h + 12)
            n.x = gx + ox - n.w / 2
            n.y = gy + oy - n.h / 2

    if hub:
        hub.x, hub.y = cx - hub.w / 2, cy - hub.h / 2


def _layout_continent(
    nodes: List[AtlasNode],
    edges: List[AtlasEdge],
    continent: str,
    width: int,
    height: int,
    *,
    coffee_table: bool,
) -> None:
    local = [n for n in nodes if n.continent == continent or n.is_hub]
    local_ids = {n.node_id for n in local}
    hub = next((n for n in local if n.is_hub), None)
    banks = [n for n in local if not n.is_hub]

    if hub:
        hub.w, hub.h = (200, 72) if coffee_table else (160, 52)
        hub.x = width / 2 - hub.w / 2
        hub.y = 108 if coffee_table else 72

    cols = max(1, min(5, int(math.ceil(math.sqrt(max(1, len(banks)))))))
    grid_y0 = 230 if coffee_table and hub else (160 if hub else 80)
    for i, n in enumerate(banks):
        row, col = divmod(i, cols)
        n.w = 160 if coffee_table else 128
        n.h = max(n.h, 58 if coffee_table and n.balance_line else (52 if coffee_table else 44))
        total_w = cols * n.w + (cols - 1) * 16
        x0 = (width - total_w) / 2
        n.x = x0 + col * (n.w + 16)
        n.y = grid_y0 + row * (n.h + 16)

    if hub:
        hx = hub.x + hub.w / 2
        for n in banks:
            linked = any(
                (e.src == hub.node_id and e.dst == n.node_id)
                or (e.dst == hub.node_id and e.src == n.node_id)
                for e in edges
                if e.src in local_ids and e.dst in local_ids
            )
            if linked:
                nx = n.x + n.w / 2
                n.x += (hx - nx) * 0.08


def _node_center(n: AtlasNode) -> Tuple[float, float]:
    return n.x + n.w / 2, n.y + n.h / 2


def _draw_header(
    draw: ImageDraw.ImageDraw,
    img: Image.Image,
    *,
    title: str,
    subtitle: str,
    width: int,
    coffee_table: bool,
    accent: Tuple[int, int, int] = NAVY,
) -> int:
    bar_h = 110 if coffee_table else 54
    draw.rectangle((0, 0, width, bar_h), fill=accent)
    if coffee_table and CREST_PATH.is_file():
        try:
            crest = Image.open(CREST_PATH).convert("RGBA")
            crest = crest.resize((64, 64), Image.Resampling.LANCZOS)
            img.paste(crest, (24, 22), crest)
        except OSError:
            pass
    title_font = _font(28 if coffee_table else 20, bold=True)
    sub_font = _font(14 if coffee_table else 11)
    tx = 100 if coffee_table and CREST_PATH.is_file() else 24
    draw.text((tx, 18 if coffee_table else 12), title, fill="white", font=title_font)
    draw.text((tx, 52 if coffee_table else 32), subtitle, fill=GOLD, font=sub_font)
    if coffee_table:
        draw.text(
            (width - 24, 52),
            datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC"),
            fill=(203, 213, 225),
            font=_font(11),
            anchor="ra",
        )
    return bar_h


def _draw_node(
    draw: ImageDraw.ImageDraw,
    node: AtlasNode,
    *,
    coffee_table: bool,
    accent: Tuple[int, int, int],
) -> None:
    x, y, w, h = int(node.x), int(node.y), node.w, node.h
    title_sz = 13 if coffee_table else 9
    small_sz = 11 if coffee_table else 7
    title_font = _font(title_sz, bold=True)
    small_font = _font(small_sz)

    if coffee_table:
        draw.rounded_rectangle((x + 2, y + 3, x + w + 2, y + h + 3), radius=10, fill=(203, 213, 225))
    fill = (255, 251, 235) if node.is_hub else (255, 255, 255)
    stroke = GOLD if node.is_hub else accent
    lw = 3 if node.is_hub and coffee_table else (2 if node.is_hub else 1)
    draw.rounded_rectangle((x, y, x + w, y + h), radius=10 if coffee_table else 6, fill=fill, outline=stroke, width=lw)
    ty = y + 8
    draw.text((x + 10, ty), node.label[:22], fill=(15, 23, 42), font=title_font)
    ty += 18 if coffee_table else 14
    if node.sublabel:
        draw.text((x + 10, ty), node.sublabel[:28], fill=SLATE, font=small_font)
        ty += 16 if coffee_table else 12
    if node.balance_line:
        draw.text((x + 10, ty), node.balance_line[:30], fill=GREEN_BAL, font=_font(small_sz, bold=True))


def _draw_edge(
    draw: ImageDraw.ImageDraw,
    src: AtlasNode,
    dst: AtlasNode,
    color: Tuple[int, int, int],
    *,
    hub_spoke_only: bool = False,
    coffee_table: bool = False,
) -> None:
    if hub_spoke_only and not (src.is_hub or dst.is_hub):
        return
    sx, sy = _node_center(src)
    dx, dy = _node_center(dst)
    if dst.y > src.y + src.h * 0.5:
        sy = src.y + src.h
        dy = dst.y
    elif src.y > dst.y + dst.h * 0.5:
        sy = src.y
        dy = dst.y + dst.h
    width = 2 if coffee_table else 1
    if src.is_hub or dst.is_hub:
        color = GOLD
        width = 3 if coffee_table else 2
    draw.line((sx, sy, dx, dy), fill=color, width=width)


def _draw_continent_cluster_bg(
    draw: ImageDraw.ImageDraw,
    nodes: List[AtlasNode],
    continent: str,
    *,
    coffee_table: bool,
    padding: int = 28,
) -> None:
    group = [n for n in nodes if n.continent == continent and not n.is_hub]
    if not group:
        return
    pad = 40 if coffee_table else padding
    xs = [n.x for n in group] + [n.x + n.w for n in group]
    ys = [n.y for n in group] + [n.y + n.h for n in group]
    color = CONTINENT_COLORS.get(continent, (100, 116, 139))
    draw.rounded_rectangle(
        (min(xs) - pad, min(ys) - pad - 24, max(xs) + pad, max(ys) + pad),
        radius=18 if coffee_table else 14,
        outline=color,
        width=3 if coffee_table else 2,
    )
    draw.text(
        (min(xs) - pad + 14, min(ys) - pad - 22),
        CONTINENT_LABELS.get(continent, continent),
        fill=color,
        font=_font(16 if coffee_table else 11, bold=True),
    )


def _footer(draw: ImageDraw.ImageDraw, width: int, height: int, text: str, *, coffee_table: bool) -> None:
    if not coffee_table:
        return
    draw.rectangle((0, height - 36, width, height), fill=NAVY)
    draw.text((24, height - 26), text[:140], fill=(203, 213, 225), font=_font(10))


def render_global_atlas_png(
    out_path: Path,
    *,
    mesh_nodes: Optional[List[Dict[str, Any]]] = None,
    routes: Optional[List[Dict[str, Any]]] = None,
    coffee_table_quality: bool = False,
    balance_map: Optional[Dict[Tuple[str, str], Tuple[float, str]]] = None,
) -> Path:
    scale = 2 if coffee_table_quality else 1
    if coffee_table_quality:
        from korenet_infrastructure.sovereign.global_topology_infographic import A4_LANDSCAPE_ASPECT

        width = 2200 * scale
        height = int(width / A4_LANDSCAPE_ASPECT)
    else:
        width, height = 2200 * scale, 1680 * scale
    nodes, edges = build_atlas_graph(mesh_nodes, routes, balance_map=balance_map)
    if not coffee_table_quality:
        _layout_global(nodes, width, height, coffee_table=False)

    bank_edges = len([n for n in nodes if not n.is_hub])
    sealed = len(primary_corridors(sealed_only=True))
    activations = len(corridor_activation_rows())
    live_tag = " | live unified balances" if balance_map else ""

    if coffee_table_quality:
        from korenet_infrastructure.sovereign.global_topology_infographic import (
            compose_infographic_frame,
        )

        kpis = [
            ("Corridors", str(bank_edges)),
            ("Mesh routes", str(len(edges))),
            ("Sealed", str(sealed)),
            ("Activations", str(activations)),
        ]
        img = compose_infographic_frame(
            nodes,
            edges,
            width=width,
            height=height,
            title="KoreNet Global Sovereign Topology",
            subtitle=f"Pan-regional sealed mesh{live_tag}",
            accent=NAVY,
            kpis=kpis,
            footer=f"Platform v{PLATFORM_VERSION} | hub {HUB_EDGE_ID} | KoreNet Sovereign Operations",
            global_view=True,
        )
    else:
        bg = "#E2E8F0"
        img = Image.new("RGB", (width, height), bg)
        draw = ImageDraw.Draw(img)
        subtitle = (
            f"{bank_edges} corridor edges | {len(edges)} mesh routes | "
            f"{sealed} sealed corridors | {activations} activations{live_tag}"
        )
        _draw_header(
            draw, img, title="KoreNet Global Sovereign Topology Atlas", subtitle=subtitle,
            width=width, coffee_table=False, accent=NAVY,
        )
        for cont in CONTINENT_ORDER:
            _draw_continent_cluster_bg(draw, nodes, cont, coffee_table=False)
        by_id = {n.node_id: n for n in nodes}
        for e in edges:
            s, d = by_id.get(e.src), by_id.get(e.dst)
            if s and d:
                _draw_edge(draw, s, d, (148, 163, 184), hub_spoke_only=True, coffee_table=False)
        for n in nodes:
            accent = NAVY if n.is_hub else CONTINENT_COLORS.get(n.continent, (100, 116, 139))
            _draw_node(draw, n, coffee_table=False, accent=accent)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return out_path


def render_continent_atlas_png(
    continent: str,
    out_path: Path,
    *,
    mesh_nodes: Optional[List[Dict[str, Any]]] = None,
    routes: Optional[List[Dict[str, Any]]] = None,
    coffee_table_quality: bool = False,
    balance_map: Optional[Dict[Tuple[str, str], Tuple[float, str]]] = None,
) -> Path:
    scale = 2 if coffee_table_quality else 1
    if coffee_table_quality:
        from korenet_infrastructure.sovereign.global_topology_infographic import A4_LANDSCAPE_ASPECT

        width = 1800 * scale
        height = int(width / A4_LANDSCAPE_ASPECT)
    else:
        width, height = 1800 * scale, 1260 * scale
    nodes, edges = build_atlas_graph(mesh_nodes, routes, balance_map=balance_map)
    if not coffee_table_quality:
        _layout_continent(nodes, edges, continent, width, height, coffee_table=False)

    local_ids = {n.node_id for n in nodes if n.continent == continent or n.is_hub}
    label = CONTINENT_LABELS.get(continent, continent)
    color = CONTINENT_COLORS.get(continent, (100, 116, 139))
    bank_count = len([n for n in nodes if n.continent == continent and not n.is_hub])
    live_tag = " | live balances" if balance_map else ""

    if coffee_table_quality:
        from korenet_infrastructure.sovereign.global_topology_infographic import (
            compose_infographic_frame,
            continent_kpis,
        )

        img = compose_infographic_frame(
            nodes,
            edges,
            width=width,
            height=height,
            title=f"Regional Mesh - {label}",
            subtitle=f"{bank_count} sealed banks | hub {HUB_EDGE_ID}{live_tag}",
            accent=color,
            kpis=continent_kpis(nodes, continent, balance_map),
            footer=f"{label} | v{PLATFORM_VERSION} | KoreNet Sovereign Mesh",
            global_view=False,
            local_ids=local_ids,
        )
    else:
        img = Image.new("RGB", (width, height), "#F1F5F9")
        draw = ImageDraw.Draw(img)
        _draw_header(
            draw, img, title=f"KoreNet Regional Mesh - {label}",
            subtitle=f"{bank_count} sealed correspondent banks | hub {HUB_EDGE_ID}{live_tag}",
            width=width, coffee_table=False, accent=color,
        )
        by_id = {n.node_id: n for n in nodes}
        for e in edges:
            if e.src not in local_ids or e.dst not in local_ids:
                continue
            s, d = by_id.get(e.src), by_id.get(e.dst)
            if s and d:
                _draw_edge(draw, s, d, (148, 163, 184), coffee_table=False)
        for n in nodes:
            if n.node_id not in local_ids:
                continue
            accent = NAVY if n.is_hub else color
            _draw_node(draw, n, coffee_table=False, accent=accent)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG", optimize=True)
    return out_path


def render_full_atlas(
    out_dir: Path | None = None,
    *,
    mesh_path: Path | None = None,
    coffee_table_quality: bool = False,
    use_live: bool = False,
    correlation_id: str = "SOV-MESH-ATLAS",
) -> Dict[str, Path]:
    out = (out_dir or DEFAULT_ATLAS_DIR).resolve()
    out.mkdir(parents=True, exist_ok=True)
    mesh_nodes, routes = load_edge_mesh(mesh_path)

    balance_map: Optional[Dict[Tuple[str, str], Tuple[float, str]]] = None
    if use_live or coffee_table_quality:
        balance_map = resolve_mesh_balance_map(use_live=use_live, correlation_id=correlation_id)

    results: Dict[str, Path] = {}
    global_path = out / "korenet-global-topology-atlas.png"
    render_global_atlas_png(
        global_path,
        mesh_nodes=mesh_nodes,
        routes=routes,
        coffee_table_quality=coffee_table_quality,
        balance_map=balance_map,
    )
    results["global"] = global_path

    for continent in CONTINENT_ORDER:
        banks = [n for n in mesh_nodes if continent_for_node(n) == continent and n.get("bic")]
        if not banks and continent != "americas":
            continue
        p = out / f"korenet-topology-{continent}.png"
        render_continent_atlas_png(
            continent,
            p,
            mesh_nodes=mesh_nodes,
            routes=routes,
            coffee_table_quality=coffee_table_quality,
            balance_map=balance_map,
        )
        results[continent] = p

    manifest = {
        "atlasVersion": "3.0",
        "infographicQuality": coffee_table_quality,
        "coffeeTableQuality": coffee_table_quality,
        "liveBalances": use_live,
        "correlationId": correlation_id,
        "hubEdgeId": HUB_EDGE_ID,
        "balancePairsResolved": len(balance_map or {}),
        "outputs": {
            k: (
                str(v.relative_to(REPO_ROOT)).replace("\\", "/")
                if v.is_relative_to(REPO_ROOT)
                else str(v).replace("\\", "/")
            )
            for k, v in results.items()
        },
        "continentLabels": CONTINENT_LABELS,
    }
    manifest_path = out / "atlas-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    results["manifest"] = manifest_path
    return results
