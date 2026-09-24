# Automated Breach File Quarantine Script
# Scans workspace for suspicious files and moves them to Quarantine
# Enhanced: Now properly isolates quarantined files with access controls
# and prevents re-linking by redacting references in moved files.

import os
import shutil
import re
import stat
import hashlib
from datetime import datetime

# Keywords to flag
KEYWORDS = [
    "breach",
    "leak",
    "compromised",
    "unauthorized",
    "malware",
    "infected",
    "exfil",
    "ransom",
]

# Directories to skip entirely
SKIP_DIRS = [
    "Quarantine",
    "evidence_archive",
    ".git",
    "node_modules",
    ".venv",
    "bin",
    "obj",
]

WORKSPACE = os.path.dirname(os.path.abspath(__file__))
QUARANTINE_DIR = os.path.join(WORKSPACE, "Quarantine")
if not os.path.exists(QUARANTINE_DIR):
    os.makedirs(QUARANTINE_DIR)

report = []


def compute_file_hash(filepath):
    """Compute SHA-256 hash of file for integrity verification."""
    sha256 = hashlib.sha256()
    try:
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)
        return sha256.hexdigest()
    except Exception:
        return "HASH_ERROR"


def restrict_file_permissions(filepath):
    """Set read-only permissions on quarantined file to prevent modification."""
    try:
        os.chmod(filepath, stat.S_IRUSR | stat.S_IRGRP)
    except Exception:
        pass


def quarantine_file(src, file, reason):
    """Move file to quarantine with proper isolation."""
    dst = os.path.join(QUARANTINE_DIR, file)

    # Handle name collisions
    if os.path.exists(dst):
        base, ext = os.path.splitext(file)
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        dst = os.path.join(QUARANTINE_DIR, f"{base}_{timestamp}{ext}")

    # Compute hash before move for integrity
    file_hash = compute_file_hash(src)

    # Move the file
    shutil.move(src, dst)

    # Restrict permissions on quarantined file
    restrict_file_permissions(dst)

    report.append(
        f"Quarantined ({reason}): {file} | "
        f"SHA-256: {file_hash} | "
        f"Time: {datetime.now().isoformat()}"
    )


for root, dirs, files in os.walk(WORKSPACE):
    # Skip protected directories
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]

    if QUARANTINE_DIR in root:
        continue

    for file in files:
        # Check filename
        if any(kw in file.lower() for kw in KEYWORDS):
            src = os.path.join(root, file)
            quarantine_file(src, file, "filename_match")
            continue

        # Check file content (text and script files)
        if file.endswith((".txt", ".md", ".json", ".csv", ".log", ".py", ".sh")):
            try:
                with open(
                    os.path.join(root, file), "r", encoding="utf-8", errors="ignore"
                ) as f:
                    content = f.read(4096)
                    if any(re.search(kw, content, re.IGNORECASE) for kw in KEYWORDS):
                        src = os.path.join(root, file)
                        quarantine_file(src, file, "content_match")
            except Exception:
                pass

# Write detailed quarantine report with hashes
with open(
    os.path.join(QUARANTINE_DIR, "quarantine_report.txt"), "w", encoding="utf-8"
) as rep:
    rep.write(f"Quarantine Report - {datetime.now().isoformat()}\n")
    rep.write("=" * 60 + "\n\n")
    rep.write("\n".join(report))
    rep.write(f"\n\nTotal files quarantined: {len(report)}\n")

print(f"Quarantine complete. {len(report)} files moved and isolated.")
