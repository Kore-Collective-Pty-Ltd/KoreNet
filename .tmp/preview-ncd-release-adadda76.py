import ast
import os
import re
import sys
from pathlib import Path

from flask import Flask, jsonify, render_template_string, send_file

root = Path(sys.argv[1]).resolve()
portal = root / "services" / "ncd-portal"
tree = ast.parse((portal / "app.py").read_text(encoding="utf-8-sig"))
html = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "PORTAL_HTML" for target in node.targets))
html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S | re.I)
app = Flask("ncd-release-brand-preview")
namespace = {"os": os, "app": app, "_PORTAL_DIR": str(portal), "_REPO_ROOT": str(root),
             "CREST_PATH": str(portal / "assets" / "korenation_crest.png"),
             "jsonify": jsonify, "send_file": send_file}
functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name in {"portal_branding_asset", "korenation_brand_crest"}]
exec(compile(ast.Module(body=functions, type_ignores=[]), "brand-preview", "exec"), namespace)


@app.get("/")
def index():
    return render_template_string(html, timestamp="LOCAL PREVIEW", registry_count="--",
                                  sovereign_tier_badges="", sovereign_banner_html="",
                                  apex_grade_short="--", apex_grade_sub="Preview")


app.run(host="127.0.0.1", port=53369, debug=False)