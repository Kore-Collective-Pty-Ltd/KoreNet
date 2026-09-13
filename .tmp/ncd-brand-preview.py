import ast
from pathlib import Path

from flask import Flask, jsonify, render_template_string, send_file
from werkzeug.serving import make_server

ROOT = Path("C:/Users/BryanMaiden/AppData/Local/Temp/ncd-followup-bvgp5d/snapshot/services/ncd-portal")
tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8-sig"))
assignment = next(item for item in tree.body if isinstance(item, ast.Assign)
                  and any(isinstance(target, ast.Name) and target.id == "PORTAL_HTML" for target in item.targets))
html = ast.literal_eval(assignment.value)
app = Flask(__name__)


@app.get("/")
def index():
    return render_template_string(html, timestamp="LOCAL PREVIEW", registry_count="Unavailable",
                                  sovereign_tier_badges="", sovereign_banner_html="",
                                  apex_grade_short="Preview", apex_grade_sub="No live data")


@app.get("/branding/korenation-crest.png")
def crest():
    return send_file(ROOT / "assets" / "korenation_crest.png", mimetype="image/png")


@app.route("/<path:unused>", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
def unavailable(unused):
    return jsonify(success=False, error="Local preview has no live data or operations", correlationId="local-preview"), 503


if __name__ == "__main__":
    server = make_server("127.0.0.1", 0, app, threaded=True)
    print(f"NCD_PREVIEW_URL=http://127.0.0.1:{server.server_port}", flush=True)
    server.serve_forever()