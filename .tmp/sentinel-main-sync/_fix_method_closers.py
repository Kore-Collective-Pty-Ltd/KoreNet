"""Fix rogue });  method closers in C# controller files.

Pattern to fix: when a method body has   `return Something();` followed by a
standalone `});` line, the `});` should be just `}`.

We detect this by looking for a line that is *only* whitespace + `});`
preceded by a line that ends with `);` (a terminated statement).
"""
import re, os, pathlib

CONTROLLERS_DIR = pathlib.Path(r"C:\Code\KoreNet\KoreNet\KoreNet.API\Controllers")

# Regex: capture the preceding terminated-statement line, then the rogue });
# We look for: <line ending with );>\n<indent>});\n
# and replace the }); with }
PATTERN = re.compile(r'(\);[ \t]*\r?\n)([ \t]+)\}\);([ \t]*\r?\n)')

def fix(content: str) -> str:
    return PATTERN.sub(r'\1\2}\3', content)

fixed_files = 0
for cs_file in CONTROLLERS_DIR.rglob("*.cs"):
    original = cs_file.read_text(encoding="utf-8")
    fixed = fix(original)
    # Keep applying until stable (handle consecutive cases)
    while fixed != original:
        original = fixed
        fixed = fix(original)
    if fixed != cs_file.read_text(encoding="utf-8"):
        cs_file.write_text(fixed, encoding="utf-8")
        fixed_files += 1
        print(f"Fixed: {cs_file.name}")

print(f"\nTotal files fixed: {fixed_files}")
