"""Assert no HIGH/CRITICAL error path logs without publishing to Service Bus."""

import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "ops" / "autoheal-controller" / "controller.py"
text = SRC.read_text(encoding="utf-8-sig")

unpublished = [
    (i + 1, line.strip())
    for i, line in enumerate(text.splitlines())
    if re.search(r"""log\(\s*["'](HIGH|CRITICAL)""", line)
]

print("unpublished HIGH/CRITICAL log sites:", len(unpublished))
for lineno, line in unpublished:
    print("  ", lineno, line)

# minus the definition itself
print("route_error call sites:", len(re.findall(r"route_error\(", text)) - 1)

sys.exit(1 if unpublished else 0)
