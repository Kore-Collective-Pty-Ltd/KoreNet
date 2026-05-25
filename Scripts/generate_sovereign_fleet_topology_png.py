#!/usr/bin/env python3
"""Generate sovereign fleet topology PNGs for all hub and corridor banks."""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.sovereign.emea_correspondent_bank_registry import EMEA_CORRESPONDENT_BANKS  # noqa: E402
from korenet_infrastructure.sovereign.sa_bank_registry import SA_BANKS  # noqa: E402
from korenet_infrastructure.sovereign.us_correspondent_bank_registry import US_CORRESPONDENT_BANKS  # noqa: E402

HUB_BANKS = [
    {
        "key": "morgan-stanley",
        "display_name": "Morgan Stanley",
        "swift": "MSNYUS33",
        "vault_id": "MSNYUS33_CORRIDOR",
        "pairing_id": "MORGAN-STANLEY-TREASURY-VAULT-PAIRING-001",
        "currency": "USD",
        "edge_node_id": "edge-usa-eastus",
        "region": "NAM Hub",
        "color": "#002B5C",
    },
    {
        "key": "citibank",
        "display_name": "Citibank",
        "swift": "CITIUS33",
        "vault_id": "CITIUS33_USD_CORRIDOR",
        "pairing_id": "PAIR-CITIUS33-USD",
        "currency": "USD",
        "edge_node_id": "edge-citibank-ny-eastus",
        "region": "NAM Hub",
        "color": "#003B70",
    },
]

DEFAULT_COLORS = {
    "barclays": "#00AEEF",
    "hsbc-uk": "#DB0011",
    "lloyds": "#006A4D",
    "abn-amro": "#F37021",
    "rabobank": "#FF6600",
    "ing": "#FF6200",
    "deutsche-bank": "#0018A8",
    "ubs": "#E60000",
    "zurich-kantonalbank": "#0066B3",
    "bank-of-america": "#E31837",
    "jpmorgan": "#0066B2",
    "truist": "#7C878E",
    "bny-mellon": "#004B87",
    "wells-fargo": "#D71E28",
    "fnb": "#F68B1F",
    "standard-bank": "#0033A0",
    "nedbank": "#006B3F",
    "absa": "#AF002A",
    "capitec-business": "#004B87",
    "capitec": "#004B87",
    "rmb": "#F68B1F",
    "investec": "#003366",
}


@dataclass
class FleetNode:
    key: str
    display_name: str
    swift: str
    currency: str
    edge_node_id: str
    vault_id: str
    pairing_id: str
    region: str
    color: str
    seal_status: str
    seal_path: Optional[str]
    full_sovereign: Optional[bool]


def _hex_to_rgb(color: str) -> Tuple[int, int, int]:
    color = color.lstrip("#")
    return tuple(int(color[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _load_yaml_color(bank_key: str) -> Optional[str]:
    candidates = [
        REPO_ROOT / "config" / "banks" / f"{bank_key}.yaml",
    ]
    for path in candidates:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        match = re.search(r'primaryColor:\s*"?(#[0-9A-Fa-f]{6})"?', text)
        if match:
            return match.group(1)
    return None


def _find_latest_seal(bank_key: str, swift: str) -> Tuple[str, Optional[bool], Optional[str]]:
    patterns = [
        f"{bank_key}_full_sovereign_*",
        f"*{bank_key}*",
        f"*{swift}*",
    ]
    candidates: List[Path] = []
    for pattern in patterns:
        candidates.extend(EVIDENCE_ROOT.glob(pattern))
    seal_files: List[Path] = []
    for d in candidates:
        if d.is_dir():
            for name in ("operator_run_seal.json", "full_sovereign_report.json", "schema_apply_matrix.json"):
                p = d / name
                if p.is_file():
                    seal_files.append(p)
    if not seal_files:
        return "NO_EVIDENCE", None, None
    seal_files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    latest = seal_files[0]
    try:
        data = json.loads(latest.read_text(encoding="utf-8"))
    except Exception:
        return "UNREADABLE", None, str(latest)
    if "matrix" in data:
        for row in data["matrix"]:
            if row.get("key") == bank_key or row.get("bic") == swift:
                fs = row.get("fullSovereign")
                blockers = row.get("blockers") or []
                if fs is True:
                    return "SEALED", True, str(latest)
                if blockers:
                    return f"PENDING ({'; '.join(blockers[:2])})", False, str(latest)
                return "PARTIAL", fs, str(latest)
    fs = data.get("fullSovereign")
    blockers = data.get("blockers") or []
    if fs is True:
        return "SEALED", True, str(latest)
    if blockers:
        return f"PENDING ({'; '.join(blockers[:2])})", False, str(latest)
    return "PARTIAL", fs, str(latest)


def _registry_nodes() -> List[FleetNode]:
    nodes: List[FleetNode] = []

    for hub in HUB_BANKS:
        seal_status, full_sov, seal_path = _find_latest_seal(hub["key"], hub["swift"])
        nodes.append(
            FleetNode(
                key=hub["key"],
                display_name=hub["display_name"],
                swift=hub["swift"],
                currency=hub["currency"],
                edge_node_id=hub["edge_node_id"],
                vault_id=hub["vault_id"],
                pairing_id=hub["pairing_id"],
                region=hub["region"],
                color=hub["color"],
                seal_status=seal_status,
                seal_path=seal_path,
                full_sovereign=full_sov,
            )
        )

    def add_from_registry(registry: List[Any], region: str) -> None:
        for b in registry:
            color = _load_yaml_color(b.key) or DEFAULT_COLORS.get(b.key, "#334155")
            ccy = getattr(b, "base_currency", None) or "USD"
            if hasattr(b, "jurisdiction") and ccy == "USD" and region.startswith("SA"):
                ccy = "ZAR"
            seal_status, full_sov, seal_path = _find_latest_seal(b.key, b.swift)
            nodes.append(
                FleetNode(
                    key=b.key,
                    display_name=b.display_name,
                    swift=b.swift,
                    currency=ccy,
                    edge_node_id=b.edge_node_id,
                    vault_id=b.vault_id,
                    pairing_id=b.pairing_id,
                    region=region,
                    color=color,
                    seal_status=seal_status,
                    seal_path=seal_path,
                    full_sovereign=full_sov,
                )
            )

    add_from_registry(US_CORRESPONDENT_BANKS, "US Correspondent")
    add_from_registry(SA_BANKS, "SA Bank")
    add_from_registry(EMEA_CORRESPONDENT_BANKS, "EMEA Correspondent")
    return nodes


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap_text(text: str, max_chars: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [text[:max_chars]]


def _draw_bank_card(
    draw: ImageDraw.ImageDraw,
    node: FleetNode,
    x: int,
    y: int,
    w: int,
    h: int,
    *,
    title_font: ImageFont.ImageFont,
    body_font: ImageFont.ImageFont,
) -> None:
    rgb = _hex_to_rgb(node.color)
    draw.rounded_rectangle((x, y, x + w, y + h), radius=12, fill=(245, 247, 250), outline=rgb, width=3)
    draw.rounded_rectangle((x, y, x + w, y + 28), radius=12, fill=rgb)
    draw.rectangle((x, y + 14, x + w, y + 28), fill=rgb)
    draw.text((x + 12, y + 6), node.display_name[:28], fill="white", font=title_font)

    lines = [
        f"BIC: {node.swift}",
        f"Currency: {node.currency}",
        f"Edge: {node.edge_node_id}",
        f"Vault: {node.vault_id}",
        f"Pairing: {node.pairing_id}",
        f"Region: {node.region}",
        f"Seal: {node.seal_status}",
    ]
    ty = y + 38
    for line in lines:
        for wrapped in _wrap_text(line, 42):
            draw.text((x + 10, ty), wrapped, fill="#0F172A", font=body_font)
            ty += 16


def render_bank_png(node: FleetNode, out_path: Path) -> None:
    yaml_candidates = [
        REPO_ROOT / "config" / "accounts" / f"_bank_accounts_{node.key}.yaml",
        REPO_ROOT / "config" / "accounts" / f"_bank_accounts_{node.key.replace('-', '_')}.yaml",
    ]
    yaml_path = next((p for p in yaml_candidates if p.is_file()), None)
    if yaml_path:
        try:
            from korenet_infrastructure.sovereign.corridor_topology_diagram import (
                load_corridor_spec_from_account_yaml,
                render_corridor_topology_png,
            )

            rgb = _hex_to_rgb(node.color)
            accent = "#%02x%02x%02x" % rgb
            fleet_row = {
                "key": node.key,
                "displayName": node.display_name,
                "edgeNodeId": node.edge_node_id,
                "vaultId": node.vault_id,
                "pairingId": node.pairing_id,
            }
            spec = load_corridor_spec_from_account_yaml(yaml_path, fleet_row=fleet_row)
            spec.accent = rgb
            render_corridor_topology_png(spec, out_path)
            return
        except Exception:
            pass
    w, h = 520, 220
    img = Image.new("RGB", (w, h), "#FFFFFF")
    draw = ImageDraw.Draw(img)
    title_font = _font(14)
    body_font = _font(11)
    _draw_bank_card(draw, node, 10, 10, w - 20, h - 20, title_font=title_font, body_font=body_font)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")


def render_fleet_png(nodes: List[FleetNode], out_path: Path) -> None:
    cols = 4
    card_w, card_h, pad = 520, 220, 16
    rows = (len(nodes) + cols - 1) // cols
    header_h = 80
    width = pad + cols * (card_w + pad)
    height = header_h + pad + rows * (card_h + pad)
    img = Image.new("RGB", (width, height), "#EEF2F7")
    draw = ImageDraw.Draw(img)
    title_font = _font(22)
    sub_font = _font(13)
    body_font = _font(11)

    draw.text((pad, 20), "KoreNet Sovereign Fleet Topology", fill="#0F172A", font=title_font)
    draw.text(
        (pad, 50),
        f"{len(nodes)} banks | Hubs + US + SA + EMEA | Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        fill="#475569",
        font=sub_font,
    )

    for idx, node in enumerate(nodes):
        row, col = divmod(idx, cols)
        x = pad + col * (card_w + pad)
        y = header_h + pad + row * (card_h + pad)
        _draw_bank_card(draw, node, x, y, card_w, card_h, title_font=_font(14), body_font=body_font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate sovereign fleet topology PNG artifacts")
    parser.add_argument("--output-dir", default="", help="Override output directory")
    args = parser.parse_args()

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = Path(args.output_dir) if args.output_dir else EVIDENCE_ROOT / f"fleet_topology_png_{ts}"
    out_dir.mkdir(parents=True, exist_ok=True)

    nodes = _registry_nodes()
    png_paths: List[str] = []
    manifest: Dict[str, Any] = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "outputDir": str(out_dir),
        "bankCount": len(nodes),
        "banks": [],
    }

    for node in nodes:
        bank_png = out_dir / f"fleet_topology_{node.key}.png"
        render_bank_png(node, bank_png)
        png_paths.append(str(bank_png))
        manifest["banks"].append(
            {
                "key": node.key,
                "displayName": node.display_name,
                "bic": node.swift,
                "currency": node.currency,
                "edgeNodeId": node.edge_node_id,
                "vaultId": node.vault_id,
                "pairingId": node.pairing_id,
                "sealStatus": node.seal_status,
                "sealEvidencePath": node.seal_path,
                "fullSovereign": node.full_sovereign,
                "pngPath": str(bank_png),
            }
        )

    combined = out_dir / "fleet_topology_combined.png"
    render_fleet_png(nodes, combined)
    png_paths.append(str(combined))
    manifest["combinedPng"] = str(combined)
    (out_dir / "fleet_topology_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(
        json.dumps(
            {
                "outputDir": str(out_dir),
                "bankCount": len(nodes),
                "combinedPng": str(combined),
                "perBankPngCount": len(nodes),
                "manifest": str(out_dir / "fleet_topology_manifest.json"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
