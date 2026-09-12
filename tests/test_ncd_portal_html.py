"""
Regression tests for the NCD Portal rendered HTML.

These guard against the class of bug where Python escape sequences inside the
PORTAL_HTML triple-quoted string leak into the embedded JavaScript and break
parsing — e.g. a raw ``\\n`` (single-escaped) in the Python source becomes a
real newline character inside a JS string literal, which causes a
``SyntaxError: Invalid or unexpected token`` at page load and silently disables
every JS handler on the dashboard (tabs, registry load, KPIs, etc.).
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NCD_PORTAL_DIR = os.path.join(REPO_ROOT, "services", "ncd-portal")


def test_ncd_sidecar_binds_its_own_readiness_port():
    import yaml

    with open(os.path.join(NCD_PORTAL_DIR, "k8s.yaml"), encoding="utf-8-sig") as handle:
        resources = list(yaml.safe_load_all(handle))
    workload = next(resource for resource in resources if resource and resource.get("kind") == "StatefulSet")
    containers = {container["name"]: container for container in workload["spec"]["template"]["spec"]["containers"]}
    sidecar = containers["african-ai-sidecar"]
    assert sidecar["command"] == ["gunicorn"]
    arguments = sidecar["args"]
    port = next(entry["containerPort"] for entry in sidecar["ports"] if entry["name"] == "african-ai")
    assert arguments[arguments.index("--bind") + 1] == f"0.0.0.0:{port}"
    assert arguments[-1] == "app:app"
    assert sidecar["readinessProbe"]["tcpSocket"]["port"] == "african-ai"
    assert next(entry["value"] for entry in sidecar["env"] if entry["name"] == "PORT") == str(port)
    assert all(entry["containerPort"] != port for entry in containers["ncd-portal"]["ports"])


@pytest.fixture(scope="module")
def ncd_app():
    """Import services/ncd-portal/app.py as a Flask app fixture.

    The hyphen in the directory name prevents normal package import, so we
    load it explicitly from the file path. ``/data`` is created on import,
    so make sure it exists and is writable.
    """
    os.makedirs("/data/packs/cis_uploads", exist_ok=True)
    # Bypass auth so the test client can hit `/` without an M365 session.
    os.environ.setdefault("AUTH_BYPASS_PATHS", "/,/auth,/static,/api,/health,/ready")

    if NCD_PORTAL_DIR not in sys.path:
        sys.path.insert(0, NCD_PORTAL_DIR)

    spec = importlib.util.spec_from_file_location(
        "ncd_portal_app", os.path.join(NCD_PORTAL_DIR, "app.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.app


def _rendered_html(ncd_app) -> str:
    client = ncd_app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200, f"index returned {resp.status_code}"
    return resp.get_data(as_text=True)


def _script_body(html: str) -> str:
    match = re.search(r"<script>(.*?)</script>", html, re.S)
    assert match, "no <script> block found in NCD portal HTML"
    return match.group(1)


def test_portal_html_script_has_no_bare_newlines_inside_strings(ncd_app):
    """No JS string literal on a single source line should have an odd quote count.

    An odd count means the string was opened but not closed on the same line,
    which only happens when a literal newline character leaked into a
    ``'...'`` or ``"..."`` string — the exact symptom of an unescaped ``\\n``
    in the Python source.
    """
    body = _script_body(_rendered_html(ncd_app))

    def _strip_escaped(s: str) -> str:
        # Drop escape sequences that don't affect quote balance.
        s = s.replace(r"\\", "")
        s = s.replace(r"\'", "")
        s = s.replace(r"\"", "")
        return s

    # Lines we know carry quoted characters as data (regex character classes,
    # HTML-snippet templates) rather than broken strings. The portal builds
    # HTML in JS via string concatenation, so single lines often hold an odd
    # count of inner quote characters that are not string delimiters.
    KNOWN_FALSE_POSITIVES = (
        "&amp;",
        "&quot;",
        '<input type="',
        ' value="',
        ' style="',
        ' id="',
        'replace(/"',
    )

    offenders = []
    for lineno, line in enumerate(body.splitlines(), start=1):
        if any(marker in line for marker in KNOWN_FALSE_POSITIVES):
            continue
        stripped = _strip_escaped(line)
        if stripped.count("'") % 2 or stripped.count('"') % 2:
            offenders.append((lineno, line[:160]))

    assert not offenders, (
        "Rendered NCD portal <script> has lines with odd quote counts — "
        "likely a multi-line string literal from an unescaped Python \\n. "
        f"Offenders: {offenders[:5]}"
    )


def test_portal_html_script_passes_node_syntax_check(ncd_app):
    """If `node` is available, the embedded script must parse cleanly.

    This is the gold-standard guard: it asks V8 itself whether the script
    parses. A failure here means clicking tabs or loading the registry would
    silently no-op in the browser.
    """
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary unavailable in this environment")

    body = _script_body(_rendered_html(ncd_app))

    # `node --check` and `-e` are mutually exclusive — write to a temp file.
    # Use UTF-8 encoding so non-ASCII JS characters (emojis, arrows, etc.) are
    # preserved correctly on all platforms (Windows defaults to cp1252).
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp:
        tmp.write(body)
        tmp_path = tmp.name

    try:
        proc = subprocess.run(
            [node, "--check", tmp_path],
            capture_output=True,
            text=True,
            timeout=30,
        )
    finally:
        os.unlink(tmp_path)

    assert proc.returncode == 0, (
        "Embedded NCD portal JavaScript failed `node --check`:\n"
        f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )


@pytest.mark.parametrize("locked", [True, False])
def test_locked_repair_button_uses_existing_guarded_endpoint(ncd_app, locked):
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary unavailable")
    script = _script_body(_rendered_html(ncd_app))
    match = re.search(r"async function repairIdentifiers\(encodedId\) \{.*?\n\}", script, re.S)
    assert match
    scenario = """
const assert = require('node:assert/strict');
const _registryData = [{ncd_id:'TEST-REPAIR',identifiers_locked:LOCKED,include_euroclear:true}];
const answers = ['Correct inconsistent identifiers', 'REPAIR IDENTIFIERS TEST-REPAIR'];
const prompt = () => answers.shift();
const confirm = () => true;
const alert = () => {};
let submitted;
const fetch = async (url, options) => { submitted={url, body:JSON.parse(options.body)}; return {json:async()=>({success:true,isin:'TEST'})}; };
const loadRegistry = () => {};
""" + match.group(0) + """
repairIdentifiers('TEST-REPAIR').then(()=>{
    assert.equal(submitted.url,'/api/instruments/TEST-REPAIR/' + (LOCKED ? 'repair-locked-identifiers' : 'repair-identifiers'));
    if (LOCKED) {
        assert.equal(submitted.body.confirm,'REPAIR IDENTIFIERS TEST-REPAIR');
        assert.equal(submitted.body.withdraw_unevidenced_euroclear,true);
    } else {
        assert.deepEqual(submitted.body, {});
    }
}).catch(error=>{process.stderr.write(String(error));process.exitCode=1;});
"""
    scenario = scenario.replace("LOCKED", str(locked).lower())
    result = subprocess.run([node, "-e", scenario], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    assert "disabled title=\"Identifiers locked\"" not in script


@pytest.mark.parametrize("locked", [True, False])
def test_repair_visible_in_register_and_edit_dialog(ncd_app, locked):
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary unavailable")
    script = _script_body(_rendered_html(ncd_app))
    functions = []
    for name in ("escHtml", "_regOnclick", "renderRegistry", "_editIdRow"):
        match = re.search(r"function " + name + r"\([^\n]*\) \{.*?\n\}", script, re.S)
        assert match, name
        functions.append(match.group(0))
    scenario = """
const assert = require('node:assert/strict');
const wrap = {innerHTML:''};
const document = {getElementById:()=>wrap};
const _registryData = [];
const _instrTypeLabels = {}, _instrBadge = {};
const packAgeSeconds = () => 0;
const enhanceAllGrids = () => {};
const syncRegistryGlobalFilter = () => {};
const _editSafeVal = value => value || '';
""" + "\n".join(functions) + r"""
const record = {ncd_id:'TEST-REPAIR', identifiers_locked:LOCKED, sovereign_certified:LOCKED};
renderRegistry([record]);
assert.match(wrap.innerHTML, /onclick="repairIdentifiers\('TEST-REPAIR'\)"/);
const row = _editIdRow('isin','ISIN',record,LOCKED);
const button = row.match(/<button[^>]*onclick="editRepairIdentifiers\(\)"[^>]*>/);
assert.ok(button);
assert.ok(!button[0].includes('disabled'));
"""
    result = subprocess.run([node, "-e", scenario.replace("LOCKED", str(locked).lower())], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


def test_portal_html_exposes_tab_handlers(ncd_app):
    """Smoke check that the tab handlers and registry loader are defined in source.

    If the JS fails to parse, these function definitions are still present in
    the HTML text — so this test only catches accidental deletion, not the
    runtime SyntaxError. Combined with the parse check above, it pins both
    failure modes.
    """
    body = _script_body(_rendered_html(ncd_app))
    for fn in (
        "function showTab(",
        "async function loadRegistry(",
        "async function repairInstrument(",
    ):
        assert fn in body, f"missing JS handler in NCD portal: {fn!r}"
