"""
Batch LICK key shim migration — patches all execute_*.py files
that still have 'def fetch_lick_hmac_key_from_azure' without the shim.

Replacement pattern: replace the entire function body with a 1-line delegate to kore_lick_key_shim.
Also patches get_lick_key_bytes() hardcoded fallback returns.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# The replacement function body (2-liner)
SHIM_DELEGATE = (
    "def fetch_lick_hmac_key_from_azure() -> Optional[bytes]:\n"
    "    \"\"\"Fail-closed LICK key retrieval — delegates to sovereign shim. No hardcoded fallback.\"\"\"\n"
    "    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _sovereign\n"
    "    return _sovereign()\n"
)

# Pattern: match the entire def fetch_lick_hmac_key_from_azure function block
# Handles both class methods (4-space indent) and module-level functions (no indent)
FUNC_PATTERN = re.compile(
    r"^(def fetch_lick_hmac_key_from_azure\(self\)|def fetch_lick_hmac_key_from_azure\(\))[^\n]*\n"
    r"(    .+\n|\n)*",
    re.MULTILINE,
)

# Alternate: match only if there's a hardcoded fallback key return inside
HARDCODED_LICK_RETURN = re.compile(
    r'return b"kore-lick-hmac-secret-key[^"]*"'
)

# get_lick_key_bytes fallback return pattern
LICK_BYTES_FALLBACK = re.compile(
    r'return \(secret or "fallback-key"\)\.encode\("utf-8"\)'
)

patched = []
errors = []

for filepath in sorted(ROOT.glob("execute_*.py")):
    try:
        src = filepath.read_text(encoding="utf-8", errors="replace")
        if "kore_lick_key_shim" in src:
            continue  # already migrated
        if "def fetch_lick_hmac_key_from_azure" not in src:
            continue

        original = src

        # Strategy: find the function, replace up to the next top-level def/class or EOF
        # Use a line-by-line approach for reliability
        lines = src.splitlines(keepends=True)
        new_lines = []
        i = 0
        replaced_func = False
        while i < len(lines):
            line = lines[i]
            # Detect the function definition (top-level, 0 indent)
            if re.match(r"^def fetch_lick_hmac_key_from_azure\(", line):
                # Emit the replacement
                new_lines.append("def fetch_lick_hmac_key_from_azure() -> \"Optional[bytes]\":\n")
                new_lines.append("    \"\"\"Fail-closed \u2014 delegates to sovereign kore_lick_key_shim. No fallback.\"\"\"\n")
                new_lines.append("    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _shim\n")
                new_lines.append("    return _shim()\n")
                replaced_func = True
                i += 1
                # Skip original body (all lines with indent > 0, or blank lines within function)
                while i < len(lines):
                    l = lines[i]
                    if l.strip() == "":
                        i += 1
                        # Check next non-blank line
                        j = i
                        while j < len(lines) and lines[j].strip() == "":
                            j += 1
                        if j < len(lines) and (lines[j].startswith("    ") or lines[j].startswith("\t")):
                            # Still inside function body — skip blanks
                            continue
                        else:
                            # Function ended
                            break
                    elif l.startswith("    ") or l.startswith("\t"):
                        i += 1  # skip body line
                    else:
                        break  # next top-level def/class/statement
                new_lines.append("\n")
            elif re.match(r"^    def fetch_lick_hmac_key_from_azure\(", line):
                # Class method variant
                new_lines.append("    def fetch_lick_hmac_key_from_azure(self) -> \"Optional[bytes]\":\n")
                new_lines.append("        \"\"\"Fail-closed \u2014 delegates to sovereign kore_lick_key_shim.\"\"\"\n")
                new_lines.append("        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _shim\n")
                new_lines.append("        return _shim()\n")
                replaced_func = True
                i += 1
                while i < len(lines):
                    l = lines[i]
                    if l.strip() == "":
                        i += 1
                        j = i
                        while j < len(lines) and lines[j].strip() == "":
                            j += 1
                        if j < len(lines) and lines[j].startswith("        "):
                            continue
                        else:
                            break
                    elif l.startswith("        "):
                        i += 1
                    else:
                        break
                new_lines.append("\n")
            else:
                new_lines.append(line)
                i += 1

        new_src = "".join(new_lines)

        # Also fix any stray hardcoded LICK key returns that slipped through
        new_src = HARDCODED_LICK_RETURN.sub(
            'raise RuntimeError("[SOVEREIGN] Hardcoded LICK key return blocked. Use fetch_lick_hmac_key_from_azure().")',
            new_src,
        )
        # Fix get_lick_key_bytes fallback
        new_src = LICK_BYTES_FALLBACK.sub(
            'raise RuntimeError("[SOVEREIGN] get_lick_key_bytes: empty secret. Fail-closed.")',
            new_src,
        )

        if new_src != original:
            filepath.write_text(new_src, encoding="utf-8")
            patched.append(filepath.name)
        else:
            errors.append(f"NO_CHANGE: {filepath.name}")
    except Exception as e:
        errors.append(f"ERROR {filepath.name}: {e}")

print(f"\n=== LICK KEY SHIM MIGRATION ===")
print(f"Patched: {len(patched)}")
for p in patched:
    print(f"  OK: {p}")
if errors:
    print(f"Issues: {len(errors)}")
    for e in errors:
        print(f"  {e}")
