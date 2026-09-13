import ast
import os
import re
from pathlib import Path

from flask import Flask, jsonify, render_template_string, send_file

ROOT = Path(__file__).resolve().parents[1]
PORTAL = ROOT / "services" / "ncd-portal"
tree = ast.parse((PORTAL / "app.py").read_text(encoding="utf-8-sig"))
html = next(ast.literal_eval(node.value) for node in tree.body
            if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "PORTAL_HTML" for target in node.targets))
html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S | re.I)
function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "portal_branding_asset")
function.decorator_list = []
namespace = {"os": os, "_PORTAL_DIR": str(PORTAL), "_REPO_ROOT": str(ROOT), "jsonify": jsonify, "send_file": send_file}
exec(compile(ast.Module(body=[function], type_ignores=[]), "branding-preview", "exec"), namespace)
app = Flask("ncd-brand-preview")
app.add_url_rule("/static/branding/<filename>", view_func=namespace["portal_branding_asset"])


@app.get("/")
def index():
    return render_template_string(html, timestamp="LOCAL BRAND PREVIEW", registry_count="--",
                                  sovereign_tier_badges="", sovereign_banner_html="",
                                  apex_grade_short="--", apex_grade_sub="Preview")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=53357, debug=False)