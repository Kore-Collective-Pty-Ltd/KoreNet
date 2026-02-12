# Automated Breach File Quarantine Script
# Scans workspace for suspicious files and moves them to Quarantine
# Run this script regularly (e.g., via Task Scheduler)

import os
import shutil
import re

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

WORKSPACE = os.path.dirname(os.path.abspath(__file__))
QUARANTINE_DIR = os.path.join(WORKSPACE, "Quarantine")
if not os.path.exists(QUARANTINE_DIR):
    os.makedirs(QUARANTINE_DIR)

report = []

for root, dirs, files in os.walk(WORKSPACE):
    # Skip quarantine folder
    if QUARANTINE_DIR in root:
        continue
    for file in files:
        # Check filename
        if any(kw in file.lower() for kw in KEYWORDS):
            src = os.path.join(root, file)
            dst = os.path.join(QUARANTINE_DIR, file)
            shutil.move(src, dst)
            report.append(f"Quarantined by name: {file}")
            continue
        # Check file content (text files only)
        if file.endswith((".txt", ".md", ".json", ".csv", ".log")):
            try:
                with open(
                    os.path.join(root, file), "r", encoding="utf-8", errors="ignore"
                ) as f:
                    content = f.read(4096)
                    if any(re.search(kw, content, re.IGNORECASE) for kw in KEYWORDS):
                        src = os.path.join(root, file)
                        dst = os.path.join(QUARANTINE_DIR, file)
                        shutil.move(src, dst)
                        report.append(f"Quarantined by content: {file}")
            except Exception:
                pass

with open(
    os.path.join(QUARANTINE_DIR, "quarantine_report.txt"), "w", encoding="utf-8"
) as rep:
    rep.write("\n".join(report))

print(f"Quarantine complete. {len(report)} files moved.")
