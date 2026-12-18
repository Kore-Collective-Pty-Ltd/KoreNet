import ast
import re
import subprocess
import sys
from pathlib import Path

src = Path(__file__).with_name("app.py").read_text(encoding="utf-8-sig")
tree = ast.parse(src)
portal_html = None
for node in tree.body:
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id == "PORTAL_HTML":
                portal_html = ast.literal_eval(node.value)
                break
if not portal_html:
    sys.exit("PORTAL_HTML not found")
js = re.search(r"<script[^>]*>(.*?)</script>", portal_html, re.S)
if not js:
    sys.exit("script block not found")
out = Path(__file__).with_name("_portal_runtime.js")
out.write_text(js.group(1), encoding="utf-8")
subprocess.run(["node", "--check", str(out)], check=True)
line = [l for l in js.group(1).splitlines() if "regeneratePack" in l and "Regen" in l][0]
print("runtime line:", line[:110])
print("node --check OK on RUNTIME PORTAL_HTML", out.stat().st_size, "bytes")
