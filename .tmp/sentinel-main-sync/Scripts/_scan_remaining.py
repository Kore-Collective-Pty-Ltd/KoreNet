import re, pathlib

root = pathlib.Path(".")
# Only match patterns that appear in actual code, not strings or comments
# Strategy: check per-line, skip lines that start with # or are clearly string-only
patterns = [
    re.compile(r"(?:lick|LICK)\s*[_A-Z]*\s*=\s*os\.(?:environ|getenv)\b.*JWT_SECRET"),
    re.compile(r"KORE_LICK_HMAC_KEY.*JWT_SECRET|JWT_SECRET.*KORE_LICK_HMAC_KEY"),
    re.compile(r"kore-lick-hmac-default"),
    re.compile(r"kore-development-jwt-secret"),
]
STRING_LINE = re.compile(r'^\s*["\']|^\s*#|^\s*(?:logger|raise|raise\s+RuntimeError|print)\s*\(.*["\']')

found = []
for f in sorted(root.glob("*.py")):
    if "Scripts" in str(f): continue
    try:
        text = f.read_text(encoding="utf-8")
        lines = text.split("\n")
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            # Skip comments, pure string lines, error messages
            if stripped.startswith("#"): continue
            if stripped.startswith('"') or stripped.startswith("'"): continue
            for p in patterns:
                if p.search(line):
                    # Also skip if the match is inside a string value
                    # (simplified: skip if the KORE_LICK/JWT cross-reference is after a = and surrounded by quotes)
                    if "kore-lick-hmac-default" in line or "kore-development-jwt-secret" in line:
                        found.append((f.name, i, line.strip()[:100]))
                        break
                    # For the cross pattern, skip if it's in an error message string
                    match_text = line
                    if re.search(r'(?:raise|logger\.|print)\s*\(.*(?:KORE_LICK|JWT_SECRET)', match_text):
                        continue
                    # Skip if it's all inside a quoted string on that line
                    code_part = re.sub(r'["\']{1}[^"\']*["\']{1}', '""', line)
                    if p.search(code_part):
                        found.append((f.name, i, line.strip()[:100]))
                    break
    except: pass

found = list(dict.fromkeys(found))  # deduplicate
print(f"Remaining real issues: {len(found)}")
for fname, lineno, line in found[:30]:
    print(f"  {fname}:{lineno} {line}")
