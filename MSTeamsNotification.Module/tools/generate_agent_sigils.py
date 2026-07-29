"""
Generate sovereign heraldic *sigil* icons for every KoreNet fleet agent.

SAFETY / COMPLIANCE
-------------------
Agent code-names include third-party trademarked characters (e.g. "Lord Vader",
"King Kong", "Inspector Gadget", "Bryan Fury", "Bob the Builder", "Balto").
This generator DELIBERATELY produces abstract *symbolic heraldic emblems* keyed
to each agent's FUNCTIONAL MANDATE within the KoreNet stack. It never depicts,
imitates, or references any copyrighted character, likeness, or franchise.

Image backend: Azure OpenAI `gpt-image-1` deployment on the
<<<<<<< HEAD
`soraproject333-resource` Cognitive Services account (swedencentral).
Authentication uses `DefaultAzureCredential` and a short-lived bearer token;
account keys are never requested or written to disk.
=======
`soraproject333-resource` Cognitive Services account (resource-group `AI`,
swedencentral). The account key is fetched at runtime via the Azure CLI, so the
caller must be `az login`-authenticated. No secrets are written to disk.
>>>>>>> origin/main

Outputs, per agent, into MSTeamsNotification.Module/TeamsAgentManifests/<slug>/:
    color.png    192x192  (Teams full-colour icon)
    outline.png   32x32   (Teams monochrome outline icon, transparent)
A 1024x1024 master is cached under _sigil_masters/<slug>.png for re-derivation.

Usage:
    python generate_agent_sigils.py                # all agents lacking real art
    python generate_agent_sigils.py the-oracle     # one or more explicit slugs
    python generate_agent_sigils.py --all --force  # regenerate everyone
    python generate_agent_sigils.py --list         # print plan, generate nothing
"""

from __future__ import annotations

import base64
import json
import os
import pathlib
<<<<<<< HEAD
=======
import subprocess
>>>>>>> origin/main
import sys
import time
import urllib.error
import urllib.request

from PIL import Image, ImageOps  # type: ignore

ROOT = pathlib.Path(__file__).resolve().parent.parent  # MSTeamsNotification.Module
MANIFEST_DIR = ROOT / "TeamsAgentManifests"
MASTER_DIR = MANIFEST_DIR / "_sigil_masters"

<<<<<<< HEAD
=======
AZURE_RG = os.environ.get("AZURE_IMAGEGEN_RG", "AI")
>>>>>>> origin/main
AZURE_ACCOUNT = os.environ.get("AZURE_IMAGEGEN_ACCOUNT", "soraproject333-resource")
ENDPOINT = os.environ.get(
    "AZURE_IMAGEGEN_ENDPOINT",
    f"https://{AZURE_ACCOUNT}.cognitiveservices.azure.com",
)
DEPLOYMENT = os.environ.get("AZURE_IMAGEGEN_DEPLOYMENT", "gpt-image-1")
API_VERSION = os.environ.get("AZURE_IMAGEGEN_API_VERSION", "2025-04-01-preview")
QUALITY = os.environ.get("AZURE_IMAGEGEN_QUALITY", "high")
<<<<<<< HEAD
COGNITIVE_SERVICES_SCOPE = "https://cognitiveservices.azure.com/.default"
=======
>>>>>>> origin/main

# Agents that already have bespoke hero art -- skip unless --force.
HAS_REAL_ART = {
    "hummingbird",
    "koremesh",
    "sentinel",
    "quantum-satellite-mesh",
    "hardkore-team",
    "frontliners",
}

# House style shared by every sigil. Explicitly forbids text and any character.
STYLE = (
    "A sovereign institutional emblem in the style of engraved heraldry and "
    "central-bank seal-craft. Centered symmetrical sigil on a deep midnight-navy "
    "(#0A1428) background with fine antique-gold (#C9A227) metallic linework, "
    "subtle guilloche engraving texture, soft inner glow, minimalist and "
    "ceremonial. Flat app-icon composition, high contrast, crisp vector feel. "
    "Absolutely NO text, NO letters, NO numerals, NO words, NO signatures. "
    "NO depiction of any real or fictional person, character, mascot, or "
    "trademarked figure -- purely abstract symbolic motif."
)

# Per-agent symbolic motif keyed to functional mandate (NOT the code-name persona).
MOTIFS: dict[str, str] = {
    "admiral-togo": "a naval command compass rose fused with crossed signal flags, radiating fleet-coordination rays",
    "ananzi": "an intricate geometric web/lattice of interconnected nodes, weaving many threads into one center",
    "anna": "a calm concentric assistant beacon, an open circle with a gentle guiding arrow inward",
    "autonomous-operator": "an autonomous gear-and-circuit hand orchestrating interlocking cogs, self-driving control loop",
    "benjii-prime": "a sovereign crowned keystone atop a control-plane pyramid of interlocking hexagons",
    "bob-the-builder": "an abstract builder's set-square and trowel forming a rising scaffold lattice",
    "bryan-fury": "a contained lightning bolt within a reinforced hexagonal shield, controlled high-energy",
    "bunny": "a swift crescent leap motion-arc with light footfall dots, agility and speed",
    "captain-balto": "a guiding polar star over a resilient sled-trail path through a mountain pass",
    "captain-benton": "a steadfast anchor crossed with a signal lantern, steady watch-command",
    "chain-index-agent": "a linked chain forming an indexed ledger spine with ordered ledger rungs",
    "copilot-prime": "twin ascending wings framing a central engineering star, principal co-pilot emblem",
    "corridor-agent": "two parallel routing rails converging through a gateway arch, a payment corridor",
    "emperor-satoshi": "an imperial sovereign crown over a settlement ledger orb, supreme settlement authority",
    "eternal-dragon-kingdom": "a coiled abstract serpentine guardian ring encircling a fortified citadel keep",
    "hydration-agent": "a droplet cascade replenishing a tiered reservoir, data hydration flow",
    "inspector-gadget": "a precision magnifier lens over a circuit trace, investigative inspection tool",
    "invisible-force": "an unseen radial field of force lines bending around a hidden central node",
    "invisible-hand": "an abstract guiding hand of light gently steering orbiting market spheres",
    "king-kong": "a colossal fortified fist-column guarding a summit tower, immense protective strength",
    "kore-ops-01": "an operations control dial with orbiting status pips and a steady heartbeat line",
    "koredoctor": "a caduceus-inspired healing staff formed from a system-diagnostics pulse waveform",
    "korehq": "a central headquarters citadel with radiating command spokes to the fleet",
    "korenet-fleet": "a formation of many small craft arranged in a coordinated arrowhead constellation",
    "krypto": "a locked cryptographic vault-key forming a shielded padlock of interwoven keys",
    "lex": "balanced scales of law fused with a governance gavel and a rule-book seal",
    "liquidity-agent": "flowing liquid streams pooling into a balanced reservoir basin, liquidity flow",
    "liquidity-oracle-agent": "an all-seeing oracle eye above rippling liquidity pools, predictive liquidity sight",
    "livinci": "a Vitruvian-style geometric proportion circle-and-square of pure design harmony",
    "livinci-codex": "an open engineering codex unfolding golden-ratio schematic spirals",
    "lord-vader": "a dark sovereign command helm-crest abstracted into a shielded authority sigil",
    "mass": "a dense cluster of many aligned agent dots forming a single powerful phalanx block",
    "morrison": "a steady lighthouse beam sweeping over an ordered grid of watch-posts",
    "orchestrator": "a conductor's radiant baton at the center of concentric orchestrated service rings",
    "settlement-reconciliation-agent": "two mirrored ledgers meeting at a balanced equals-bar checkmark seal",
    "sniff-sniff": "a tracking scent-trail of dotted waypoints leading a magnifier to a flagged anomaly",
    "sovereign-cloud": "a fortified sovereign cloud vault ringed by a protective national perimeter",
    "the-commander": "a five-point command star over crossed batons within a laurel authority ring",
    "the-dominatrix": "a commanding control-whip curl abstracted into a disciplined governance spiral",
    "the-jurist": "an ornate legal seal of scales beneath a pillared justice arch",
    "the-oracle": "a radiant all-seeing eye within a predictive constellation of data stars",
    "the-scribe": "a golden quill inscribing a flowing ledger scroll of records",
    "the-tart": "a refined layered emblem of interlocking petals around a polished central gem",
    "tokoloshe": "a small cunning guardian sprite abstracted into a mischievous warding rune",
    "topology-agent": "a network topology graph of nodes and edges mapping an interconnected mesh",
    "liquidity": "flowing balanced liquidity streams into a central reservoir",
}


def slug_prompt(slug: str) -> str:
    motif = MOTIFS.get(slug)
    if motif is None:
        # Deterministic sovereign fallback for any unmapped slug.
        motif = "a balanced sovereign keystone within a protective interlocking ring, a guardian service emblem"
    return f"{STYLE} The central motif is {motif}."


<<<<<<< HEAD
def _default_credential():
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential()


def _get_access_token() -> str:
    credential = _default_credential()
    return credential.get_token(COGNITIVE_SERVICES_SCOPE).token


def _generate_master(prompt: str, out_path: pathlib.Path) -> bool:
    access_token = _get_access_token()
=======
def _get_key() -> str:
    key = os.environ.get("AZURE_IMAGEGEN_KEY")
    if key:
        return key
    import shutil
    az = shutil.which("az") or shutil.which("az.cmd") or "az"
    out = subprocess.run(
        [
            az, "cognitiveservices", "account", "keys", "list",
            "--resource-group", AZURE_RG, "--name", AZURE_ACCOUNT,
            "--query", "key1", "-o", "tsv",
        ],
        capture_output=True, text=True, check=True, shell=(os.name == "nt"),
    )
    return out.stdout.strip()


def _generate_master(key: str, prompt: str, out_path: pathlib.Path) -> bool:
>>>>>>> origin/main
    url = f"{ENDPOINT}/openai/deployments/{DEPLOYMENT}/images/generations?api-version={API_VERSION}"
    body = json.dumps(
        {
            "prompt": prompt,
            "n": 1,
            "size": "1024x1024",
            "quality": QUALITY,
            "output_format": "png",
        }
    ).encode()
    req = urllib.request.Request(
<<<<<<< HEAD
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
=======
        url, data=body,
        headers={"api-key": key, "Content-Type": "application/json"},
>>>>>>> origin/main
    )
    t0 = time.time()
    try:
        resp = urllib.request.urlopen(req, timeout=240)
        data = json.loads(resp.read())
        first = data["data"][0]
        if "b64_json" in first:
            out_path.write_bytes(base64.b64decode(first["b64_json"]))
        elif "url" in first:
            urllib.request.urlretrieve(first["url"], out_path)
        else:
            print(f"  ! {out_path.name}: no image in response", file=sys.stderr)
            return False
<<<<<<< HEAD
        print(
            f"  master {out_path.name}: {out_path.stat().st_size:>8} B in {time.time()-t0:4.1f}s"
        )
        return True
    except urllib.error.HTTPError as e:
        print(
            f"  x {out_path.name}: HTTP {e.code} - {e.read().decode()[:400]}",
            file=sys.stderr,
        )
=======
        print(f"  master {out_path.name}: {out_path.stat().st_size:>8} B in {time.time()-t0:4.1f}s")
        return True
    except urllib.error.HTTPError as e:
        print(f"  x {out_path.name}: HTTP {e.code} - {e.read().decode()[:400]}", file=sys.stderr)
>>>>>>> origin/main
    except Exception as e:  # pragma: no cover
        print(f"  x {out_path.name}: {type(e).__name__} - {e}", file=sys.stderr)
    return False


def _derive_icons(master: pathlib.Path, dest_dir: pathlib.Path) -> None:
    img = Image.open(master).convert("RGBA")
    # color.png -- 192x192 full colour
    color = img.resize((192, 192), Image.LANCZOS)
    color.save(dest_dir / "color.png", "PNG")
    # outline.png -- 32x32 monochrome white glyph on transparent, per Teams spec
    gray = img.convert("L").resize((32, 32), Image.LANCZOS)
    # threshold to a clean white-on-transparent silhouette
    mask = gray.point(lambda p: 255 if p > 60 else 0)
    white = Image.new("RGBA", (32, 32), (255, 255, 255, 0))
    white.putalpha(mask)
    # paint the visible pixels solid white
    solid = Image.new("RGBA", (32, 32), (255, 255, 255, 255))
    out = Image.composite(solid, Image.new("RGBA", (32, 32), (0, 0, 0, 0)), mask)
    out.save(dest_dir / "outline.png", "PNG")


def all_slugs() -> list[str]:
    return sorted(
<<<<<<< HEAD
        d.name
        for d in MANIFEST_DIR.iterdir()
=======
        d.name for d in MANIFEST_DIR.iterdir()
>>>>>>> origin/main
        if d.is_dir() and not d.name.startswith("_") and d.name != "production_zips"
    )


def main(argv: list[str]) -> int:
    force = "--force" in argv
    do_list = "--list" in argv
    argv = [a for a in argv if a not in ("--force", "--all", "--list")]

    slugs = all_slugs()
    targets = argv if argv else [s for s in slugs if force or s not in HAS_REAL_ART]
    unknown = [s for s in targets if s not in slugs]
    if unknown:
        print(f"Unknown slug(s): {unknown}\nValid: {slugs}", file=sys.stderr)
        return 2

    print(f"Endpoint: {ENDPOINT}  deployment: {DEPLOYMENT}  quality: {QUALITY}")
    print(f"Planned targets ({len(targets)}): {', '.join(targets)}")
    if do_list:
        return 0

    MASTER_DIR.mkdir(parents=True, exist_ok=True)
<<<<<<< HEAD
=======
    key = _get_key()
>>>>>>> origin/main
    ok = 0
    for slug in targets:
        dest = MANIFEST_DIR / slug
        if not dest.is_dir():
            print(f"  ! {slug}: no manifest dir - skip", file=sys.stderr)
            continue
        master = MASTER_DIR / f"{slug}.png"
        if master.exists() and not force:
            print(f"  . {slug}: master cached - re-derive icons only")
<<<<<<< HEAD
        elif not _generate_master(slug_prompt(slug), master):
=======
        elif not _generate_master(key, slug_prompt(slug), master):
>>>>>>> origin/main
            continue
        _derive_icons(master, dest)
        print(f"  OK {slug}: color.png + outline.png written")
        ok += 1
    print(f"Done. {ok}/{len(targets)} agents updated.")
    return 0 if ok == len(targets) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
