"""Generate Microsoft Teams App Manifest ZIPs for all KoreNet agents and apps — v7.7.7.

Produces installable .zip packages for sideloading into Microsoft Teams.
Each ZIP contains: manifest.json, color.png (192x192), outline.png (32x32).

Schema: https://developer.microsoft.com/en-us/json-schemas/teams/v1.17/MicrosoftTeams.schema.json
"""

from __future__ import annotations

import json
import os
import struct
import uuid
import zipfile
import zlib
from pathlib import Path
from typing import Any, Dict, List

VERSION = "7.7.7"
SCHEMA = "https://developer.microsoft.com/en-us/json-schemas/teams/v1.17/MicrosoftTeams.schema.json"
MANIFEST_VERSION = "1.17"
DEVELOPER_NAME = "Kore Collective Pty Ltd"
WEBSITE_URL = "https://korenet.cloud"
PRIVACY_URL = "https://korenet.cloud/privacy"
TERMS_URL = "https://korenet.cloud/terms"
VALID_DOMAINS = [
    "korenet.cloud",
    "*.korenet.cloud",
    "korenet-copilot.azurewebsites.net",
    "login.microsoftonline.com",
]
ACCENT_COLOR = "#1A1A2E"


def _deterministic_guid(name: str) -> str:
    """Generate a deterministic UUID v5 from a name (reproducible across runs)."""
    namespace = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")  # URL namespace
    return str(uuid.uuid5(namespace, f"korenet.cloud/{name}"))


def _create_png(
    width: int,
    height: int,
    bg_r: int,
    bg_g: int,
    bg_b: int,
    bg_a: int = 255,
) -> bytes:
    """Create a minimal valid RGBA PNG image.

    Produces a real PNG file that Teams will accept as an icon.
    Uses RGBA (color type 6) so outline icons can have transparency.
    """

    def _make_chunk(chunk_type: bytes, data: bytes) -> bytes:
        chunk = chunk_type + data
        crc = zlib.crc32(chunk) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk + struct.pack(">I", crc)

    signature = b"\x89PNG\r\n\x1a\n"

    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    ihdr = _make_chunk(b"IHDR", ihdr_data)

    pixel = bytes([bg_r, bg_g, bg_b, bg_a])
    row = b"\x00" + pixel * width
    raw_data = row * height

    compressed = zlib.compress(raw_data)
    idat = _make_chunk(b"IDAT", compressed)

    iend = _make_chunk(b"IEND", b"")

    return signature + ihdr + idat + iend


# ---------------------------------------------------------------------------
# Color palette per category
# ---------------------------------------------------------------------------
COLORS = {
    "platform": (26, 26, 46),  # #1A1A2E deep navy
    "agent": (16, 185, 129),  # #10B981 emerald
    "persona": (239, 68, 68),  # #EF4444 red
    "system": (59, 130, 246),  # #3B82F6 blue
    "ops": (245, 158, 11),  # #F59E0B amber
}


# ---------------------------------------------------------------------------
# All app definitions
# ---------------------------------------------------------------------------


def _all_apps() -> List[Dict[str, Any]]:
    """Return the full list of Teams apps to generate."""
    apps: List[Dict[str, Any]] = []

    # 1. Main KoreNet Platform App
    apps.append(
        {
            "slug": "korenet-omega-ultra",
            "name_short": "KoreNet Omega Ultra",
            "name_full": "KoreNet Omega Ultra — Sovereign Financial Operating System v7.7.7",
            "description_short": "Sovereign financial OS for cross-border settlement and vaults.",
            "description_full": (
                "KoreNet Omega Ultra v7.7.7 is the sovereign financial operating system powering "
                "high-value cross-border settlement across 54 African nations. It bridges traditional "
                "banking rails (SWIFT, RTGS, PayShap) with decentralized ledger technologies for "
                "institutional and central bank use. Features include real-time payment tracking, "
                "sovereign vault management, NCD registry, compliance automation, and Teams-native "
                "operational dashboards."
            ),
            "category": "platform",
            "bot": True,
            "bot_scopes": ["personal", "team", "groupChat"],
            "commands": [
                {
                    "title": "status",
                    "description": "Show system health and operational status",
                },
                {"title": "payment", "description": "Track or initiate a payment"},
                {"title": "vault", "description": "Vault operations and balances"},
                {"title": "compliance", "description": "Compliance checks and reports"},
                {"title": "sentinel", "description": "Sentinel monitoring dashboard"},
                {"title": "help", "description": "Show available commands"},
            ],
            "static_tabs": [
                {
                    "entity_id": "dashboard",
                    "name": "Dashboard",
                    "content_url": "https://korenet.cloud/dashboard",
                    "website_url": "https://korenet.cloud/dashboard",
                },
                {
                    "entity_id": "payments",
                    "name": "Payments",
                    "content_url": "https://korenet.cloud/payments",
                    "website_url": "https://korenet.cloud/payments",
                },
                {
                    "entity_id": "vaults",
                    "name": "Vaults",
                    "content_url": "https://korenet.cloud/vaults",
                    "website_url": "https://korenet.cloud/vaults",
                },
            ],
        }
    )

    # 2. Agent Fleet Bots (15 agents from AGENT_DEFINITIONS)
    agent_definitions = [
        (
            "Sovereign Vault Agent",
            "vault-manager",
            "Vault creation, monitoring, grant disbursement, and lock-in management.",
            "Manages sovereign vaults, monitors balances, processes grant disbursements, and enforces lock-in periods across all 54 sovereign nations.",
        ),
        (
            "NCD Registry Agent",
            "ncd-registry",
            "NCD issuance, ISIN generation, and Clearstream/Euroclear registration.",
            "Handles Negotiable Certificate of Deposit lifecycle including issuance, ISIN code generation, and registration with Clearstream and Euroclear depositories.",
        ),
        (
            "UETR Tracking Agent",
            "uetr-tracker",
            "UETR issuance, dual-format generation, and global search.",
            "Manages Unique End-to-end Transaction References for SWIFT gpi tracking, dual-format generation (MT/MX), and global search across all corridors.",
        ),
        (
            "Broadcast Agent",
            "broadcaster",
            "ULL broadcast, global broadcast, and sovereignty assertions.",
            "Executes Universal Liquidity Layer broadcasts, global sovereign broadcasts, sovereignty assertions, and lock-in notifications across all corridors.",
        ),
        (
            "Compliance Agent",
            "compliance",
            "AML screening, KYC verification, and sanctions checking.",
            "Performs AML screening, KYC verification, sanctions list checking, and SARB regulatory reporting for all sovereign transactions.",
        ),
        (
            "Settlement Agent",
            "settlement",
            "Settlement finality, clearing house integration, and RTGS settlement.",
            "Manages settlement finality, clearing house integration, RTGS settlement, and PayShap instant payment settlement across all banking rails.",
        ),
        (
            "Genesis Pipeline Agent",
            "genesis-pipeline",
            "Pre-genesis, genesis execution, and post-genesis global sync.",
            "Orchestrates the Genesis Transaction pipeline: pre-genesis validation, genesis execution, post-genesis reconciliation, and global ledger sync.",
        ),
        (
            "Security Agent",
            "security",
            "Threat detection, incident response, and vulnerability scanning.",
            "Performs real-time threat detection, automated incident response, vulnerability scanning, and access control enforcement across all sovereign systems.",
        ),
        (
            "Marketing Agent",
            "marketing",
            "Campaign creation, audience targeting, and analytics reporting.",
            "Manages marketing campaigns, audience targeting, content generation, analytics reporting, brand management, social media, email marketing, and event management.",
        ),
        (
            "Treasury Agent",
            "treasury",
            "Liquidity management, FX management, and reserve management.",
            "Manages treasury operations including liquidity management, foreign exchange operations, credit line management, and reserve management across all sovereign vaults.",
        ),
        (
            "Audit Agent",
            "auditor",
            "Compliance audit, financial audit, and regulatory audit.",
            "Performs compliance audits, financial audits, system audits, and regulatory audits across all sovereign operations with LICK-signed evidence trails.",
        ),
        (
            "Repair Agent",
            "repair",
            "Inconsistency detection, auto-repair, and reconciliation.",
            "Detects ledger inconsistencies, performs automatic repair, reconciliation, and orphan transaction sweep across all sovereign databases.",
        ),
        (
            "Reporting Agent",
            "reporter",
            "Dashboard generation, PDF reports, and real-time reporting.",
            "Generates operational dashboards, PDF reports, real-time reporting feeds, and scheduled reports for all sovereign operations.",
        ),
        (
            "PayShap Agent",
            "payshap",
            "Instant payment, RTP management, and QR payments.",
            "Manages PayShap instant payments, real-time payment management, proxy resolution, and QR code payment processing.",
        ),
        (
            "PASA Agent",
            "pasa",
            "Rail crossing, mandate management, and clearing house integration.",
            "Manages PASA rail crossings, mandate management, clearing house integration, and SARB settlement for the South African payment system.",
        ),
    ]

    for name, slug, short_desc, full_desc in agent_definitions:
        bot_slug = f"korenet-agent-{slug}"
        apps.append(
            {
                "slug": bot_slug,
                "name_short": f"KoreNet {name}",
                "name_full": f"KoreNet {name} — Copilot Studio Agent v{VERSION}",
                "description_short": short_desc,
                "description_full": full_desc,
                "category": "agent",
                "bot": True,
                "bot_scopes": ["personal", "team", "groupChat"],
                "commands": [
                    {
                        "title": "status",
                        "description": f"Show {name} status and health",
                    },
                    {
                        "title": "execute",
                        "description": f"Execute {name} primary action",
                    },
                    {"title": "report", "description": f"Generate {name} report"},
                    {"title": "help", "description": "Show available commands"},
                ],
            }
        )

    # 3. Sovereign Persona Bots (6 personas)
    persona_definitions = [
        (
            "General Benjii",
            "general-benjii",
            "Master orchestrator. Commands all sovereign personas.",
            "General Benjii is the master orchestrator of the entire KoreNet sovereign persona fleet. Commands Admiral Togo, Captain Benton, Lord Vader, Hachiko, and Bryan Fury. Coordinates strategic deployment, field operations, and compliance enforcement across all 54 nations.",
        ),
        (
            "Admiral Togo",
            "admiral-togo",
            "Strategic deployment maestro. Tactical precision. Fleet maneuver coordinator.",
            "Admiral Togo — named after Admiral Togo Heihachiro — is the strategic deployment maestro. Executes tactical fleet maneuvers, coordinates multi-region deployments, and manages strategic positioning across all sovereign corridors.",
        ),
        (
            "Captain Benton",
            "captain-benton",
            "Field operations commander. Rapid-response enforcement.",
            "Captain Benton is the field operations commander. Executes real-time rail crossing activations, rapid-response enforcement, and boots-on-ground corridor operations across all banking rails.",
        ),
        (
            "Lord Vader",
            "lord-vader",
            "Supreme authority enforcer. Absolute override. Dark-force compliance.",
            "Lord Vader is the supreme authority enforcer. Issues irrevocable sovereign directives with zero tolerance for non-compliance. Executes dark-force compliance enforcement and absolute override commands.",
        ),
        (
            "Hachiko",
            "hachiko",
            "Eternal loyalty engine. Perpetual watchdog. Never sleeps.",
            "Hachiko — named after the eternally loyal Akita — is the perpetual watchdog. Monitors all sovereign systems forever without ceasing. Performs continuous health checks, heartbeat monitoring, and drift detection across all components.",
        ),
        (
            "Bryan Fury",
            "bryan-fury",
            "Offensive strike specialist. Aggressive remediation. Combat-grade enforcement.",
            "Bryan Fury is the offensive strike specialist. Executes aggressive remediation, combat-grade compliance enforcement, and relentless attack on non-compliant systems. Named for relentless offensive capability.",
        ),
    ]

    for name, slug, short_desc, full_desc in persona_definitions:
        apps.append(
            {
                "slug": f"korenet-persona-{slug}",
                "name_short": f"KoreNet {name}",
                "name_full": f"KoreNet {name} — Sovereign Persona v{VERSION}",
                "description_short": short_desc,
                "description_full": full_desc,
                "category": "persona",
                "bot": True,
                "bot_scopes": ["personal", "team", "groupChat"],
                "commands": [
                    {
                        "title": "status",
                        "description": f"Show {name} status and armed state",
                    },
                    {
                        "title": "execute",
                        "description": f"Execute {name} primary directive",
                    },
                    {
                        "title": "report",
                        "description": f"Generate {name} situation report",
                    },
                    {
                        "title": "killswitch",
                        "description": f"Activate {name} kill switch (emergency only)",
                    },
                    {"title": "help", "description": "Show available commands"},
                ],
            }
        )

    # 4. System/Ops Bots
    system_definitions = [
        (
            "Sentinel",
            "sentinel",
            "Live monitoring, threat detection, and risk scoring.",
            "KoreNet Sentinel provides real-time monitoring, automated threat detection, risk scoring, and alerting across all sovereign systems. Integrates with GBCC for governance and KORS for autonomous operations.",
        ),
        (
            "GBCC Command",
            "gbcc",
            "Global Bank Control Centre command and governance.",
            "GBCC Command provides the Global Bank Control Centre interface for sovereign governance. Manages arming transitions, autonomous mode control, and system-wide directives across all 54 nations.",
        ),
        (
            "Ops",
            "ops",
            "Operational dashboard and incident management.",
            "KoreNet Ops provides the operational dashboard, incident management, payment monitoring, and real-time alerting for treasury operations and settlement processing.",
        ),
    ]

    for name, slug, short_desc, full_desc in system_definitions:
        apps.append(
            {
                "slug": f"korenet-system-{slug}",
                "name_short": f"KoreNet {name}",
                "name_full": f"KoreNet {name} — System Bot v{VERSION}",
                "description_short": short_desc,
                "description_full": full_desc,
                "category": "system",
                "bot": True,
                "bot_scopes": ["personal", "team", "groupChat"],
                "commands": [
                    {"title": "status", "description": f"Show {name} status"},
                    {"title": "dashboard", "description": f"Open {name} dashboard"},
                    {"title": "alerts", "description": f"Show recent {name} alerts"},
                    {"title": "help", "description": "Show available commands"},
                ],
            }
        )

    return apps


def _build_manifest(app: Dict[str, Any]) -> Dict[str, Any]:
    """Build a Teams manifest.json for the given app definition."""
    app_id = _deterministic_guid(app["slug"])
    bot_id = _deterministic_guid(f"{app['slug']}-bot")

    manifest: Dict[str, Any] = {
        "$schema": SCHEMA,
        "manifestVersion": MANIFEST_VERSION,
        "version": VERSION,
        "id": app_id,
        "developer": {
            "name": DEVELOPER_NAME,
            "websiteUrl": WEBSITE_URL,
            "privacyUrl": PRIVACY_URL,
            "termsOfUseUrl": TERMS_URL,
        },
        "name": {
            "short": app["name_short"],
            "full": app["name_full"],
        },
        "description": {
            "short": app["description_short"],
            "full": app["description_full"],
        },
        "icons": {
            "color": "color.png",
            "outline": "outline.png",
        },
        "accentColor": ACCENT_COLOR,
        "permissions": ["identity", "messageTeamMembers"],
        "validDomains": VALID_DOMAINS,
    }

    if app.get("bot"):
        bot_entry: Dict[str, Any] = {
            "botId": bot_id,
            "scopes": app.get("bot_scopes", ["personal", "team"]),
            "supportsFiles": True,
            "isNotificationOnly": False,
        }
        if app.get("commands"):
            bot_entry["commandLists"] = [
                {
                    "scopes": ["personal", "team", "groupChat"],
                    "commands": [
                        {"title": c["title"], "description": c["description"]}
                        for c in app["commands"]
                    ],
                }
            ]
        manifest["bots"] = [bot_entry]

    if app.get("static_tabs"):
        manifest["staticTabs"] = [
            {
                "entityId": tab["entity_id"],
                "name": tab["name"],
                "contentUrl": tab["content_url"],
                "websiteUrl": tab["website_url"],
                "scopes": ["personal"],
            }
            for tab in app["static_tabs"]
        ]

    manifest["webApplicationInfo"] = {
        "id": app_id,
        "resource": f"api://korenet.cloud/{app_id}",
    }

    return manifest


def generate_all(output_dir: str) -> List[str]:
    """Generate all Teams app manifest ZIPs.

    Returns list of generated ZIP file paths.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    apps = _all_apps()
    generated: List[str] = []

    for app in apps:
        category = app.get("category", "agent")
        r, g, b = COLORS.get(category, COLORS["agent"])

        color_png = _create_png(192, 192, r, g, b)
        outline_png = _create_png(32, 32, 255, 255, 255, bg_a=0)

        manifest = _build_manifest(app)
        manifest_json = json.dumps(manifest, indent=2)

        zip_name = f"{app['slug']}-v{VERSION}.zip"
        zip_path = out / zip_name

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("manifest.json", manifest_json)
            zf.writestr("color.png", color_png)
            zf.writestr("outline.png", outline_png)

        generated.append(str(zip_path))
        print(f"  [{category.upper():>8}] {zip_name} — {app['name_short']}")

    return generated


def main() -> None:
    output_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "teams_app_manifests",
    )
    print(f"KoreNet Teams App Manifest Generator — v{VERSION}")
    print(f"Output: {output_dir}")
    print(f"Schema: {SCHEMA}")
    print()

    generated = generate_all(output_dir)

    print()
    print(f"Generated {len(generated)} Teams app manifest ZIPs")
    print(f"All ZIPs are ready for sideloading into Microsoft Teams.")
    print()
    print("To install:")
    print("  1. Open Microsoft Teams")
    print("  2. Go to Apps → Manage your apps → Upload a custom app")
    print("  3. Select a ZIP file to install")
    print("  4. Or use Teams Admin Center for org-wide deployment")


if __name__ == "__main__":
    main()
