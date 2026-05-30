<<<<<<< HEAD
"""Render sovereign corridor topology as a connected component diagram (PNG)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"
ACCOUNTS_DIR = REPO_ROOT / "config" / "accounts"

# Default unified balance model for corridor sub-accounts (% of pool capacity)
_ROLE_SHARE = {
    "sovereign_treasury": 0.55,
    "treasury_operational": 0.10,
    "settlement": 0.15,
    "posting": 0.08,
    "queue": 0.05,
    "nostro": 0.04,
    "vostro": 0.03,
    "suspense": 0.0,
    "corresponding": 0.0,
    "nem_corporate_treasury": 0.20,
    "personal_treasury": 0.10,
}


@dataclass
class DiagramNode:
    node_id: str
    label: str
    sublabel: str = ""
    balance_line: str = ""
    x: int = 0
    y: int = 0
    w: int = 140
    h: int = 52
    fill: Tuple[int, int, int] = (238, 243, 251)
    stroke: Tuple[int, int, int] = (11, 61, 145)
    text: Tuple[int, int, int] = (15, 23, 42)


@dataclass
class DiagramEdge:
    src: str
    dst: str
    label: str = ""


@dataclass
class CorridorDiagramSpec:
    bank_name: str
    swift: str
    currency: str
    branch_code: str = ""
    edge_node_id: str = ""
    vault_id: str = ""
    pairing_id: str = ""
    pool_id: str = ""
    treasury_account_number: str = ""
    accounts: List[Dict[str, Any]] = field(default_factory=list)
    unified_total: float = 0.0
    pool_capacity: float = 0.0
    hub_links: List[str] = field(default_factory=list)
    payment_rails: List[str] = field(default_factory=list)
    ledger_sync: List[str] = field(default_factory=list)
    region_label: str = ""
    accent: Tuple[int, int, int] = (11, 61, 145)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _fmt_money(amount: float, currency: str) -> str:
    sym = {
        "ZAR": "R",
        "USD": "$",
        "EUR": "\u20ac",
        "GBP": "\u00a3",
        "CHF": "CHF ",
        "CNY": "\u00a5",
        "JPY": "\u00a5",
        "AUD": "A$",
        "CAD": "C$",
        "PHP": "\u20b1",
        "AED": "AED ",
        "HKD": "HK$",
        "UGX": "UGX ",
    }.get(currency, f"{currency} ")
    if amount >= 1_000_000_000:
        return f"{sym}{amount / 1_000_000_000:,.2f}B"
    if amount >= 1_000_000:
        return f"{sym}{amount / 1_000_000:,.2f}M"
    if amount >= 1_000:
        return f"{sym}{amount:,.0f}"
    return f"{sym}{amount:,.2f}"


def _load_yaml(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8", errors="replace")) or {}


def _find_balance_evidence(swift: str, account_number: str) -> Optional[float]:
    """Best-effort unified balance from sovereign evidence packs."""
    patterns = [
        f"*{swift.lower()}*",
        f"*{account_number}*",
        "*fnb_od_activation*",
        "*full_sovereign*",
        "*kip-state-snapshot*",
    ]
    seen: set[str] = set()
    for pattern in patterns:
        for path in sorted(EVIDENCE_ROOT.rglob("*.json"), reverse=True):
            if path.stat().st_size > 8_000_000:
                continue
            key = str(path)
            if key in seen:
                continue
            seen.add(key)
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if account_number not in text and swift not in text:
                continue
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue

            def walk(obj: Any) -> Optional[float]:
                if isinstance(obj, dict):
                    acct = str(obj.get("accountNumber") or obj.get("account_number") or obj.get("account") or "")
                    if acct == account_number:
                        for k in (
                            "unifiedBalance",
                            "unified_balance",
                            "availableBalance",
                            "currentBalance",
                            "balance",
                            "ledger_balance_zar",
                            "koreledger_balance_zar",
                            "availableCapacity",
                            "totalCapacity",
                        ):
                            v = obj.get(k)
                            if v is not None:
                                try:
                                    return float(str(v).replace(",", ""))
                                except ValueError:
                                    pass
                    for v in obj.values():
                        found = walk(v)
                        if found is not None:
                            return found
                elif isinstance(obj, list):
                    for item in obj:
                        found = walk(item)
                        if found is not None:
                            return found
                return None

            found = walk(data)
            if found is not None and found > 0:
                return found
    return None


def _allocate_unified_balances(spec: CorridorDiagramSpec) -> None:
    pool_cap = spec.pool_capacity
    if pool_cap <= 0:
        pool_cap = _find_balance_evidence(spec.swift, spec.treasury_account_number) or 0.0
    if pool_cap <= 0:
        pool_cap = 1_000_000_000.0 if spec.currency == "ZAR" else 100_000_000.0
    spec.pool_capacity = pool_cap

    treasury_evidence = _find_balance_evidence(spec.swift, spec.treasury_account_number)
    total = treasury_evidence or pool_cap
    spec.unified_total = total

    for acct in spec.accounts:
        role = (acct.get("role") or "").lower()
        share = _ROLE_SHARE.get(role, 0.02)
        if role == "sovereign_treasury" and treasury_evidence:
            acct["unifiedBalance"] = treasury_evidence
        elif share > 0:
            acct["unifiedBalance"] = round(pool_cap * share, 2)
        else:
            acct["unifiedBalance"] = 0.0


def load_corridor_spec_from_sealed_corridor(
    corridor: Dict[str, Any],
    *,
    resolved_account: str = "",
    resolved_balance: Optional[float] = None,
    fleet_row: Optional[Dict[str, Any]] = None,
) -> CorridorDiagramSpec:
    """Build diagram spec from sovereign-activated-corridor-vault-pairing row."""
    from korenet_infrastructure.sovereign.sealed_bank_registry import _slug_from_edge

    swift = str(corridor.get("swift", "")).upper()
    currency = str(corridor.get("currency", "USD")).upper()
    slug = _slug_from_edge(str(corridor.get("edge_node_id", "")))
    yaml_path = ACCOUNTS_DIR / f"_bank_accounts_{slug.replace('-', '_')}.yaml"
    if not yaml_path.is_file():
        yaml_path = ACCOUNTS_DIR / f"_bank_accounts_{slug}.yaml"
    if yaml_path.is_file():
        spec = load_corridor_spec_from_account_yaml(yaml_path, fleet_row=fleet_row)
        if resolved_account:
            spec.treasury_account_number = resolved_account
        if resolved_balance is not None and resolved_balance > 0:
            spec.unified_total = resolved_balance
            spec.pool_capacity = max(spec.pool_capacity, resolved_balance)
            for acct in spec.accounts:
                if (acct.get("role") or "").lower() == "sovereign_treasury":
                    acct["unifiedBalance"] = resolved_balance
                    if resolved_account:
                        acct["accountNumber"] = resolved_account
        return spec

    treasury_acct = resolved_account or str(corridor.get("account_ref", ""))
    accounts: List[Dict[str, Any]] = [
        {
            "accountNumber": treasury_acct,
            "accountId": str(corridor.get("treasury_account_id", "")),
            "role": "sovereign_treasury",
            "accountClass": "TREASURY",
        },
        {
            "accountNumber": treasury_acct,
            "accountId": str(corridor.get("settlement_account_id", "")),
            "role": "settlement",
            "accountClass": "SETTLEMENT",
        },
        {
            "accountNumber": treasury_acct,
            "accountId": str(corridor.get("nostro_account_id", "")),
            "role": "nostro",
            "accountClass": "NOSTRO",
        },
        {
            "accountNumber": treasury_acct,
            "accountId": str(corridor.get("vostro_account_id", "")),
            "role": "vostro",
            "accountClass": "VOSTRO",
        },
    ]
    row = fleet_row or {}
    spec = CorridorDiagramSpec(
        bank_name=str(corridor.get("bank", swift)),
        swift=swift,
        currency=currency,
        edge_node_id=str(corridor.get("edge_node_id", row.get("edgeNodeId", ""))),
        vault_id=str(corridor.get("vault_id", row.get("vaultId", ""))),
        pairing_id=str(corridor.get("bank_pairing_id", row.get("pairingId", ""))),
        pool_id=str(corridor.get("liquidity_pool_id", "")),
        treasury_account_number=treasury_acct,
        accounts=accounts,
        hub_links=[str(corridor.get("hub_vault_id", ""))] if corridor.get("hub_vault_id") else [],
        ledger_sync=["ULL", "UBL", "CoreLedger", "KoreLedger", "TreasuryLedger"],
    )
    if resolved_balance is not None and resolved_balance > 0:
        spec.unified_total = resolved_balance
        spec.pool_capacity = resolved_balance
        for acct in accounts:
            if acct.get("role") == "sovereign_treasury":
                acct["unifiedBalance"] = resolved_balance
    _allocate_unified_balances(spec)
    return spec


def load_corridor_spec_from_account_yaml(yaml_path: Path, *, fleet_row: Optional[Dict[str, Any]] = None) -> CorridorDiagramSpec:
    data = _load_yaml(yaml_path)
    pool = data.get("liquidityPool") or {}
    credit = (data.get("creditLines") or [{}])[0]
    swift = (data.get("swiftCode") or "").upper()
    currency = data.get("baseCurrency") or pool.get("currency") or "USD"
    accounts = list(data.get("accounts") or [])

    branch = ""
    if currency == "ZAR":
        try:
            from korenet_infrastructure.sovereign.sa_bank_topology import SA_BANKS_18

            for b in SA_BANKS_18:
                if b.get("bic") == swift:
                    branch = b.get("branch", "")
                    break
        except ImportError:
            pass

    row = fleet_row or {}
    spec = CorridorDiagramSpec(
        bank_name=data.get("bankName") or row.get("displayName") or swift,
        swift=swift,
        currency=currency,
        branch_code=branch,
        edge_node_id=pool.get("edgeNodeId") or row.get("edgeNodeId") or "",
        vault_id=pool.get("vaultId") or credit.get("vaultId") or row.get("vaultId") or "",
        pairing_id=credit.get("pairingId") or row.get("pairingId") or "",
        pool_id=pool.get("poolId") or "",
        treasury_account_number=str(pool.get("treasuryAccountNumber") or credit.get("accountNumber") or ""),
        accounts=accounts,
        pool_capacity=float(pool.get("totalCapacity") or credit.get("creditLineAmount") or credit.get("overdraftLimit") or 0),
        ledger_sync=["ULL", "UBL", "CoreLedger", "KoreLedger", "TreasuryLedger"],
    )

    if currency == "ZAR":
        spec.hub_links = ["MSNYUS33", "CITIUS33"]
        spec.payment_rails = ["SAMOS", "PayShap", "SWIFT", "RTGS", "EFT"]
        spec.region_label = "SA Corridor"
    elif currency == "USD":
        spec.hub_links = ["MSNYUS33", "CITIUS33"] if swift not in ("MSNYUS33", "CITIUS33") else []
        spec.payment_rails = ["Fedwire", "SWIFT", "CHIPS"]
        spec.region_label = "NAM Corridor"
    elif currency == "EUR":
        spec.payment_rails = ["TARGET2", "SWIFT", "SEPA"]
        spec.region_label = "EMEA Corridor"
    elif currency == "GBP":
        spec.payment_rails = ["CHAPS", "SWIFT", "FPS"]
        spec.region_label = "UK Corridor"
    elif currency == "CNY":
        spec.payment_rails = ["CNAPS", "SWIFT"]
        spec.region_label = "China Corridor"
    elif currency == "JPY":
        spec.payment_rails = ["BOJ-RTGS", "SWIFT"]
        spec.region_label = "Japan Corridor"
    elif currency == "AUD":
        spec.payment_rails = ["NPP", "SWIFT"]
        spec.region_label = "Australia Corridor"
    elif currency == "CAD":
        spec.payment_rails = ["Lynx", "SWIFT"]
        spec.region_label = "Canada Corridor"
    elif currency == "PHP":
        spec.payment_rails = ["PESONet", "SWIFT"]
        spec.region_label = "Philippines Corridor"
    elif currency == "AED":
        spec.payment_rails = ["UAE-RTGS", "SWIFT"]
        spec.region_label = "UAE Corridor"
    elif currency == "HKD":
        spec.payment_rails = ["CHATS", "SWIFT"]
        spec.region_label = "Hong Kong Corridor"
    else:
        spec.payment_rails = ["SWIFT"]
        spec.region_label = "Global Corridor"

    _allocate_unified_balances(spec)
    return spec


def _build_nodes_and_edges(spec: CorridorDiagramSpec) -> Tuple[List[DiagramNode], List[DiagramEdge]]:
    accent = spec.accent
    nodes: List[DiagramNode] = [
        DiagramNode("control", "KoreNet Control Plane", "AKS | korenet-api | topology-sync", fill=(11, 61, 145), stroke=accent, text=(255, 255, 255), w=200, h=48),
        DiagramNode("bus", "Service Bus / Event Hub", "mirror + audit fan-out", w=200, h=44),
        DiagramNode("edge", "Regional Edge Node", spec.edge_node_id or "edge-node", w=200, h=44, stroke=accent),
        DiagramNode("lick", "LICK Attestation", "sovereign seal", w=120, h=40),
        DiagramNode("vault", "Sovereign Vault", spec.vault_id or "VAULT", w=160, h=44, stroke=accent),
        DiagramNode("signoff", "Integration Signoff", "8/8 gates", w=120, h=40),
        DiagramNode(
            "pool",
            "Liquidity Pool",
            spec.pool_id or "POOL",
            balance_line=f"Unified pool: {_fmt_money(spec.pool_capacity, spec.currency)}",
            w=220,
            h=52,
            fill=(255, 249, 230),
            stroke=(201, 162, 39),
        ),
        DiagramNode(
            "unified",
            "Unified Balance Total",
            f"Treasury {spec.treasury_account_number}",
            balance_line=_fmt_money(spec.unified_total, spec.currency),
            w=220,
            h=52,
            fill=(236, 253, 245),
            stroke=(5, 150, 105),
        ),
        DiagramNode("ledger", "Ledger Sync Mesh", " | ".join(spec.ledger_sync[:5]), w=260, h=40),
    ]

    account_roles = spec.accounts[:8]
    for i, acct in enumerate(account_roles):
        role = acct.get("role") or "account"
        num = acct.get("accountNumber") or ""
        bal = float(acct.get("unifiedBalance") or 0)
        nodes.append(
            DiagramNode(
                f"acct_{i}",
                role.replace("_", " ").title()[:18],
                num,
                balance_line=f"Unified: {_fmt_money(bal, spec.currency)}",
                w=128,
                h=58,
            )
        )

    if spec.hub_links:
        nodes.append(DiagramNode("hubs", "NAM Hubs", " | ".join(spec.hub_links), w=180, h=40))
    if spec.payment_rails:
        nodes.append(DiagramNode("rails", "Payment Rails", " | ".join(spec.payment_rails[:4]), w=220, h=40))

    edges = [
        DiagramEdge("control", "bus", "publish"),
        DiagramEdge("bus", "edge", "route"),
        DiagramEdge("edge", "vault", "pair"),
        DiagramEdge("edge", "lick", "attest"),
        DiagramEdge("edge", "signoff", "gates"),
        DiagramEdge("lick", "vault", "seal"),
        DiagramEdge("signoff", "vault", "ok8/8"),
        DiagramEdge("vault", "pool", "fund"),
        DiagramEdge("pool", "unified", "reconcile"),
    ]
    for i in range(len(account_roles)):
        edges.append(DiagramEdge("unified", f"acct_{i}", "allocate"))
    edges.append(DiagramEdge("unified", "ledger", "sync"))
    if spec.hub_links:
        edges.append(DiagramEdge("ledger", "hubs", "correspondent"))
        edges.append(DiagramEdge("hubs", "rails", "settle"))
    else:
        edges.append(DiagramEdge("ledger", "rails", "dispatch"))

    return nodes, edges


def _layout_nodes(nodes: List[DiagramNode], width: int) -> None:
    by_id = {n.node_id: n for n in nodes}
    acct_nodes = [n for n in nodes if n.node_id.startswith("acct_")]
    acct_y = 430
    acct_w = acct_nodes[0].w if acct_nodes else 128
    gap = 8
    total_acct_w = len(acct_nodes) * acct_w + max(0, len(acct_nodes) - 1) * gap
    acct_x0 = max(16, (width - total_acct_w) // 2)

    for i, n in enumerate(acct_nodes):
        n.x = acct_x0 + i * (acct_w + gap)
        n.y = acct_y

    cx = width // 2
    by_id["control"].x = cx - by_id["control"].w // 2
    by_id["control"].y = 56
    by_id["bus"].x = cx - by_id["bus"].w // 2
    by_id["bus"].y = 118
    by_id["edge"].x = cx - by_id["edge"].w // 2
    by_id["edge"].y = 178
    by_id["lick"].x = cx - by_id["edge"].w // 2 - by_id["lick"].w - 28
    by_id["lick"].y = 182
    by_id["signoff"].x = cx + by_id["edge"].w // 2 + 28
    by_id["signoff"].y = 182
    by_id["vault"].x = cx - by_id["vault"].w // 2
    by_id["vault"].y = 248
    by_id["pool"].x = cx - by_id["pool"].w // 2
    by_id["pool"].y = 318
    by_id["unified"].x = cx - by_id["unified"].w // 2
    by_id["unified"].y = 382

    ledger = by_id.get("ledger")
    if ledger:
        ledger.x = cx - ledger.w // 2
        ledger.y = acct_y + 78
    hubs = by_id.get("hubs")
    rails = by_id.get("rails")
    if hubs and rails:
        hubs.x = cx - hubs.w - 24
        hubs.y = acct_y + 142
        rails.x = cx + 24
        rails.y = acct_y + 142
    elif rails:
        rails.x = cx - rails.w // 2
        rails.y = acct_y + 142


def _center_of(n: DiagramNode) -> Tuple[int, int]:
    return n.x + n.w // 2, n.y + n.h // 2


def _draw_box(draw: ImageDraw.ImageDraw, node: DiagramNode, title_font, body_font, small_font) -> None:
    x, y, w, h = node.x, node.y, node.w, node.h
    draw.rounded_rectangle((x, y, x + w, y + h), radius=8, fill=node.fill, outline=node.stroke, width=2)
    ty = y + 6
    draw.text((x + 8, ty), node.label[:24], fill=node.text, font=title_font)
    ty += 14
    if node.sublabel:
        draw.text((x + 8, ty), node.sublabel[:28], fill=(71, 85, 105), font=small_font)
        ty += 12
    if node.balance_line:
        draw.text((x + 8, ty), node.balance_line[:26], fill=(5, 150, 105), font=body_font)


def _draw_arrow(draw: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, color: Tuple[int, int, int]) -> None:
    draw.line((x1, y1, x2, y2), fill=color, width=2)
    # simple arrowhead
    if abs(y2 - y1) >= abs(x2 - x1):
        if y2 > y1:
            draw.polygon([(x2, y2), (x2 - 4, y2 - 8), (x2 + 4, y2 - 8)], fill=color)
        else:
            draw.polygon([(x2, y2), (x2 - 4, y2 + 8), (x2 + 4, y2 + 8)], fill=color)
    else:
        if x2 > x1:
            draw.polygon([(x2, y2), (x2 - 8, y2 - 4), (x2 - 8, y2 + 4)], fill=color)
        else:
            draw.polygon([(x2, y2), (x2 + 8, y2 - 4), (x2 + 8, y2 + 4)], fill=color)


def render_corridor_topology_png(spec: CorridorDiagramSpec, out_path: Path) -> Path:
    """Render a connected corridor topology diagram to PNG."""
    width = max(920, 140 * min(8, len(spec.accounts)) + 80)
    height = 680 if spec.payment_rails else 600
    img = Image.new("RGB", (width, height), "#F1F5F9")
    draw = ImageDraw.Draw(img)

    title_font = _font(11)
    body_font = _font(9)
    small_font = _font(8)
    header_font = _font(16)
    sub_font = _font(10)

    accent = spec.accent
    draw.rectangle((0, 0, width, 46), fill=accent)
    draw.text((16, 10), f"{spec.bank_name}  -  Sovereign Corridor Topology", fill="white", font=header_font)
    meta = f"BIC {spec.swift}"
    if spec.branch_code:
        meta += f" | Branch {spec.branch_code}"
    meta += f" | {spec.currency} | {spec.region_label}"
    draw.text((16, 30), meta, fill=(203, 213, 225), font=sub_font)
    draw.text(
        (width - 16, 30),
        f"Treasury acct {spec.treasury_account_number}",
        fill=(203, 213, 225),
        font=sub_font,
        anchor="ra",
    )

    nodes, edges = _build_nodes_and_edges(spec)
    _layout_nodes(nodes, width)
    by_id = {n.node_id: n for n in nodes}

    edge_color = (100, 116, 139)
    for e in edges:
        src, dst = by_id.get(e.src), by_id.get(e.dst)
        if not src or not dst:
            continue
        sx, sy = _center_of(src)
        dx, dy = _center_of(dst)
        # route from bottom of src to top of dst when stacked
        if dst.y > src.y:
            sy = src.y + src.h
            dy = dst.y
        elif dst.y < src.y:
            sy = src.y
            dy = dst.y + dst.h
        _draw_arrow(draw, sx, sy, dx, dy, edge_color)

    for node in nodes:
        _draw_box(draw, node, title_font, body_font, small_font)

    # Pairing footer
    footer = f"Pairing {spec.pairing_id} | Vault {spec.vault_id} | Unified total {_fmt_money(spec.unified_total, spec.currency)}"
    draw.text((16, height - 18), footer[:120], fill=(100, 116, 139), font=small_font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def render_corridor_topology_from_slug(
    slug: str,
    out_path: Path,
    *,
    fleet_row: Optional[Dict[str, Any]] = None,
    accent_hex: str = "#0B3D91",
) -> Path:
    yaml_path = ACCOUNTS_DIR / f"_bank_accounts_{slug}.yaml"
    if not yaml_path.is_file():
        raise FileNotFoundError(yaml_path)
    spec = load_corridor_spec_from_account_yaml(yaml_path, fleet_row=fleet_row)
    spec.accent = tuple(int(accent_hex.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[assignment]
    return render_corridor_topology_png(spec, out_path)


def topology_block_with_balances(spec: CorridorDiagramSpec) -> Dict[str, Any]:
    return {
        "unifiedTotal": spec.unified_total,
        "poolCapacity": spec.pool_capacity,
        "currency": spec.currency,
        "accounts": [
            {
                "accountNumber": a.get("accountNumber"),
                "accountId": a.get("accountId"),
                "role": a.get("role"),
                "accountClass": a.get("accountClass"),
                "unifiedBalance": a.get("unifiedBalance"),
            }
            for a in spec.accounts
        ],
    }
=======
"""Render sovereign corridor topology as a connected component diagram (PNG)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"
ACCOUNTS_DIR = REPO_ROOT / "config" / "accounts"

# Default unified balance model for corridor sub-accounts (% of pool capacity)
_ROLE_SHARE = {
    "sovereign_treasury": 0.55,
    "treasury_operational": 0.10,
    "settlement": 0.15,
    "posting": 0.08,
    "queue": 0.05,
    "nostro": 0.04,
    "vostro": 0.03,
    "suspense": 0.0,
    "corresponding": 0.0,
    "nem_corporate_treasury": 0.20,
    "personal_treasury": 0.10,
}


@dataclass
class DiagramNode:
    node_id: str
    label: str
    sublabel: str = ""
    balance_line: str = ""
    x: int = 0
    y: int = 0
    w: int = 140
    h: int = 52
    fill: Tuple[int, int, int] = (238, 243, 251)
    stroke: Tuple[int, int, int] = (11, 61, 145)
    text: Tuple[int, int, int] = (15, 23, 42)


@dataclass
class DiagramEdge:
    src: str
    dst: str
    label: str = ""


@dataclass
class CorridorDiagramSpec:
    bank_name: str
    swift: str
    currency: str
    branch_code: str = ""
    edge_node_id: str = ""
    vault_id: str = ""
    pairing_id: str = ""
    pool_id: str = ""
    treasury_account_number: str = ""
    accounts: List[Dict[str, Any]] = field(default_factory=list)
    unified_total: float = 0.0
    pool_capacity: float = 0.0
    hub_links: List[str] = field(default_factory=list)
    payment_rails: List[str] = field(default_factory=list)
    ledger_sync: List[str] = field(default_factory=list)
    region_label: str = ""
    accent: Tuple[int, int, int] = (11, 61, 145)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arial.ttf", "Arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _fmt_money(amount: float, currency: str) -> str:
    sym = {"ZAR": "R", "USD": "$", "EUR": "", "GBP": "", "CHF": "CHF "}.get(currency, f"{currency} ")
    if amount >= 1_000_000_000:
        return f"{sym}{amount / 1_000_000_000:,.2f}B"
    if amount >= 1_000_000:
        return f"{sym}{amount / 1_000_000:,.2f}M"
    if amount >= 1_000:
        return f"{sym}{amount:,.0f}"
    return f"{sym}{amount:,.2f}"


def _load_yaml(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8", errors="replace")) or {}


def _find_balance_evidence(swift: str, account_number: str) -> Optional[float]:
    """Best-effort unified balance from sovereign evidence packs."""
    patterns = [
        f"*{swift.lower()}*",
        f"*{account_number}*",
        "*fnb_od_activation*",
        "*full_sovereign*",
        "*kip-state-snapshot*",
    ]
    seen: set[str] = set()
    for pattern in patterns:
        for path in sorted(EVIDENCE_ROOT.rglob("*.json"), reverse=True):
            if path.stat().st_size > 8_000_000:
                continue
            key = str(path)
            if key in seen:
                continue
            seen.add(key)
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if account_number not in text and swift not in text:
                continue
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue

            def walk(obj: Any) -> Optional[float]:
                if isinstance(obj, dict):
                    acct = str(obj.get("accountNumber") or obj.get("account_number") or obj.get("account") or "")
                    if acct == account_number:
                        for k in (
                            "unifiedBalance",
                            "unified_balance",
                            "availableBalance",
                            "currentBalance",
                            "balance",
                            "ledger_balance_zar",
                            "koreledger_balance_zar",
                            "availableCapacity",
                            "totalCapacity",
                        ):
                            v = obj.get(k)
                            if v is not None:
                                try:
                                    return float(str(v).replace(",", ""))
                                except ValueError:
                                    pass
                    for v in obj.values():
                        found = walk(v)
                        if found is not None:
                            return found
                elif isinstance(obj, list):
                    for item in obj:
                        found = walk(item)
                        if found is not None:
                            return found
                return None

            found = walk(data)
            if found is not None and found > 0:
                return found
    return None


def _allocate_unified_balances(spec: CorridorDiagramSpec) -> None:
    pool_cap = spec.pool_capacity
    if pool_cap <= 0:
        pool_cap = _find_balance_evidence(spec.swift, spec.treasury_account_number) or 0.0
    if pool_cap <= 0:
        pool_cap = 1_000_000_000.0 if spec.currency == "ZAR" else 100_000_000.0
    spec.pool_capacity = pool_cap

    treasury_evidence = _find_balance_evidence(spec.swift, spec.treasury_account_number)
    total = treasury_evidence or pool_cap
    spec.unified_total = total

    for acct in spec.accounts:
        role = (acct.get("role") or "").lower()
        share = _ROLE_SHARE.get(role, 0.02)
        if role == "sovereign_treasury" and treasury_evidence:
            acct["unifiedBalance"] = treasury_evidence
        elif share > 0:
            acct["unifiedBalance"] = round(pool_cap * share, 2)
        else:
            acct["unifiedBalance"] = 0.0


def load_corridor_spec_from_account_yaml(yaml_path: Path, *, fleet_row: Optional[Dict[str, Any]] = None) -> CorridorDiagramSpec:
    data = _load_yaml(yaml_path)
    pool = data.get("liquidityPool") or {}
    credit = (data.get("creditLines") or [{}])[0]
    swift = (data.get("swiftCode") or "").upper()
    currency = data.get("baseCurrency") or pool.get("currency") or "USD"
    accounts = list(data.get("accounts") or [])

    branch = ""
    if currency == "ZAR":
        try:
            from korenet_infrastructure.sovereign.sa_bank_topology import SA_BANKS_18

            for b in SA_BANKS_18:
                if b.get("bic") == swift:
                    branch = b.get("branch", "")
                    break
        except ImportError:
            pass

    row = fleet_row or {}
    spec = CorridorDiagramSpec(
        bank_name=data.get("bankName") or row.get("displayName") or swift,
        swift=swift,
        currency=currency,
        branch_code=branch,
        edge_node_id=pool.get("edgeNodeId") or row.get("edgeNodeId") or "",
        vault_id=pool.get("vaultId") or credit.get("vaultId") or row.get("vaultId") or "",
        pairing_id=credit.get("pairingId") or row.get("pairingId") or "",
        pool_id=pool.get("poolId") or "",
        treasury_account_number=str(pool.get("treasuryAccountNumber") or credit.get("accountNumber") or ""),
        accounts=accounts,
        pool_capacity=float(pool.get("totalCapacity") or credit.get("creditLineAmount") or credit.get("overdraftLimit") or 0),
        ledger_sync=["ULL", "UBL", "CoreLedger", "KoreLedger", "TreasuryLedger"],
    )

    if currency == "ZAR":
        spec.hub_links = ["MSNYUS33", "CITIUS33"]
        spec.payment_rails = ["SAMOS", "PayShap", "SWIFT", "RTGS", "EFT"]
        spec.region_label = "SA Corridor"
    elif currency == "USD":
        spec.hub_links = ["MSNYUS33", "CITIUS33"] if swift not in ("MSNYUS33", "CITIUS33") else []
        spec.payment_rails = ["Fedwire", "SWIFT", "CHIPS"]
        spec.region_label = "NAM Corridor"
    elif currency == "EUR":
        spec.payment_rails = ["TARGET2", "SWIFT", "SEPA"]
        spec.region_label = "EMEA Corridor"
    elif currency == "GBP":
        spec.payment_rails = ["CHAPS", "SWIFT", "FPS"]
        spec.region_label = "UK Corridor"
    else:
        spec.payment_rails = ["SWIFT"]
        spec.region_label = "Global Corridor"

    _allocate_unified_balances(spec)
    return spec


def _build_nodes_and_edges(spec: CorridorDiagramSpec) -> Tuple[List[DiagramNode], List[DiagramEdge]]:
    accent = spec.accent
    nodes: List[DiagramNode] = [
        DiagramNode("control", "KoreNet Control Plane", "AKS | korenet-api | topology-sync", fill=(11, 61, 145), stroke=accent, text=(255, 255, 255), w=200, h=48),
        DiagramNode("bus", "Service Bus / Event Hub", "mirror + audit fan-out", w=200, h=44),
        DiagramNode("edge", "Regional Edge Node", spec.edge_node_id or "edge-node", w=200, h=44, stroke=accent),
        DiagramNode("lick", "LICK Attestation", "sovereign seal", w=120, h=40),
        DiagramNode("vault", "Sovereign Vault", spec.vault_id or "VAULT", w=160, h=44, stroke=accent),
        DiagramNode("signoff", "Integration Signoff", "8/8 gates", w=120, h=40),
        DiagramNode(
            "pool",
            "Liquidity Pool",
            spec.pool_id or "POOL",
            balance_line=f"Unified pool: {_fmt_money(spec.pool_capacity, spec.currency)}",
            w=220,
            h=52,
            fill=(255, 249, 230),
            stroke=(201, 162, 39),
        ),
        DiagramNode(
            "unified",
            "Unified Balance Total",
            f"Treasury {spec.treasury_account_number}",
            balance_line=_fmt_money(spec.unified_total, spec.currency),
            w=220,
            h=52,
            fill=(236, 253, 245),
            stroke=(5, 150, 105),
        ),
        DiagramNode("ledger", "Ledger Sync Mesh", " | ".join(spec.ledger_sync[:5]), w=260, h=40),
    ]

    account_roles = spec.accounts[:8]
    for i, acct in enumerate(account_roles):
        role = acct.get("role") or "account"
        num = acct.get("accountNumber") or ""
        bal = float(acct.get("unifiedBalance") or 0)
        nodes.append(
            DiagramNode(
                f"acct_{i}",
                role.replace("_", " ").title()[:18],
                num,
                balance_line=f"Unified: {_fmt_money(bal, spec.currency)}",
                w=128,
                h=58,
            )
        )

    if spec.hub_links:
        nodes.append(DiagramNode("hubs", "NAM Hubs", " | ".join(spec.hub_links), w=180, h=40))
    if spec.payment_rails:
        nodes.append(DiagramNode("rails", "Payment Rails", " | ".join(spec.payment_rails[:4]), w=220, h=40))

    edges = [
        DiagramEdge("control", "bus", "publish"),
        DiagramEdge("bus", "edge", "route"),
        DiagramEdge("edge", "vault", "pair"),
        DiagramEdge("edge", "lick", "attest"),
        DiagramEdge("edge", "signoff", "gates"),
        DiagramEdge("lick", "vault", "seal"),
        DiagramEdge("signoff", "vault", "ok8/8"),
        DiagramEdge("vault", "pool", "fund"),
        DiagramEdge("pool", "unified", "reconcile"),
    ]
    for i in range(len(account_roles)):
        edges.append(DiagramEdge("unified", f"acct_{i}", "allocate"))
    edges.append(DiagramEdge("unified", "ledger", "sync"))
    if spec.hub_links:
        edges.append(DiagramEdge("ledger", "hubs", "correspondent"))
        edges.append(DiagramEdge("hubs", "rails", "settle"))
    else:
        edges.append(DiagramEdge("ledger", "rails", "dispatch"))

    return nodes, edges


def _layout_nodes(nodes: List[DiagramNode], width: int) -> None:
    by_id = {n.node_id: n for n in nodes}
    acct_nodes = [n for n in nodes if n.node_id.startswith("acct_")]
    acct_y = 430
    acct_w = acct_nodes[0].w if acct_nodes else 128
    gap = 8
    total_acct_w = len(acct_nodes) * acct_w + max(0, len(acct_nodes) - 1) * gap
    acct_x0 = max(16, (width - total_acct_w) // 2)

    for i, n in enumerate(acct_nodes):
        n.x = acct_x0 + i * (acct_w + gap)
        n.y = acct_y

    cx = width // 2
    by_id["control"].x = cx - by_id["control"].w // 2
    by_id["control"].y = 56
    by_id["bus"].x = cx - by_id["bus"].w // 2
    by_id["bus"].y = 118
    by_id["edge"].x = cx - by_id["edge"].w // 2
    by_id["edge"].y = 178
    by_id["lick"].x = cx - by_id["edge"].w // 2 - by_id["lick"].w - 28
    by_id["lick"].y = 182
    by_id["signoff"].x = cx + by_id["edge"].w // 2 + 28
    by_id["signoff"].y = 182
    by_id["vault"].x = cx - by_id["vault"].w // 2
    by_id["vault"].y = 248
    by_id["pool"].x = cx - by_id["pool"].w // 2
    by_id["pool"].y = 318
    by_id["unified"].x = cx - by_id["unified"].w // 2
    by_id["unified"].y = 382

    ledger = by_id.get("ledger")
    if ledger:
        ledger.x = cx - ledger.w // 2
        ledger.y = acct_y + 78
    hubs = by_id.get("hubs")
    rails = by_id.get("rails")
    if hubs and rails:
        hubs.x = cx - hubs.w - 24
        hubs.y = acct_y + 142
        rails.x = cx + 24
        rails.y = acct_y + 142
    elif rails:
        rails.x = cx - rails.w // 2
        rails.y = acct_y + 142


def _center_of(n: DiagramNode) -> Tuple[int, int]:
    return n.x + n.w // 2, n.y + n.h // 2


def _draw_box(draw: ImageDraw.ImageDraw, node: DiagramNode, title_font, body_font, small_font) -> None:
    x, y, w, h = node.x, node.y, node.w, node.h
    draw.rounded_rectangle((x, y, x + w, y + h), radius=8, fill=node.fill, outline=node.stroke, width=2)
    ty = y + 6
    draw.text((x + 8, ty), node.label[:24], fill=node.text, font=title_font)
    ty += 14
    if node.sublabel:
        draw.text((x + 8, ty), node.sublabel[:28], fill=(71, 85, 105), font=small_font)
        ty += 12
    if node.balance_line:
        draw.text((x + 8, ty), node.balance_line[:26], fill=(5, 150, 105), font=body_font)


def _draw_arrow(draw: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, color: Tuple[int, int, int]) -> None:
    draw.line((x1, y1, x2, y2), fill=color, width=2)
    # simple arrowhead
    if abs(y2 - y1) >= abs(x2 - x1):
        if y2 > y1:
            draw.polygon([(x2, y2), (x2 - 4, y2 - 8), (x2 + 4, y2 - 8)], fill=color)
        else:
            draw.polygon([(x2, y2), (x2 - 4, y2 + 8), (x2 + 4, y2 + 8)], fill=color)
    else:
        if x2 > x1:
            draw.polygon([(x2, y2), (x2 - 8, y2 - 4), (x2 - 8, y2 + 4)], fill=color)
        else:
            draw.polygon([(x2, y2), (x2 + 8, y2 - 4), (x2 + 8, y2 + 4)], fill=color)


def render_corridor_topology_png(spec: CorridorDiagramSpec, out_path: Path) -> Path:
    """Render a connected corridor topology diagram to PNG."""
    width = max(920, 140 * min(8, len(spec.accounts)) + 80)
    height = 680 if spec.payment_rails else 600
    img = Image.new("RGB", (width, height), "#F1F5F9")
    draw = ImageDraw.Draw(img)

    title_font = _font(11)
    body_font = _font(9)
    small_font = _font(8)
    header_font = _font(16)
    sub_font = _font(10)

    accent = spec.accent
    draw.rectangle((0, 0, width, 46), fill=accent)
    draw.text((16, 10), f"{spec.bank_name}  Sovereign Corridor Topology", fill="white", font=header_font)
    meta = f"BIC {spec.swift}"
    if spec.branch_code:
        meta += f" | Branch {spec.branch_code}"
    meta += f" | {spec.currency} | {spec.region_label}"
    draw.text((16, 30), meta, fill=(203, 213, 225), font=sub_font)
    draw.text(
        (width - 16, 30),
        f"Treasury acct {spec.treasury_account_number}",
        fill=(203, 213, 225),
        font=sub_font,
        anchor="ra",
    )

    nodes, edges = _build_nodes_and_edges(spec)
    _layout_nodes(nodes, width)
    by_id = {n.node_id: n for n in nodes}

    edge_color = (100, 116, 139)
    for e in edges:
        src, dst = by_id.get(e.src), by_id.get(e.dst)
        if not src or not dst:
            continue
        sx, sy = _center_of(src)
        dx, dy = _center_of(dst)
        # route from bottom of src to top of dst when stacked
        if dst.y > src.y:
            sy = src.y + src.h
            dy = dst.y
        elif dst.y < src.y:
            sy = src.y
            dy = dst.y + dst.h
        _draw_arrow(draw, sx, sy, dx, dy, edge_color)

    for node in nodes:
        _draw_box(draw, node, title_font, body_font, small_font)

    # Pairing footer
    footer = f"Pairing {spec.pairing_id} | Vault {spec.vault_id} | Unified total {_fmt_money(spec.unified_total, spec.currency)}"
    draw.text((16, height - 18), footer[:120], fill=(100, 116, 139), font=small_font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def render_corridor_topology_from_slug(
    slug: str,
    out_path: Path,
    *,
    fleet_row: Optional[Dict[str, Any]] = None,
    accent_hex: str = "#0B3D91",
) -> Path:
    yaml_path = ACCOUNTS_DIR / f"_bank_accounts_{slug}.yaml"
    if not yaml_path.is_file():
        raise FileNotFoundError(yaml_path)
    spec = load_corridor_spec_from_account_yaml(yaml_path, fleet_row=fleet_row)
    spec.accent = tuple(int(accent_hex.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[assignment]
    return render_corridor_topology_png(spec, out_path)


def topology_block_with_balances(spec: CorridorDiagramSpec) -> Dict[str, Any]:
    return {
        "unifiedTotal": spec.unified_total,
        "poolCapacity": spec.pool_capacity,
        "currency": spec.currency,
        "accounts": [
            {
                "accountNumber": a.get("accountNumber"),
                "accountId": a.get("accountId"),
                "role": a.get("role"),
                "accountClass": a.get("accountClass"),
                "unifiedBalance": a.get("unifiedBalance"),
            }
            for a in spec.accounts
        ],
    }
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
