"""
Batch migration: fix lick_key = os.getenv("JWT_SECRET", ...) confusion
-----------------------------------------------------------------------
Replaces all instances of using JWT_SECRET as the LICK signing key
with the fail-closed sovereign shim.

Pattern replaced (2-line block):
    lick_key = os.getenv("JWT_SECRET", "")
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")

Replaced with:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")

Additionally fixes:
    lick_key.encode()  ->  lick_key   (since shim already returns bytes)

Run from repo root: python Scripts/_fix_jwt_lick_confusion.py
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent

PATTERN_A = re.compile(
    r'lick_key = os\.getenv\("JWT_SECRET",\s*""\)\s*\n'
    r'(\s*)if not lick_key:\s*\n'
    r'\s*lick_key = os\.getenv\("KORE_LICK_HMAC_KEY",\s*""\)'
)

REPLACEMENT_A = (
    'from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim\n'
    '    lick_key = _lick_shim()\n'
    '    if not lick_key:\n'
    '        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")'
)

PATTERN_B = re.compile(r'([ \t]*)lick_key = os\.(?:getenv\("JWT_SECRET"(?:,\s*"")?\)|environ\["JWT_SECRET"\])\s*(?:#[^\n]*)?\n')

# Module-level LICK_HMAC_KEY/JWT_SECRET patterns using os.environ["JWT_SECRET"]
PATTERN_C = re.compile(
    r'([ \t]*)JWT_SECRET = os\.environ\["JWT_SECRET"\]\s*\n'
    r'([ \t]*)LICK_HMAC_KEY = os\.getenv\("KORE_LICK_HMAC_KEY",[^\n]*\)\s*(?:or[^\n]*)?\n'
    r'(?:([ \t]*)if not LICK_HMAC_KEY:[^\n]*\n'
    r'([ \t]*)pass[^\n]*\n)?'
)

PATTERN_D = re.compile(
    r'([ \t]*)LICK_HMAC_KEY = os\.getenv\("KORE_LICK_HMAC_KEY", os\.environ\["JWT_SECRET"\]\)[^\n]*\n'
)

# Pattern E: Any var = os.getenv("KORE_LICK_HMAC_KEY", os.environ["JWT_SECRET"]) pattern
# with optional continuation like: if not var: var = os.environ["JWT_SECRET"] or pass
PATTERN_E = re.compile(
    r'([ \t]*)((?:LICK_HMAC_KEY|LICK_SECRET|LICK_HMAC_SECRET|KORE_LICK_HMAC_KEY|lick_secret|lick_hmac_key))\s*=\s*'
    r'os\.getenv\(["\']KORE_LICK_HMAC_KEY["\'],\s*os\.environ\[["\']JWT_SECRET["\']\]\)\s*(?:or\s*os\.getenv\([^)]+\))?\s*\n'
    r'(?:[ \t]*if\s+not\s+\2\s*:\s*\n'
    r'(?:[ \t]+\2\s*=\s*os\.environ\[["\']JWT_SECRET["\']\]\s*\n|[ \t]+pass[^\n]*\n))?'
)

# Pattern F: standalone LICK_HMAC_SECRET = os.environ["JWT_SECRET"]
PATTERN_F = re.compile(
    r'([ \t]*)(LICK_HMAC_SECRET|LICK_HMAC_KEY|LICK_SECRET)\s*=\s*os\.environ\[["\']JWT_SECRET["\']\]\s*\n'
)

PATTERN_ENCODE = re.compile(r'\blick_key\.encode\(\)')
REPLACEMENT_ENCODE = 'lick_key'

# Pattern G: expression-level - replace os.getenv("KORE_LICK_HMAC_KEY", os.environ["JWT_SECRET"]) anywhere
# (multiline: the value spans multiple lines)
PATTERN_G_MULTI = re.compile(
    r'os\.getenv\(\s*\n?\s*"KORE_LICK_HMAC_KEY",\s*os\.environ\["JWT_SECRET"\]\s*\)\s*(?:or\s*os\.getenv\([^)]+\))?'
)
PATTERN_G_SINGLE = re.compile(
    r'os\.getenv\("KORE_LICK_HMAC_KEY",\s*os\.environ\["JWT_SECRET"\]\)\s*(?:or\s*os\.getenv\([^)]+\))?'
)
REPLACEMENT_G = '__import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()'

# Pattern H: LICK_HMAC_SECRET/lick_key = os.environ["JWT_SECRET"] standalone (fallback lines)
PATTERN_H = re.compile(
    r'([ \t]*)\b(lick_key|lick_secret|lick_hmac_key|LICK_HMAC_KEY|LICK_HMAC_SECRET|LICK_SECRET)\b\s*=\s*os\.environ\["JWT_SECRET"\]\s*\n'
)

def fix_file(path: Path) -> bool:
    original = path.read_text(encoding='utf-8')
    text = original

    # Skip if already fully migrated (no JWT_SECRET LICK usage remaining)
    jwt_as_lick = (
        'lick_key = os.getenv("JWT_SECRET"' in text
        or 'lick_key = os.environ["JWT_SECRET"]' in text
        or ('os.environ["JWT_SECRET"]' in text and 'LICK' in text)
        or ('os.environ["JWT_SECRET"]' in text and 'lick' in text)
        or 'os.getenv("JWT_SECRET") or get_azure_secret' in text
    )
    if 'kore_lick_key_shim' in text and not jwt_as_lick:
        return False

    changed = False

    # Fix 2-line pattern with fallback
    new_text, n = PATTERN_A.subn(
        lambda m: (
            m.group(0).split('lick_key')[0]  # leading whitespace
            + 'from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim\n'
            + m.group(0).split('lick_key')[0]
            + 'lick_key = _lick_shim()\n'
            + m.group(0).split('lick_key')[0]
            + 'if not lick_key:\n'
            + m.group(0).split('lick_key')[0]
            + '    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")'
        ),
        text
    )
    if n:
        text = new_text
        changed = True

    # Fix remaining single-line lick_key = os.environ/getenv("JWT_SECRET") pattern
    new_text2 = PATTERN_B.sub(
        lambda m: (
            m.group(1) + 'from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim\n'
            + m.group(1) + 'lick_key = _lick_shim()\n'
            + m.group(1) + 'if not lick_key:\n'
            + m.group(1) + '    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")\n'
        ),
        text
    )
    if new_text2 != text:
        text = new_text2
        changed = True

    # Fix module-level JWT_SECRET + LICK_HMAC_KEY block
    new_text3 = PATTERN_C.sub(
        lambda m: (
            m.group(1) + '_lick_shim_module = None  # loaded lazily from sovereign shim\n'
            + m.group(2) + 'LICK_HMAC_KEY = None  # loaded lazily via kore_lick_key_shim\n'
        ),
        text
    )
    if new_text3 != text:
        text = new_text3
        changed = True

    # Fix module-level LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY", os.environ["JWT_SECRET"])
    new_text4 = PATTERN_D.sub(
        lambda m: (
            m.group(1) + 'LICK_HMAC_KEY = None  # loaded lazily via kore_lick_key_shim\n'
        ),
        text
    )
    if new_text4 != text:
        text = new_text4
        changed = True

    # Fix broader LICK var = os.getenv("KORE_LICK_HMAC_KEY", os.environ["JWT_SECRET"]) pattern
    def _replace_e(m):
        indent = m.group(1)
        varname = m.group(2)
        return (
            f'{indent}from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim\n'
            f'{indent}{varname} = _lick_shim()\n'
            f'{indent}if not {varname}:\n'
            f'{indent}    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")\n'
        )
    new_text_e = PATTERN_E.sub(_replace_e, text)
    if new_text_e != text:
        text = new_text_e
        changed = True

    # Fix standalone LICK_HMAC_SECRET = os.environ["JWT_SECRET"]
    def _replace_f(m):
        indent = m.group(1)
        varname = m.group(2)
        return (
            f'{indent}from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim\n'
            f'{indent}{varname} = _lick_shim()\n'
            f'{indent}if not {varname}:\n'
            f'{indent}    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")\n'
        )
    new_text_f = PATTERN_F.sub(_replace_f, text)
    if new_text_f != text:
        text = new_text_f
        changed = True

    # Fix lick_key.encode() -> lick_key (shim already returns bytes)
    new_text5, n5 = PATTERN_ENCODE.subn(REPLACEMENT_ENCODE, text)
    if n5:
        text = new_text5
        changed = True

    # Fix expression-level os.getenv("KORE_LICK_HMAC_KEY", os.environ["JWT_SECRET"]) anywhere
    new_text_g1 = PATTERN_G_MULTI.sub(REPLACEMENT_G, text)
    if new_text_g1 != text:
        text = new_text_g1
        changed = True
    new_text_g2 = PATTERN_G_SINGLE.sub(REPLACEMENT_G, text)
    if new_text_g2 != text:
        text = new_text_g2
        changed = True

    # Fix standalone lick_* = os.environ["JWT_SECRET"] fallback lines
    new_text_h = PATTERN_H.sub(
        lambda m: (
            m.group(1) + m.group(2) + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        ),
        text
    )
    if new_text_h != text:
        text = new_text_h
        changed = True

    if changed:
        path.write_text(text, encoding='utf-8')
        return True

    return False


def main():
    files = list(ROOT.glob('*.py'))
    fixed = []
    errors = []

    for f in sorted(files):
        if f.name.startswith('_') or 'kore_lick_key_shim' in f.name:
            continue
        try:
            if fix_file(f):
                fixed.append(f.name)
                print(f'  FIXED: {f.name}')
        except Exception as e:
            errors.append((f.name, str(e)))
            print(f'  ERROR: {f.name}: {e}', file=sys.stderr)

    print(f'\nDone. Fixed {len(fixed)} files, {len(errors)} errors.')
    if errors:
        for name, err in errors:
            print(f'  ERROR: {name}: {err}', file=sys.stderr)
    return 0 if not errors else 1


if __name__ == '__main__':
    sys.exit(main())
