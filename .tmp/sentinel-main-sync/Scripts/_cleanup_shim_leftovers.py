"""
Cleanup script: fix broken patterns left by the LICK migration.

1. `__import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()or os.environ["JWT_SECRET"]`
   → remove the trailing `or os.environ["JWT_SECRET"]` (shim is authoritative)

2. `os.environ["JWT_SECRET"] or __import__("kore_lick_key_shim")...`
   → flip to just the shim call

3. `(os.environ["JWT_SECRET"] or "").encode()`
   → replace with shim call

4. malformed shim+if blocks without newline
"""

import re
from pathlib import Path

ROOT = Path(__file__).parent.parent

# Pattern 1: shim()or os.environ["JWT_SECRET"] — remove the trailing `or` part
PAT1 = re.compile(
    r'(__import__\("kore_lick_key_shim"\)\.fetch_lick_hmac_key_from_azure\(\))'
    r'\s*or\s*os\.environ\["JWT_SECRET"\]'
)

# Pattern 2: os.environ["JWT_SECRET"] or __import__(shim)...  
PAT2 = re.compile(
    r'os\.environ\["JWT_SECRET"\]\s*or\s*__import__\("kore_lick_key_shim"\)\.fetch_lick_hmac_key_from_azure\(\)'
    r'(?:\s*\n\s*if not [A-Z_]+:\s*\n)?'
)

# Pattern 3: (os.environ["JWT_SECRET"] or "").encode()
PAT3 = re.compile(
    r'\(os\.environ\["JWT_SECRET"\]\s*or\s*""\)\.encode\(\)'
)

# Pattern 4: shim()if (no newline between)
PAT4 = re.compile(
    r'(__import__\("kore_lick_key_shim"\)\.fetch_lick_hmac_key_from_azure\(\))(if\s+not)'
)

# Pattern 5: lick_hmac_key_str = os.environ["JWT_SECRET"] (standalone LICK)
PAT5 = re.compile(
    r'([ \t]*)lick_hmac_key_str\s*=\s*os\.environ\["JWT_SECRET"\]\s*\n'
)

# Pattern 6: any lick-named variable = os.environ["JWT_SECRET"]  
# Fixed regex: use lookahead to check variable contains lick/LICK
PAT6 = re.compile(
    r'([ \t]*)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*os\.environ\["JWT_SECRET"\][^\n]*\n',
    re.IGNORECASE
)
# Only apply if variable name contains lick, hmac_key, or lick-related names
LICK_VAR_PATTERN = re.compile(r'(?i)lick|hmac_key')

# Pattern 6b: self.hmac_key_bytes = os.environ["JWT_SECRET"].encode("utf-8")
PAT6B = re.compile(
    r'([ \t]*)(self\.[A-Za-z_][A-Za-z0-9_]*(?:hmac|lick)[A-Za-z0-9_]*)\s*=\s*'
    r'(?:\(os\.environ\["JWT_SECRET"\]\s*or\s*""\)|os\.environ\["JWT_SECRET"\])\.encode\([^)]*\)'
    r'[^\n]*\n',
    re.IGNORECASE
)

# Pattern 6c: self.hmac_key_bytes = (os.environ["JWT_SECRET"] or "").encode(...)
PAT6C = re.compile(
    r'([ \t]*)(self\.[A-Za-z_][A-Za-z0-9_]*)\s*=\s*'
    r'\(os\.environ\["JWT_SECRET"\]\s*or\s*""\)\.encode\([^)]*\)'
    r'[^\n]*\n'
)

# Pattern 7: shim()JWT_SECRET = ... (malformed — two statements on one line, add newline)
PAT7 = re.compile(
    r'(__import__\("kore_lick_key_shim"\)\.fetch_lick_hmac_key_from_azure\(\))'
    r'((?:JWT_SECRET|jwt_secret)\s*=\s*os\.(?:environ|getenv)\b[^\n]*)'
)

# ── NEW PATTERNS (Phase 2) ──────────────────────────────────────────────────

# Pattern 8: LICK_* = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("JWT_SECRET")
# (or chained, with or without empty string fallback)
PAT8 = re.compile(
    r'([ \t]*)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*'
    r'os\.environ\.get\("KORE_LICK_HMAC_KEY"\)\s*or\s*os\.environ\.get\("JWT_SECRET"(?:,\s*"")?\)'
    r'(?:\s*or\s*"")?'
    r'[^\n]*\n'
)

# Pattern 9: LICK_* = os.environ.get("JWT_SECRET", "") (single env var, empty default)
PAT9 = re.compile(
    r'([ \t]*)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*os\.environ\.get\("JWT_SECRET"(?:,\s*"")?\)'
    r'[^\n]*\n'
)

# Pattern 10: lick_* = os.getenv("KORE_LICK_HMAC_KEY", ...) or os.getenv("JWT_SECRET", "")
PAT10 = re.compile(
    r'([ \t]*)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*'
    r'os\.getenv\("KORE_LICK_HMAC_KEY",\s*""\)\s*or\s*os\.getenv\("JWT_SECRET",\s*""\)'
    r'[^\n]*\n'
)

# Pattern 11: lick_secret = (os.environ.get("JWT_SECRET") or "").encode()
PAT11 = re.compile(
    r'([ \t]*)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*\(os\.environ\.get\("JWT_SECRET"\)\s*or\s*""\)\.encode\(\)'
    r'[^\n]*\n'
)

# Pattern 12: LICK_* = os.getenv("KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET"))
PAT12 = re.compile(
    r'([ \t]*)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*os\.getenv\("KORE_LICK_HMAC_KEY",\s*os\.getenv\("JWT_SECRET"\)\)'
    r'[^\n]*\n'
)

# Pattern 13: lick_secret = os.environ.get("JWT_SECRET") or os.environ.get("LICK_HMAC_SECRET")
PAT13 = re.compile(
    r'([ \t]*)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*'
    r'os\.environ\.get\("JWT_SECRET"\)\s*or\s*os\.environ\.get\("LICK_HMAC_SECRET"\)'
    r'[^\n]*\n'
)

# Pattern 14: JWT_SECRET = os.environ.get("JWT_SECRET") or os.environ.get("KORE_LICK_HMAC_KEY") or ""
# (JWT using LICK as fallback — remove the LICK fallback)
PAT14 = re.compile(
    r'([ \t]*)(JWT_SECRET)\s*=\s*os\.environ\.get\("JWT_SECRET"\)'
    r'\s*or\s*os\.environ\.get\("KORE_LICK_HMAC_KEY"\)\s*or\s*""\s*\n'
)

# Pattern 15: self.lick_hmac_key = os.getenv("KORE_LICK_HMAC_KEY", self.jwt_secret)
PAT15 = re.compile(
    r'([ \t]*)([A-Za-z_.]*lick[A-Za-z0-9_.]*|[A-Za-z_.]*LICK[A-Za-z0-9_.]*)\s*=\s*'
    r'os\.getenv\([^)]+self\.[a-z_]+\)'
    r'[^\n]*\n',
    re.IGNORECASE
)

# Pattern 16: LICK_* = os.environ.get("JWT_SECRET") — without other env var
PAT16 = re.compile(
    r'([ \t]*)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*os\.environ\.get\("JWT_SECRET"\)\s*\n'
)


def fix_file(path: Path) -> bool:
    original = path.read_text(encoding='utf-8')
    text = original

    # Check if file has any of the bad patterns
    has_issue = (
        'os.environ["JWT_SECRET"]' in text or
        'os.environ[\'JWT_SECRET\']' in text or
        'os.environ.get("JWT_SECRET")' in text or
        'os.getenv("JWT_SECRET")' in text or
        'os.environ.get("KORE_LICK_HMAC_KEY")' in text or
        'os.getenv("KORE_LICK_HMAC_KEY"' in text
    )
    if not has_issue:
        return False

    changed = False

    # Fix 1: remove trailing `or os.environ["JWT_SECRET"]` after shim call
    new = PAT1.sub(r'\1', text)
    if new != text:
        text = new
        changed = True

    # Fix 2: flip `os.environ["JWT_SECRET"] or shim()` to just shim()
    new = PAT2.sub('__import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()', text)
    if new != text:
        text = new
        changed = True

    # Fix 3: (os.environ["JWT_SECRET"] or "").encode()
    new = PAT3.sub('__import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()', text)
    if new != text:
        text = new
        changed = True

    # Fix 4: shim()if → shim()\nif (add missing newline)
    new = PAT4.sub(r'\1\n\2', text)
    if new != text:
        text = new
        changed = True

    # Fix 5: lick_hmac_key_str = os.environ["JWT_SECRET"]
    new = PAT5.sub(
        lambda m: (
            m.group(1) + 'lick_hmac_key_str = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        ),
        text
    )
    if new != text:
        text = new
        changed = True

    # Fix 6: any lick/hmac-named var = os.environ["JWT_SECRET"]
    def replace_lick_var(m):
        varname = m.group(2)
        if LICK_VAR_PATTERN.search(varname):
            return m.group(1) + varname + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        return m.group(0)  # leave unchanged if not lick/hmac related

    new = PAT6.sub(replace_lick_var, text)
    if new != text:
        text = new
        changed = True

    # Fix 6b: self.hmac_key_bytes = os.environ["JWT_SECRET"].encode(...)
    new = PAT6B.sub(
        lambda m: m.group(1) + m.group(2) + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n',
        text
    )
    if new != text:
        text = new
        changed = True

    # Fix 6c: self.X = (os.environ["JWT_SECRET"] or "").encode(...)
    new = PAT6C.sub(
        lambda m: m.group(1) + m.group(2) + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n',
        text
    )
    if new != text:
        text = new
        changed = True

    # Fix 7: shim()JWT_SECRET = ... malformed — add newline between
    new = PAT7.sub(r'\1\n\2', text)
    if new != text:
        text = new
        changed = True

    # Phase 2 patterns — need broader trigger
    has_jwt = 'JWT_SECRET' in text or 'KORE_LICK_HMAC_KEY' in text
    if not has_jwt:
        if changed:
            path.write_text(text, encoding='utf-8')
        return changed

    # Fix 8: LICK_* = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("JWT_SECRET")
    def replace_p8(m):
        varname = m.group(2)
        if LICK_VAR_PATTERN.search(varname):
            return m.group(1) + varname + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        return m.group(0)

    new = PAT8.sub(replace_p8, text)
    if new != text:
        text = new
        changed = True

    # Fix 9: LICK_* = os.environ.get("JWT_SECRET", "")
    def replace_p9(m):
        varname = m.group(2)
        if LICK_VAR_PATTERN.search(varname):
            return m.group(1) + varname + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        return m.group(0)

    new = PAT9.sub(replace_p9, text)
    if new != text:
        text = new
        changed = True

    # Fix 10: lick_* = os.getenv("KORE_LICK_HMAC_KEY", "") or os.getenv("JWT_SECRET", "")
    def replace_p10(m):
        varname = m.group(2)
        if LICK_VAR_PATTERN.search(varname):
            return m.group(1) + varname + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        return m.group(0)

    new = PAT10.sub(replace_p10, text)
    if new != text:
        text = new
        changed = True

    # Fix 11: lick_secret = (os.environ.get("JWT_SECRET") or "").encode()
    def replace_p11(m):
        varname = m.group(2)
        if LICK_VAR_PATTERN.search(varname):
            return m.group(1) + varname + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        return m.group(0)

    new = PAT11.sub(replace_p11, text)
    if new != text:
        text = new
        changed = True

    # Fix 12: LICK_* = os.getenv("KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET"))
    def replace_p12(m):
        varname = m.group(2)
        if LICK_VAR_PATTERN.search(varname):
            return m.group(1) + varname + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        return m.group(0)

    new = PAT12.sub(replace_p12, text)
    if new != text:
        text = new
        changed = True

    # Fix 13: lick_secret = os.environ.get("JWT_SECRET") or os.environ.get("LICK_HMAC_SECRET")
    def replace_p13(m):
        varname = m.group(2)
        if LICK_VAR_PATTERN.search(varname):
            return m.group(1) + varname + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        return m.group(0)

    new = PAT13.sub(replace_p13, text)
    if new != text:
        text = new
        changed = True

    # Fix 14: JWT_SECRET = os.environ.get("JWT_SECRET") or os.environ.get("KORE_LICK_HMAC_KEY") or ""
    # Remove the cross-contamination LICK fallback; JWT should be fail-closed
    new = PAT14.sub(
        lambda m: m.group(1) + 'JWT_SECRET = os.environ.get("JWT_SECRET")\n',
        text
    )
    if new != text:
        text = new
        changed = True

    # Fix 15: self.lick_* = os.getenv("KORE_LICK_HMAC_KEY", self.jwt_secret)
    def replace_p15(m):
        varname = m.group(2)
        return m.group(1) + varname + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'

    new = PAT15.sub(replace_p15, text)
    if new != text:
        text = new
        changed = True

    # Fix 16: LICK_* = os.environ.get("JWT_SECRET")
    def replace_p16(m):
        varname = m.group(2)
        if LICK_VAR_PATTERN.search(varname):
            return m.group(1) + varname + ' = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()\n'
        return m.group(0)

    new = PAT16.sub(replace_p16, text)
    if new != text:
        text = new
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
        if f.name.startswith('Scripts'):
            continue
        try:
            if fix_file(f):
                fixed.append(f.name)
                print(f'  CLEANED: {f.name}')
        except Exception as e:
            errors.append((f.name, str(e)))
            print(f'  ERROR: {f.name}: {e}')

    print(f'\nDone. Cleaned {len(fixed)} files, {len(errors)} errors.')


if __name__ == '__main__':
    main()
