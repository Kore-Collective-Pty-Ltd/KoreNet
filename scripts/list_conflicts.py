from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
pattern = re.compile(r"^(<<<<<<<|=======|>>>>>>>)", re.M)

for p in root.rglob("*.py"):
    try:
        text = p.read_text(encoding="utf-8")
    except Exception:
        continue
    m = pattern.search(text)
    if m:
        line_no = text[: m.start()].count("\n") + 1
        preview = "\n".join(text.splitlines()[max(0, line_no - 3) : line_no + 3])
        print(f"{p}: line {line_no}\n{preview}\n---\n")
