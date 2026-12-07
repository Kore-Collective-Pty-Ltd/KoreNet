"""Stage the ChatGPT plugin package into ./plugin for the edge image.

Run from the repo root before `docker build services/mcp-entra-edge`:
    python services/mcp-entra-edge/stage_plugin.py
The /plugin/ route serves this staged copy plus a flat zip of it.
"""

import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "integrations" / "chatgpt" / "korenet-sovereign-intelligence"
DEST = Path(__file__).resolve().parent / "plugin"

shutil.rmtree(DEST, ignore_errors=True)
shutil.copytree(SRC, DEST)
with zipfile.ZipFile(
    DEST / "korenet-sovereign-intelligence.zip", "w", zipfile.ZIP_DEFLATED
) as z:
    for f in sorted(SRC.rglob("*")):
        if f.is_file():
            z.write(f, f.relative_to(SRC).as_posix())
print(f"staged {SRC.relative_to(ROOT)} -> {DEST.relative_to(ROOT)}")
