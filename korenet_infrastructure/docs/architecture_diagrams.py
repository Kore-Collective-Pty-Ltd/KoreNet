"""
KoreNet Architecture Diagram Generator
Generates SVG architecture diagrams for the KoreNet platform.

Diagrams:
1. System Topology Map - All 16 modules and their connections
2. Payment Lifecycle - 32-state machine flow diagram
3. Banking Rails - SA banking rail architecture
4. Interceptor Pipeline - 15-responsibility pipeline
5. Ledger Fabric - Five-layer ledger architecture
6. Compliance Pipeline - AML/PEP/Sanctions flow
"""

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List

logger = logging.getLogger("KoreNet.ArchitectureDiagrams")


class ArchitectureDiagramGenerator:
    """Generates SVG architecture diagrams for KoreNet documentation."""

    def __init__(self, output_dir: str = "docs_output") -> None:
        self._output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def generate_all(self) -> Dict[str, Any]:
        """Generate all architecture diagrams."""
        diagrams = {
            "system_topology": self.generate_system_topology(),
            "payment_lifecycle": self.generate_payment_lifecycle(),
            "banking_rails": self.generate_banking_rails(),
            "interceptor_pipeline": self.generate_interceptor_pipeline(),
            "ledger_fabric": self.generate_ledger_fabric(),
            "compliance_pipeline": self.generate_compliance_pipeline(),
        }

        manifest = {
            "suite": "KoreNet Architecture Diagrams",
            "version": "7777.7.7",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_diagrams": len(diagrams),
            "diagrams": {
                name: {"title": d["title"], "path": d.get("path", "")}
                for name, d in diagrams.items()
            },
        }
        return manifest

    def _save_svg(self, filename: str, svg: str) -> str:
        path = os.path.join(self._output_dir, filename)
        with open(path, "w") as f:
            f.write(svg)
        return path

    # ── Shared SVG helpers ───────────────────────────────────────

    @staticmethod
    def _svg_header(width: int, height: int, title: str = "") -> str:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" font-family="Segoe UI, system-ui, sans-serif">\n'
            f'<defs>\n'
            f'  <linearGradient id="bg-grad" x1="0%" y1="0%" x2="100%" y2="100%">\n'
            f'    <stop offset="0%" style="stop-color:#0a0e17"/>\n'
            f'    <stop offset="100%" style="stop-color:#111827"/>\n'
            f'  </linearGradient>\n'
            f'  <linearGradient id="blue-grad" x1="0%" y1="0%" x2="100%" y2="100%">\n'
            f'    <stop offset="0%" style="stop-color:#3b82f6"/>\n'
            f'    <stop offset="100%" style="stop-color:#2563eb"/>\n'
            f'  </linearGradient>\n'
            f'  <linearGradient id="green-grad" x1="0%" y1="0%" x2="100%" y2="100%">\n'
            f'    <stop offset="0%" style="stop-color:#10b981"/>\n'
            f'    <stop offset="100%" style="stop-color:#059669"/>\n'
            f'  </linearGradient>\n'
            f'  <linearGradient id="purple-grad" x1="0%" y1="0%" x2="100%" y2="100%">\n'
            f'    <stop offset="0%" style="stop-color:#8b5cf6"/>\n'
            f'    <stop offset="100%" style="stop-color:#7c3aed"/>\n'
            f'  </linearGradient>\n'
            f'  <linearGradient id="cyan-grad" x1="0%" y1="0%" x2="100%" y2="100%">\n'
            f'    <stop offset="0%" style="stop-color:#06b6d4"/>\n'
            f'    <stop offset="100%" style="stop-color:#0891b2"/>\n'
            f'  </linearGradient>\n'
            f'  <linearGradient id="red-grad" x1="0%" y1="0%" x2="100%" y2="100%">\n'
            f'    <stop offset="0%" style="stop-color:#ef4444"/>\n'
            f'    <stop offset="100%" style="stop-color:#dc2626"/>\n'
            f'  </linearGradient>\n'
            f'  <linearGradient id="yellow-grad" x1="0%" y1="0%" x2="100%" y2="100%">\n'
            f'    <stop offset="0%" style="stop-color:#f59e0b"/>\n'
            f'    <stop offset="100%" style="stop-color:#d97706"/>\n'
            f'  </linearGradient>\n'
            f'  <filter id="shadow">\n'
            f'    <feDropShadow dx="0" dy="2" stdDeviation="3" flood-opacity="0.3"/>\n'
            f'  </filter>\n'
            f'</defs>\n'
            f'<rect width="{width}" height="{height}" fill="url(#bg-grad)"/>\n'
        )

    @staticmethod
    def _svg_footer() -> str:
        return '</svg>'

    @staticmethod
    def _svg_title(x: int, y: int, text: str, subtitle: str = "") -> str:
        s = f'<text x="{x}" y="{y}" fill="#3b82f6" font-size="22" font-weight="700">{text}</text>\n'
        if subtitle:
            s += f'<text x="{x}" y="{y + 22}" fill="#9ca3af" font-size="12">{subtitle}</text>\n'
        return s

    @staticmethod
    def _svg_box(
        x: int, y: int, w: int, h: int,
        label: str, sublabel: str = "",
        fill: str = "#1f2937", stroke: str = "#374151",
        text_color: str = "#f9fafb", sublabel_color: str = "#9ca3af",
        rx: int = 8, font_size: int = 12,
    ) -> str:
        s = (
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.5" filter="url(#shadow)"/>\n'
        )
        text_y = y + h // 2 + 4 if not sublabel else y + h // 2 - 2
        s += (
            f'<text x="{x + w // 2}" y="{text_y}" fill="{text_color}" '
            f'font-size="{font_size}" font-weight="600" text-anchor="middle">{label}</text>\n'
        )
        if sublabel:
            s += (
                f'<text x="{x + w // 2}" y="{text_y + 14}" fill="{sublabel_color}" '
                f'font-size="9" text-anchor="middle">{sublabel}</text>\n'
            )
        return s

    @staticmethod
    def _svg_arrow(
        x1: int, y1: int, x2: int, y2: int,
        color: str = "#4b5563", width: float = 1.5,
    ) -> str:
        return (
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
            f'stroke="{color}" stroke-width="{width}" '
            f'marker-end="url(#arrowhead-{color.replace("#", "")})"/>\n'
        )

    @staticmethod
    def _svg_arrowhead_defs(colors: List[str]) -> str:
        s = ""
        for c in colors:
            cid = c.replace("#", "")
            s += (
                f'<marker id="arrowhead-{cid}" markerWidth="8" markerHeight="6" '
                f'refX="8" refY="3" orient="auto">\n'
                f'  <polygon points="0 0, 8 3, 0 6" fill="{c}"/>\n'
                f'</marker>\n'
            )
        return s

    # ── 1. System Topology ───────────────────────────────────────

    def generate_system_topology(self) -> Dict[str, Any]:
        """Generate KoreNet system topology map."""
        w, h = 1200, 800
        svg = self._svg_header(w, h)
        svg += '<defs>\n' + self._svg_arrowhead_defs(["#3b82f6", "#10b981", "#8b5cf6", "#4b5563"]) + '</defs>\n'
        svg += self._svg_title(30, 40, "KoreNet System Topology", "v7777.7.7 - 16 Core Modules")

        # Central hub - Payment Interceptor
        svg += self._svg_box(440, 340, 320, 60, "KorePaymentInterceptor",
                             "Central Pipeline (15 responsibilities)", fill="#1e3a5f", stroke="#3b82f6")

        # Top row - Entry & Identity
        modules_top = [
            (30, 80, "Kore Now", "Real-time Layer", "#1f2937", "#06b6d4"),
            (220, 80, "Kore ID", "Identity System", "#1f2937", "#8b5cf6"),
            (410, 80, "BIC Validator", "ISO 9362", "#1f2937", "#f59e0b"),
            (600, 80, "Compliance", "AML/PEP/Sanctions", "#1f2937", "#ef4444"),
            (790, 80, "Kore Router", "Route Selection", "#1f2937", "#3b82f6"),
            (980, 80, "Kore Orchestrator", "Orchestration", "#1f2937", "#8b5cf6"),
        ]

        for x, y, label, sub, fill, stroke in modules_top:
            svg += self._svg_box(x, y, 170, 50, label, sub, fill=fill, stroke=stroke)

        # Left column - Pre-settlement
        modules_left = [
            (30, 240, "Kore Oracle", "Rates & Fees"),
            (30, 320, "Infinity Engine", "Pre-Settlement"),
            (30, 400, "Omega Engine", "Final Commit"),
            (30, 480, "Escrow Manager", "Lock/Release"),
        ]

        for x, y, label, sub in modules_left:
            svg += self._svg_box(x, y, 170, 50, label, sub, stroke="#10b981")

        # Right column - Settlement & Post
        modules_right = [
            (1000, 240, "Atomic Settlement", "Settlement"),
            (1000, 320, "Ledger Fabric", "5-Layer Ledger"),
            (1000, 400, "Ledger Merge", "Cross-Layer"),
            (1000, 480, "Reconciliation", "Proofs"),
        ]

        for x, y, label, sub in modules_right:
            svg += self._svg_box(x, y, 170, 50, label, sub, stroke="#8b5cf6")

        # Bottom row - Output
        modules_bottom = [
            (100, 600, "PayPack v7777.7.7", "Documentation"),
            (340, 600, "Bank Slip Capture", "Confirmation"),
            (580, 600, "Monitoring Fabric", "Alerting"),
            (820, 600, "Transaction Repair", "Recovery"),
        ]

        for x, y, label, sub in modules_bottom:
            svg += self._svg_box(x, y, 200, 50, label, sub, stroke="#06b6d4")

        # Banking Rails box
        svg += self._svg_box(340, 460, 520, 55, "Banking Rails (PASA EFT / PayShap / SAMOS RTGS)",
                             "6 SA Bank Connectors", fill="#1a2332", stroke="#f59e0b")

        # Connection lines to interceptor
        for x, _, _, _, _, _ in modules_top:
            svg += f'<line x1="{x + 85}" y1="130" x2="{min(max(x + 85, 440), 760)}" y2="340" stroke="#4b5563" stroke-width="1" stroke-dasharray="4"/>\n'

        for _, y, _, _ in modules_left:
            svg += f'<line x1="200" y1="{y + 25}" x2="440" y2="370" stroke="#10b981" stroke-width="1" stroke-dasharray="4"/>\n'

        for _, y, _, _ in modules_right:
            svg += f'<line x1="1000" y1="{y + 25}" x2="760" y2="370" stroke="#8b5cf6" stroke-width="1" stroke-dasharray="4"/>\n'

        # Version badge
        svg += self._svg_box(1050, 720, 120, 30, "v7777.7.7", fill="#1e3a5f", stroke="#3b82f6", rx=15, font_size=11)

        svg += self._svg_footer()
        path = self._save_svg("system_topology.svg", svg)
        return {"title": "KoreNet System Topology Map", "path": path, "svg": svg}

    # ── 2. Payment Lifecycle ─────────────────────────────────────

    def generate_payment_lifecycle(self) -> Dict[str, Any]:
        """Generate payment state machine lifecycle diagram."""
        w, h = 1200, 900

        states = [
            "CREATED", "INGESTED", "UETR_ASSIGNED", "KORE_NOW_INTERCEPTED",
            "AML_PRECHECK", "PEP_SCREEN", "SANCTIONS_CHECK", "COMPLIANCE_PASS",
            "ROUTER_SELECTION", "ROUTE_CONFIRMED", "INFINITY_READY",
            "ESCROW_OPEN", "ESCROW_LOCK", "OMEGA_RELEASE_AUTHORIZED",
            "RAIL_DISPATCH", "RAIL_ACKNOWLEDGED", "ATOMIC_SETTLEMENT",
            "LEDGER_DEBIT_POSTED", "LEDGER_CREDIT_POSTED", "LEDGER_MERGED",
            "COMMON_LEDGER_SYNC", "RECONCILIATION_CONFIRMED",
            "BANK_SLIP_REQUESTED", "BANK_SLIP_CAPTURED", "FINAL_RELEASE",
            "FUNDS_VISIBLE", "FUNDS_AVAILABLE", "FUNDS_SPENDABLE",
            "VISIBILITY_BROADCAST", "PAYPACK_GENERATED",
            "POST_SETTLEMENT_MONITORING", "FINAL_SETTLED",
        ]

        exceptions = [
            "FAILED", "BLOCKED", "AML_REVIEW", "SANCTIONS_REVIEW",
            "REPAIR_REQUIRED", "UNRECOVERABLE", "SLIP_MISSING",
        ]

        svg = self._svg_header(w, h)
        svg += self._svg_title(30, 40, "Payment State Machine", "32 Normal States + 7 Exception States")

        # Layout: 8 columns x 4 rows for normal states
        cols = 8
        box_w, box_h = 130, 36
        gap_x, gap_y = 140, 52
        start_x, start_y = 30, 80

        for i, state in enumerate(states):
            col = i % cols
            row = i // cols
            x = start_x + col * gap_x
            y = start_y + row * gap_y

            # Color based on phase
            if state == "FINAL_SETTLED":
                stroke = "#10b981"
                fill = "#052e16"
            elif state == "CREATED":
                stroke = "#06b6d4"
                fill = "#164e63"
            elif "COMPLIANCE" in state or "AML" in state or "PEP" in state or "SANCTIONS" in state:
                stroke = "#ef4444"
                fill = "#1f2937"
            elif "ESCROW" in state or "INFINITY" in state or "OMEGA" in state:
                stroke = "#f59e0b"
                fill = "#1f2937"
            elif "LEDGER" in state or "SETTLEMENT" in state or "RECONCILIATION" in state:
                stroke = "#8b5cf6"
                fill = "#1f2937"
            else:
                stroke = "#3b82f6"
                fill = "#1f2937"

            # Truncate long names
            display = state[:18]
            svg += self._svg_box(x, y, box_w, box_h, display, fill=fill, stroke=stroke, font_size=9)

            # Arrow to next state
            if i < len(states) - 1:
                next_col = (i + 1) % cols
                next_row = (i + 1) // cols
                nx = start_x + next_col * gap_x
                ny = start_y + next_row * gap_y

                if next_row == row:
                    # Same row - horizontal arrow
                    svg += f'<line x1="{x + box_w}" y1="{y + box_h // 2}" x2="{nx}" y2="{ny + box_h // 2}" stroke="#4b5563" stroke-width="1"/>\n'
                else:
                    # Next row - curve down
                    svg += f'<path d="M{x + box_w // 2} {y + box_h} Q{x + box_w // 2} {ny - 5} {nx + box_w // 2} {ny}" fill="none" stroke="#4b5563" stroke-width="1"/>\n'

        # Exception states
        ex_y = start_y + 5 * gap_y + 30
        svg += f'<text x="30" y="{ex_y}" fill="#ef4444" font-size="14" font-weight="700">Exception States</text>\n'
        ex_y += 15

        for i, state in enumerate(exceptions):
            x = 30 + i * 160
            svg += self._svg_box(x, ex_y, 140, 36, state, fill="#1f1111", stroke="#ef4444", font_size=10)

        # Legend
        legend_y = ex_y + 70
        svg += f'<text x="30" y="{legend_y}" fill="#9ca3af" font-size="11">Legend:</text>\n'
        legend_items = [
            ("#06b6d4", "Entry"), ("#3b82f6", "Processing"), ("#ef4444", "Compliance"),
            ("#f59e0b", "Pre-Settlement"), ("#8b5cf6", "Settlement"), ("#10b981", "Terminal"),
        ]
        for i, (color, label) in enumerate(legend_items):
            lx = 80 + i * 140
            svg += f'<rect x="{lx}" y="{legend_y - 10}" width="12" height="12" rx="2" fill="{color}"/>\n'
            svg += f'<text x="{lx + 17}" y="{legend_y}" fill="#9ca3af" font-size="10">{label}</text>\n'

        svg += self._svg_footer()
        path = self._save_svg("payment_lifecycle.svg", svg)
        return {"title": "Payment State Machine Lifecycle", "path": path, "svg": svg}

    # ── 3. Banking Rails ─────────────────────────────────────────

    def generate_banking_rails(self) -> Dict[str, Any]:
        """Generate South Africa banking rail architecture diagram."""
        w, h = 1000, 700
        svg = self._svg_header(w, h)
        svg += self._svg_title(30, 40, "South Africa Banking Rail Architecture", "6 Banks - 3 Rail Types")

        # Central dispatcher
        svg += self._svg_box(350, 100, 300, 60, "RailDispatcher",
                             "Central Payment Routing", fill="#1e3a5f", stroke="#3b82f6")

        # Rail types
        rails = [
            (80, 220, "PASA EFT", "T+1 Batch", "#f59e0b"),
            (380, 220, "PayShap", "Instant (R3000)", "#10b981"),
            (680, 220, "SAMOS RTGS", "Real-time HV", "#8b5cf6"),
        ]
        for x, y, label, sub, color in rails:
            svg += self._svg_box(x, y, 240, 50, label, sub, stroke=color)

        # Connection lines from dispatcher to rails
        for x, y, _, _, color in rails:
            svg += f'<line x1="500" y1="160" x2="{x + 120}" y2="{y}" stroke="{color}" stroke-width="1.5" stroke-dasharray="4"/>\n'

        # Banks
        banks = [
            (30, 380, "Standard Bank", "SBZAZAJJ", "SOVEREIGN", "#3b82f6"),
            (210, 380, "Capitec", "CABLZAJJ", "CONNECTED", "#10b981"),
            (390, 380, "FirstRand/FNB", "FIRNZAJJ", "READY", "#f59e0b"),
            (570, 380, "Absa", "ABSAZAJJ", "READY", "#f59e0b"),
            (750, 380, "Nedbank", "NEDSZAJJ", "READY", "#f59e0b"),
            (30, 490, "Investec", "IVESZAJJ", "READY", "#f59e0b"),
        ]

        for x, y, name, bic, status, color in banks:
            svg += self._svg_box(x, y, 160, 55, name, f"{bic} | {status}", stroke=color)

        # SARB
        svg += self._svg_box(350, 580, 300, 55, "South African Reserve Bank (SARB)",
                             "SAMOS Settlement System", fill="#1a2332", stroke="#ef4444")

        # Connector types legend
        svg += f'<text x="30" y="650" fill="#9ca3af" font-size="10">Connector Types: StandardBankConnector (sovereign) | CapitecConnector | SARailConnector (generic)</text>\n'

        svg += self._svg_footer()
        path = self._save_svg("banking_rails.svg", svg)
        return {"title": "South Africa Banking Rail Architecture", "path": path, "svg": svg}

    # ── 4. Interceptor Pipeline ──────────────────────────────────

    def generate_interceptor_pipeline(self) -> Dict[str, Any]:
        """Generate KorePaymentInterceptor pipeline diagram."""
        w, h = 900, 850
        svg = self._svg_header(w, h)
        svg += self._svg_title(30, 40, "KorePaymentInterceptor Pipeline", "15 Ordered Responsibilities")

        responsibilities = [
            ("1. Assign Kore ID", "KID-TXN-UUID", "#06b6d4"),
            ("2. Assign UETR", "UUID v4", "#06b6d4"),
            ("3. Compliance Checks", "AML / PEP / Sanctions", "#ef4444"),
            ("4. Kore Router", "Route Selection", "#3b82f6"),
            ("5. Kore Orchestrator", "Payment Orchestration", "#3b82f6"),
            ("6. Kore Oracle", "Fees & Rates", "#8b5cf6"),
            ("7. Infinity Validation", "Pre-Settlement Readiness", "#f59e0b"),
            ("8. Omega Authorization", "Final Commit Release", "#f59e0b"),
            ("9. Escrow Management", "Lock / Release / Cancel", "#f59e0b"),
            ("10. Record Settlement", "Atomic Debit + Credit", "#10b981"),
            ("11. Merge Ledgers", "5-Layer Reconciliation", "#10b981"),
            ("12. Capture Bank Slip", "Confirmation Artifact", "#8b5cf6"),
            ("13. Generate PayPack", "v7777.7.7 Document", "#8b5cf6"),
            ("14. Broadcast Visibility", "6 Monitoring Hubs", "#06b6d4"),
            ("15. Activate Monitoring", "Post-Settlement Watch", "#06b6d4"),
        ]

        box_w, box_h = 400, 42
        start_x = 250
        start_y = 70

        for i, (label, desc, color) in enumerate(responsibilities):
            y = start_y + i * 50
            svg += self._svg_box(start_x, y, box_w, box_h, label, desc, stroke=color, font_size=11)

            # Arrow to next
            if i < len(responsibilities) - 1:
                svg += f'<line x1="{start_x + box_w // 2}" y1="{y + box_h}" x2="{start_x + box_w // 2}" y2="{y + 50}" stroke="#4b5563" stroke-width="1.5"/>\n'

        # Left side labels
        phases = [
            (70, "Identity", "#06b6d4", 70, 160),
            (250, "Compliance", "#ef4444", 170, 220),
            (320, "Routing", "#3b82f6", 220, 370),
            (490, "Pre-Settlement", "#f59e0b", 370, 520),
            (620, "Settlement", "#10b981", 520, 620),
            (720, "Documentation", "#8b5cf6", 620, 720),
            (820, "Monitoring", "#06b6d4", 720, 820),
        ]

        for y_pos, phase_label, color, _, _ in phases:
            svg += f'<text x="30" y="{y_pos + 20}" fill="{color}" font-size="11" font-weight="600" transform="rotate(-90, 30, {y_pos + 20})">{phase_label}</text>\n'

        # FAIL CLOSED badge
        svg += self._svg_box(700, 80, 150, 35, "FAIL CLOSED", fill="#2d1111", stroke="#ef4444", rx=17, font_size=11)

        svg += self._svg_footer()
        path = self._save_svg("interceptor_pipeline.svg", svg)
        return {"title": "KorePaymentInterceptor Pipeline", "path": path, "svg": svg}

    # ── 5. Ledger Fabric ─────────────────────────────────────────

    def generate_ledger_fabric(self) -> Dict[str, Any]:
        """Generate five-layer ledger fabric diagram."""
        w, h = 900, 600
        svg = self._svg_header(w, h)
        svg += self._svg_title(30, 40, "Five-Layer Ledger Fabric", "Immutable Append-Only Architecture")

        layers = [
            ("Rail Ledger", "Payment rail entries", "#ef4444"),
            ("Core Ledger", "KoreNet core entries", "#3b82f6"),
            ("GL Ledger", "General ledger entries", "#8b5cf6"),
            ("Nostro Ledger", "Correspondent bank entries", "#f59e0b"),
            ("Vault Mirror", "Vault synchronization", "#10b981"),
        ]

        layer_w = 700
        start_x = 100
        start_y = 80

        for i, (name, desc, color) in enumerate(layers):
            y = start_y + i * 85
            svg += self._svg_box(start_x, y, layer_w, 65, name, desc, stroke=color, font_size=14)

            # SHA-256 hash indicator
            svg += self._svg_box(start_x + layer_w + 20, y + 10, 70, 20, "SHA-256",
                                 fill="#111827", stroke="#4b5563", font_size=8)
            svg += self._svg_box(start_x + layer_w + 20, y + 35, 70, 20, "Merkle",
                                 fill="#111827", stroke="#4b5563", font_size=8)

        # Common Ledger Merge at bottom
        merge_y = start_y + 5 * 85 + 10
        svg += self._svg_box(200, merge_y, 500, 55, "Common Ledger Merge",
                             "Cross-Layer Reconciliation + Drift Scoring",
                             fill="#1e3a5f", stroke="#06b6d4")

        # Connection lines from all layers to merge
        for i in range(5):
            y = start_y + i * 85 + 65
            svg += f'<line x1="{start_x + layer_w // 2}" y1="{y}" x2="450" y2="{merge_y}" stroke="#4b5563" stroke-width="1" stroke-dasharray="3"/>\n'

        # Properties
        props_y = merge_y + 70
        svg += f'<text x="100" y="{props_y}" fill="#9ca3af" font-size="11">Properties: Append-only | SHA-256 hashed | Merkle roots | Drift scoring | Canonical hash verification</text>\n'

        svg += self._svg_footer()
        path = self._save_svg("ledger_fabric.svg", svg)
        return {"title": "Five-Layer Ledger Fabric", "path": path, "svg": svg}

    # ── 6. Compliance Pipeline ───────────────────────────────────

    def generate_compliance_pipeline(self) -> Dict[str, Any]:
        """Generate compliance pipeline flow diagram."""
        w, h = 900, 550
        svg = self._svg_header(w, h)
        svg += self._svg_title(30, 40, "Compliance Pipeline", "FAIL CLOSED - All Gates Must Pass")

        # Entry
        svg += self._svg_box(350, 80, 200, 45, "Payment Ingested", fill="#164e63", stroke="#06b6d4")

        # BIC Validation
        svg += self._svg_box(100, 170, 200, 50, "BIC Validation", "ISO 9362 + ABOR Check", stroke="#f59e0b")
        svg += self._svg_box(600, 170, 200, 50, "FAIL: INVALID_BIC", fill="#2d1111", stroke="#ef4444")
        svg += f'<line x1="300" y1="195" x2="600" y2="195" stroke="#ef4444" stroke-width="1" stroke-dasharray="4"/>\n'
        svg += f'<text x="420" y="188" fill="#ef4444" font-size="9">Invalid</text>\n'

        # AML
        svg += self._svg_box(100, 260, 200, 50, "AML Pre-Check", "Threshold + Structuring", stroke="#ef4444")
        svg += self._svg_box(600, 260, 200, 50, "FAIL: AML_REVIEW", fill="#2d1111", stroke="#ef4444")
        svg += f'<line x1="300" y1="285" x2="600" y2="285" stroke="#ef4444" stroke-width="1" stroke-dasharray="4"/>\n'
        svg += f'<text x="420" y="278" fill="#ef4444" font-size="9">Flagged</text>\n'

        # PEP
        svg += self._svg_box(100, 340, 200, 50, "PEP Screening", "Entity Matching", stroke="#ef4444")
        svg += self._svg_box(600, 340, 200, 50, "FAIL: BLOCKED", fill="#2d1111", stroke="#ef4444")
        svg += f'<line x1="300" y1="365" x2="600" y2="365" stroke="#ef4444" stroke-width="1" stroke-dasharray="4"/>\n'
        svg += f'<text x="420" y="358" fill="#ef4444" font-size="9">Match</text>\n'

        # Sanctions
        svg += self._svg_box(100, 420, 200, 50, "Sanctions Check", "OFAC/EU/UN Lists", stroke="#ef4444")
        svg += self._svg_box(600, 420, 200, 50, "FAIL: SANCTIONS_REVIEW", fill="#2d1111", stroke="#ef4444")
        svg += f'<line x1="300" y1="445" x2="600" y2="445" stroke="#ef4444" stroke-width="1" stroke-dasharray="4"/>\n'
        svg += f'<text x="420" y="438" fill="#ef4444" font-size="9">Hit</text>\n'

        # Pass
        svg += self._svg_box(100, 500, 200, 40, "COMPLIANCE_PASS", fill="#052e16", stroke="#10b981")

        # Vertical flow arrows
        for y in [125, 220, 310, 390, 470]:
            svg += f'<line x1="200" y1="{y}" x2="200" y2="{y + 40}" stroke="#4b5563" stroke-width="1.5"/>\n'

        # FAIL CLOSED badge
        svg += self._svg_box(680, 80, 150, 35, "FAIL CLOSED", fill="#2d1111", stroke="#ef4444", rx=17, font_size=11)

        svg += self._svg_footer()
        path = self._save_svg("compliance_pipeline.svg", svg)
        return {"title": "Compliance Pipeline Flow", "path": path, "svg": svg}
