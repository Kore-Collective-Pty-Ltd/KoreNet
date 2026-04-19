"""
Generate per-module sovereign hero rasters via Azure OpenAI gpt-image-1.

Inputs:
    Azure Cognitive Services resource `soraproject333-resource` in
    resource-group `AI`, swedencentral region, with a `gpt-image-1`
    deployment.

Outputs:
    docs/whitepapers/assets/heroes/<slug>.png  (1024x1024)

Usage:
    python3 docs/whitepapers/build/generate_heroes.py
    python3 docs/whitepapers/build/generate_heroes.py <slug> [<slug> ...]
    python3 docs/whitepapers/build/generate_heroes.py --all

Safe to re-run: existing files are skipped unless --force is passed.

The Azure resource key is obtained at runtime via `az cognitiveservices
account keys list`, so this script must be run with `az login` credentials
authorised against the `koresa-portal` (or equivalent) subscription.
"""

from __future__ import annotations

import base64
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hero_prompts import all_prompts  # type: ignore  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
HERO_DIR = ROOT / "assets" / "heroes"
HERO_DIR.mkdir(parents=True, exist_ok=True)

AZURE_RG = os.environ.get("AZURE_IMAGEGEN_RG", "AI")
AZURE_ACCOUNT = os.environ.get("AZURE_IMAGEGEN_ACCOUNT", "soraproject333-resource")
ENDPOINT = os.environ.get(
    "AZURE_IMAGEGEN_ENDPOINT",
    f"https://{AZURE_ACCOUNT}.cognitiveservices.azure.com",
)
DEPLOYMENT = os.environ.get("AZURE_IMAGEGEN_DEPLOYMENT", "gpt-image-1")
API_VERSION = os.environ.get("AZURE_IMAGEGEN_API_VERSION", "2025-04-01-preview")
# quality: high | medium | low (Azure variant)
QUALITY = os.environ.get("AZURE_IMAGEGEN_QUALITY", "high")


def _get_key() -> str:
    key = os.environ.get("AZURE_IMAGEGEN_KEY")
    if key:
        return key
    out = subprocess.run(
        [
            "az",
            "cognitiveservices",
            "account",
            "keys",
            "list",
            "--resource-group",
            AZURE_RG,
            "--name",
            AZURE_ACCOUNT,
            "--query",
            "key1",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


def _generate_one(key: str, prompt: str, out_path: pathlib.Path) -> bool:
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
        url,
        data=body,
        headers={"api-key": key, "Content-Type": "application/json"},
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
        dt = time.time() - t0
        print(f"  ✓ {out_path.name}: {out_path.stat().st_size:>8} B in {dt:4.1f}s")
        return True
    except urllib.error.HTTPError as e:
        body_text = e.read().decode()[:600]
        print(f"  ✗ {out_path.name}: HTTP {e.code} — {body_text}", file=sys.stderr)
    except Exception as e:  # pragma: no cover - best-effort fallback
        print(f"  ✗ {out_path.name}: {type(e).__name__} — {e}", file=sys.stderr)
    return False


def main(argv: list[str]) -> int:
    force = "--force" in argv
    argv = [a for a in argv if a != "--force"]
    only_all = (not argv) or (argv == ["--all"])

    prompts = all_prompts()
    targets = list(prompts.keys()) if only_all else [a for a in argv if a in prompts]
    if not only_all and not targets:
        print(f"Unknown slug(s). Valid: {sorted(prompts.keys())}", file=sys.stderr)
        return 2

    key = _get_key()
    print(f"Endpoint: {ENDPOINT}  deployment: {DEPLOYMENT}  quality: {QUALITY}")
    print(f"Targets: {len(targets)}")
    ok = 0
    for slug in targets:
        out_path = HERO_DIR / f"{slug}.png"
        if out_path.exists() and not force:
            print(f"  ∙ {slug}: exists ({out_path.stat().st_size} B) — skip")
            ok += 1
            continue
        if _generate_one(key, prompts[slug], out_path):
            ok += 1
    print(f"Done. {ok}/{len(targets)} assets generated.")
    return 0 if ok == len(targets) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
