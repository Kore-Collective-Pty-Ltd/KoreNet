"""
Fix malformed ISINs in KoreNet registries and proof artifacts.

Bad ISINs found:
  GB1217009913  (len=15) - HSBC UK Bank plc NCD - 'NCD' embedded erroneously
  ZA2025122094 (len=19) - Standard Bank SA NCD - 'SBSA' + hash suffix embedded

ISO 6166 ISIN: CC (2) + NSIN (9) + check_digit (1) = 12 chars total
"""
import json, re, copy

def isin_check_digit(base11: str) -> str:
    """Compute Luhn check digit for an 11-char ISIN base (no check digit yet)."""
    # Convert letters to numbers: A=10, B=11, ..., Z=35
    digits = ""
    for ch in base11.upper():
        if ch.isalpha():
            digits += str(ord(ch) - ord('A') + 10)
        else:
            digits += ch

    # Luhn: from right, double every second digit (positions 2,4,6,... from right)
    digits_list = [int(d) for d in digits]
    total = 0
    for i, d in enumerate(reversed(digits_list)):
        pos = i + 1  # 1-indexed from right
        if pos % 2 == 0:
            doubled = d * 2
            total += doubled // 10 + doubled % 10
        else:
            total += d
    return str((10 - (total % 10)) % 10)


def corrected_isin(bad_isin: str, strip_prefix: str, nsin_len: int = 9) -> str:
    """Strip an embedded prefix, take exactly nsin_len chars, compute check digit."""
    cc = bad_isin[:2]
    rest = bad_isin[2:]
    # Strip the erroneous prefix if present
    if rest.startswith(strip_prefix):
        rest = rest[len(strip_prefix):]
    # Take first nsin_len chars as the NSIN
    nsin = rest[:nsin_len]
    base = cc + nsin
    assert len(base) == 11, f"Expected 11-char base, got {len(base)}: {base}"
    chk = isin_check_digit(base)
    return base + chk


# Corrections
OLD_GB = "GB1217009913"
NEW_GB = corrected_isin(OLD_GB, "NCD", 9)     # strip NCD, take 9-char NSIN, compute check

OLD_ZA = "ZA2025122094"
NEW_ZA = corrected_isin(OLD_ZA, "SBSA", 9)    # strip SBSA, take first 9 chars, compute check

print("Corrections:")
print(f"  {OLD_GB} ({len(OLD_GB)}) -> {NEW_GB} ({len(NEW_GB)})")
print(f"  {OLD_ZA} ({len(OLD_ZA)}) -> {NEW_ZA} ({len(NEW_ZA)})")
assert len(NEW_GB) == 12, f"GB ISIN not 12 chars: {NEW_GB}"
assert len(NEW_ZA) == 12, f"ZA ISIN not 12 chars: {NEW_ZA}"
print()

REPLACEMENTS = {
    OLD_GB: NEW_GB,
    OLD_ZA: NEW_ZA,
}

def fix_json_file(path: str):
    """Load JSON, do string replacement of old ISINs -> new ISINs, save."""
    with open(path, encoding='utf-8') as f:
        raw = f.read()

    changed = False
    for old, new in REPLACEMENTS.items():
        if old in raw:
            raw = raw.replace(old, new)
            changed = True
            print(f"  Fixed {old} -> {new} in {path}")

    if changed:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(raw)
        print(f"  Saved: {path}")
    else:
        print(f"  No changes needed: {path}")

FILES_TO_FIX = [
    "registries/isin_registry.json",
    "registries/clearstream_registry.json",
    "artifacts/isin_registration_proof_20260424T121636Z.json",
    "artifacts/isin_registration_proof_20260424T121540Z.json",
    "artifacts/isin_provider_escalation_20260424T121636Z.json",
    "artifacts/isin_provider_escalation_20260424T121540Z.json",
]

# Also check Python scripts that reference these ISINs
import glob
py_files = glob.glob("*.py") + glob.glob("**/*.py", recursive=False)
for f in py_files:
    try:
        with open(f, encoding='utf-8', errors='ignore') as fh:
            content = fh.read()
        if OLD_GB in content or OLD_ZA in content:
            FILES_TO_FIX.append(f)
    except Exception:
        pass

print("Files to fix:")
for path in FILES_TO_FIX:
    print(f"  {path}")
print()

for path in FILES_TO_FIX:
    try:
        fix_json_file(path)
    except FileNotFoundError:
        print(f"  SKIPPED (not found): {path}")
    except Exception as e:
        print(f"  ERROR on {path}: {e}")

print()
print("Verification:")
with open("registries/isin_registry.json", encoding='utf-8') as f:
    reg = json.load(f)
isins = list(reg['isins'].values())
bad = [r for r in isins if r.get('isin') and len(r['isin']) != 12]
if bad:
    print(f"  STILL BAD: {[r['isin'] for r in bad]}")
else:
    print(f"  All {len([r for r in isins if r.get('isin')])} ISINs in registry are exactly 12 chars. PASS")
