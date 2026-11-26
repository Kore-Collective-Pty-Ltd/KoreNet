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

import ast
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


def test_creation_uses_validated_response_and_actionable_errors():
    with open(os.path.join(NCD_PORTAL_DIR, "app.py"), encoding="utf-8-sig") as handle:
        tree = ast.parse(handle.read())
    html = next(
        item.value
        for item in ast.walk(tree)
        if isinstance(item, ast.Constant)
        and isinstance(item.value, str)
        and "fetch('/api/generate'" in item.value
    )
    handler = next(
        match.group()
        for match in re.finditer(r"async function [^\n]*\{.*?\n\}", html, re.S)
        if "fetch('/api/generate'" in match.group()
    )
    assert "await ncdSaveResponse(resp)" in handler
    assert "ncdSaveError(result)" in handler
    assert "await resp.json()" not in handler

    def check_submission():
        node = shutil.which("node")
        if not node:
            pytest.skip("node binary unavailable")
        handler_name = re.search(r"async function (\w+)", handler).group(1)
        scenario = r"""
const assert = require('node:assert/strict');
const values = {amount:'9007199254740993.01',coupon_rate:'5.000000000000000001',period_years:'1.5'};
const form = {querySelector:()=>null};
const nodes = {};
const document = {getElementById:id=> id==='ncdForm' ? form : (nodes[id] ||= {
    disabled:false,classList:{add(){},remove(){}}
})};
class FormData {forEach(callback){for(const [key,value] of Object.entries(values)) callback(value,key);}}
let submitted;
const fetch = async (url,options)=>{submitted=JSON.parse(options.body);return {};};
const ncdSaveResponse = async ()=>({success:false});
const ncdSaveError = ()=>'Rejected';
const alert = ()=>{};
"""
        scenario += f"""
(async()=>{{
    await {handler_name}({{preventDefault(){{}}}});
    for(const [key,value] of Object.entries(values)) assert.equal(submitted[key],value);
    assert.equal(nodes.submitBtn.disabled,false);
}})().catch(error=>{{console.error(error);process.exit(1)}});
"""
        result = subprocess.run(
            [node, "-e", handler + "\n" + scenario],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr

    check_submission()


def test_unlock_and_unit_archive_browser_workflows():
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary unavailable")
    with open(os.path.join(NCD_PORTAL_DIR, "app.py"), encoding="utf-8-sig") as handle:
        tree = ast.parse(handle.read())
    assignment = next(
        item
        for item in tree.body
        if isinstance(item, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "PORTAL_HTML"
            for target in item.targets
        )
    )
    html = ast.literal_eval(assignment.value)
    functions = []
    for name in ("unlockIdentifiers", "archiveUnitValueNcds"):
        matches = re.findall(
            r"async function " + name + r"\([^\n]*\) \{.*?\n\}", html, re.S
        )
        assert len(matches) == 1
        functions.append(matches[0])
    assert html.count("_regOnclick('unlockIdentifiers', eid)") == 1
    assert 'onclick="archiveUnitValueNcds()"' in html
    scenario = r"""
const assert = require('node:assert/strict');
let answers = [], requests = [], notices = [], refreshes = 0, edits = [];
let approved = false;
const prompt = () => answers.shift();
const confirm = () => approved;
const alert = message => notices.push(message);
const loadRegistry = async () => { refreshes++; };
const openEditModal = value => edits.push(value);
const fetch = async (url, options) => {
    requests.push({url, options});
    if (url.endsWith('/unit-value-archive-candidates')) return {ok:true, json:async()=>({success:true,instruments:[
        {ncd_id:'NCD-1',currency:'ZAR',amount:'1',blocked:false},
        {ncd_id:'NCD-2',currency:'USD',amount:'1.00',blocked:true},
        {ncd_id:'NCD-3',currency:'USD',amount:'1',blocked:false}
    ]})};
    if (url.endsWith('/NCD-3/archive')) return {ok:false,json:async()=>({success:false,error:'Value changed'})};
    return {ok:true,json:async()=>({success:true})};
};
(async()=>{
    answers = [null];
    await unlockIdentifiers('NCD-1');
    assert.equal(requests.length, 0);
    answers = ['Operator correction request','wrong confirmation'];
    await unlockIdentifiers('NCD-1');
    assert.equal(requests.length, 0);
    answers = ['Operator correction request','UNLOCK IDENTIFIERS NCD-1'];
    await unlockIdentifiers('NCD-1');
    assert.equal(requests[0].url, '/api/instruments/NCD-1/unlock-identifiers');
    assert.deepEqual(JSON.parse(requests[0].options.body), {
        reason:'Operator correction request',confirm:'UNLOCK IDENTIFIERS NCD-1'
    });
    assert.deepEqual(edits, ['NCD-1']);
    requests = [];
    await archiveUnitValueNcds();
    assert.equal(requests.length, 1);
    requests = [];
    approved = true;
    await archiveUnitValueNcds();
    assert.deepEqual(requests.slice(1).map(item=>item.url), [
        '/api/instruments/NCD-1/archive','/api/instruments/NCD-3/archive'
    ]);
    for (const item of requests.slice(1)) assert.deepEqual(JSON.parse(item.options.body), {require_unit_value:true});
    assert.equal(refreshes, 2);
    assert.match(notices.at(-1), /Archived: 1/);
    assert.match(notices.at(-1), /NCD-2: protected/);
    assert.match(notices.at(-1), /NCD-3: Value changed/);
})().catch(error=>{console.error(error);process.exit(1)});
"""
    result = subprocess.run(
        [node, "-e", "\n".join(functions) + "\n" + scenario],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_korenation_branding_uses_packaged_crest_and_preserves_evidence_boundary():
    from flask import Flask, send_file

    with open(os.path.join(NCD_PORTAL_DIR, "app.py"), encoding="utf-8-sig") as handle:
        tree = ast.parse(handle.read())
    assignment = next(
        item
        for item in tree.body
        if isinstance(item, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "PORTAL_HTML"
            for target in item.targets
        )
    )
    html = ast.literal_eval(assignment.value)
    assert "<title>KoreNation | NCD Issuance Portal</title>" in html
    assert "<h1>KoreNation</h1>" in html
    assert "KoreNation -- NCD Issuance Portal -- Powered by KoreNet" in html
    assert "Production Grade -- No Simulations or Placeholders" not in html
    assert 'alt="KoreNation crest"' in html
    assert ">100%</div>" not in html
    assert "Not verified" in html
    app = Flask(__name__)
    function = next(
        item
        for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "korenation_brand_crest"
    )
    namespace = {
        "app": app,
        "send_file": send_file,
        "CREST_PATH": os.path.join(NCD_PORTAL_DIR, "assets", "korenation_crest.png"),
    }
    exec(
        compile(ast.Module(body=[function], type_ignores=[]), "ncd-branding", "exec"),
        namespace,
    )
    response = app.test_client().get("/branding/korenation-crest.png")
    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data.startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize("filename", ["app.py", "_portal.js", "_portal_runtime.js"])
def test_registry_failures_are_unavailable_not_verified_zero(filename):
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary unavailable")
    with open(os.path.join(NCD_PORTAL_DIR, filename), encoding="utf-8-sig") as handle:
        source = handle.read()
    functions = []
    for name in (
        "readRegistryResponse",
        "setRegistryKpiAvailability",
        "loadRegistry",
        "updateKPIsOnly",
        "notionalByCurrency",
        "formatNotional",
        "updateRegistryKPIs",
    ):
        match = re.search(
            r"(?:async )?function " + name + r"\([^\n]*\) \{.*?\n\}", source, re.S
        )
        if match:
            functions.append(match.group())
    scenario = """
const assert = require('node:assert/strict');
const nodes = {};
for (const id of ['kpi-total','kpi-notional','reg-badge','registry-content','registry-search','kpi-nostro','kpi-vostro']) {
    nodes[id] = {textContent:'previous value',innerHTML:'',value:'',appendChild(){},classList:{add(){},remove(){}}};
}
const document = {getElementById:id=>nodes[id],createElement:()=>({textContent:''})};
const window = {_showArchive:false};
let _registryData = [], _registryFiltered = [];
let _registryLoaded = false, registryRequestId = 0, _showArchive = false;
const escHtml = value => String(value);
const renderRegistry = () => {};
const applyRegistryView = () => {};
const _getCurrencySymbol = () => '$';
const matchesSearch = () => true;
let registryResponse;
const fetch = async url => url.split('?')[0] === '/api/instruments' ? registryResponse : {ok:false,json:async()=>({reachable:false})};
(async()=>{
    for (const refresh of REFRESH_FUNCTIONS) {
        for (const response of [
            {ok:false,status:503,statusText:'Unavailable',json:async()=>({})},
            {ok:true,json:async()=>({})},
            {ok:true,json:async()=>({success:false,instruments:[]})},
            {ok:true,json:async()=>({status:'BLOCKED',instruments:[]})},
            {ok:true,json:async()=>({instruments:{}})},
            {ok:true,json:async()=>{throw new SyntaxError('invalid JSON');}}
        ]) {
            registryResponse=response;
            await refresh();
            for (const id of ['kpi-total','kpi-notional','reg-badge']) assert.equal(nodes[id].textContent,'Unavailable');
        }
        registryResponse={ok:true,json:async()=>({instruments:[]})};
        await refresh();
        assert.equal(String(nodes['kpi-total'].textContent),'0');
        assert.equal(String(nodes['reg-badge'].textContent),'0');
    }
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
    if filename == "app.py":
        assert "function updateRegistryKPIs(" in source
        assert "function updateKPIsOnly(" not in source
        scenario = scenario.replace("REFRESH_FUNCTIONS", "[loadRegistry]")
    else:
        assert "function updateKPIsOnly(" in source
        scenario = scenario.replace(
            "REFRESH_FUNCTIONS", "[loadRegistry,updateKPIsOnly]"
        )
    result = subprocess.run(
        [node, "-e", "\n".join(functions) + "\n" + scenario],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_ncd_workflow_builds_only_confirmed_immutable_source():
    import yaml

    with open(
        os.path.join(REPO_ROOT, ".github", "workflows", "deploy-ncd-portal.yml"),
        encoding="utf-8",
    ) as handle:
        workflow = yaml.load(handle, Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_dispatch"}
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert inputs["sourceSha"]["required"] == "true"
    assert inputs["confirmationPhrase"]["required"] == "true"
    assert set(workflow["jobs"]) == {"build-only"}
    steps = workflow["jobs"]["build-only"]["steps"]
    scripts = "\n".join(step.get("run", "") for step in steps)
    for prohibited in (
        "kubectl",
        "az aks",
        "helm",
        ":latest",
        "workflow run",
        "runbooks_execute",
    ):
        assert prohibited not in scripts
    assert workflow["env"]["EXPECTED_CONFIRMATION"] == "CONFIRM BUILD ONLY: NCD-PORTAL"
    assert workflow["permissions"] == {"contents": "read", "id-token": "write"}
    checkout_index = next(
        i for i, step in enumerate(steps) if step.get("uses") == "actions/checkout@v4"
    )
    assert steps[checkout_index]["with"]["ref"] == "${{ inputs.sourceSha }}"
    assert all(
        "run" not in step or "git " not in step["run"]
        for step in steps[:checkout_index]
    )
    guard = steps[checkout_index + 1]["run"]
    assert 'test "${CONFIRMATION_PHRASE}" = "${EXPECTED_CONFIRMATION}"' in guard
    assert 'CURRENT_MAIN_SHA="$(git rev-parse origin/main)"' in guard
    assert 'git merge-base --is-ancestor "${SOURCE_SHA}" "${CURRENT_MAIN_SHA}"' in guard
    assert (
        'git diff --name-only "${SOURCE_SHA}" "${CURRENT_MAIN_SHA}" -- "${BUILD_INPUT_PATHS[@]}"'
        in guard
    )
    assert "SOURCE_BINDING=IMAGE_IDENTICAL_TO_MAIN" in guard
    assert 'test "${SOURCE_SHA}" = "$(git rev-parse HEAD)"' in guard
    assert '--image "${IMAGE}:${SOURCE_SHA}"' in scripts
    assert "--file services/ncd-portal/Dockerfile" in scripts
    upload = next(
        step for step in steps if step.get("uses") == "actions/upload-artifact@v4"
    )
    assert upload["with"]["if-no-files-found"] == "error"


def test_ncd_build_receipt_emitter_binds_digest_and_source(tmp_path, monkeypatch):
    import json

    import yaml

    with open(
        os.path.join(REPO_ROOT, ".github", "workflows", "deploy-ncd-portal.yml"),
        encoding="utf-8",
    ) as handle:
        workflow = yaml.load(handle, Loader=yaml.BaseLoader)
    script = next(
        step["run"]
        for step in workflow["jobs"]["build-only"]["steps"]
        if step["name"] == "Resolve immutable digest and emit receipt"
    )
    emitter = script.split("python - <<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
    receipt_path = tmp_path / "receipt.json"
    values = {
        "IMAGE_DIGEST": "sha256:" + "a" * 64,
        "SOURCE_SHA": "b" * 40,
        "ACR_LOGIN_SERVER": "registry.example.invalid",
        "IMAGE": "korenet/ncd-portal",
        "GITHUB_RUN_ID": "test-run",
        "RECEIPT_PATH": str(receipt_path),
        "SOURCE_BINDING": "CURRENT_MAIN",
        "CURRENT_MAIN_SHA": "b" * 40,
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    exec(compile(emitter, "ncd-build-receipt", "exec"), {})
    receipt = json.loads(receipt_path.read_text())
    assert (
        receipt["image"]
        == "registry.example.invalid/korenet/ncd-portal@" + values["IMAGE_DIGEST"]
    )
    assert receipt["sourceSha"] == values["SOURCE_SHA"]
    assert receipt["sourceBinding"] == values["SOURCE_BINDING"]
    assert receipt["workflowRunId"] == "test-run"
    assert receipt["correlationId"] == "github-actions:test-run"
    assert receipt["causationId"] == values["SOURCE_SHA"]
    assert receipt["deploymentPerformed"] is False
    assert receipt["movesMoney"] is False


def test_korenation_logo_and_seal_are_served_and_packaged():
    from pathlib import Path

    from flask import Flask, jsonify, send_file

    source = Path(NCD_PORTAL_DIR, "app.py").read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    function = next(
        item
        for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "portal_branding_asset"
    )
    function.decorator_list = []
    namespace = {
        "os": os,
        "_PORTAL_DIR": NCD_PORTAL_DIR,
        "_REPO_ROOT": REPO_ROOT,
        "send_file": send_file,
        "jsonify": jsonify,
    }
    exec(
        compile(ast.Module(body=[function], type_ignores=[]), "branding-route", "exec"),
        namespace,
    )
    application = Flask("branding-test")
    application.add_url_rule(
        "/static/branding/<filename>", view_func=namespace["portal_branding_asset"]
    )
    client = application.test_client()
    dockerfile = Path(NCD_PORTAL_DIR, "Dockerfile").read_text()
    for filename in ("korenation_seal.png", "korelation_logo.png"):
        response = client.get("/static/branding/" + filename)
        assert response.status_code == 200
        assert response.mimetype == "image/png"
        assert (
            response.data
            == Path(REPO_ROOT, "assets", "branding", filename).read_bytes()
        )
        assert "assets/branding/" + filename in dockerfile
        assert "/static/branding/" + filename in source
    assert client.get("/static/branding/app.py").status_code == 404
    assert client.get("/static/branding/..%2Fapp.py").status_code == 404
    namespace["_PORTAL_DIR"] = namespace["_REPO_ROOT"] = "missing-branding-test-root"
    assert client.get("/static/branding/korelation_logo.png").status_code == 404


def test_ncd_sidecar_binds_its_own_readiness_port():
    import yaml

    with open(os.path.join(NCD_PORTAL_DIR, "k8s.yaml"), encoding="utf-8-sig") as handle:
        resources = list(yaml.safe_load_all(handle))
    workload = next(
        resource
        for resource in resources
        if resource and resource.get("kind") == "StatefulSet"
    )
    containers = {
        container["name"]: container
        for container in workload["spec"]["template"]["spec"]["containers"]
    }
    sidecar = containers["african-ai-sidecar"]
    assert sidecar["command"] == ["gunicorn"]
    arguments = sidecar["args"]
    port = next(
        entry["containerPort"]
        for entry in sidecar["ports"]
        if entry["name"] == "african-ai"
    )
    assert arguments[arguments.index("--bind") + 1] == f"0.0.0.0:{port}"
    assert arguments[-1] == "app:app"
    assert sidecar["readinessProbe"]["tcpSocket"]["port"] == "african-ai"
    assert next(
        entry["value"] for entry in sidecar["env"] if entry["name"] == "PORT"
    ) == str(port)
    assert all(
        entry["containerPort"] != port for entry in containers["ncd-portal"]["ports"]
    )


@pytest.mark.parametrize("filename", ["app.py", "_portal.js", "_portal_runtime.js"])
def test_save_error_formatter_exposes_requirements_and_correlation(filename):
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary unavailable")
    with open(os.path.join(NCD_PORTAL_DIR, filename), encoding="utf-8-sig") as handle:
        source = handle.read()
    match = re.search(r"function ncdSaveError\(result\) \{.*?\n\}", source, re.S)
    assert match
    parser = re.search(
        r"async function ncdSaveResponse\(response\) \{.*?\n\}", source, re.S
    )
    assert parser
    scenario = """
const assert = require('node:assert/strict');
const blocked = ncdSaveError({message:'Validation failed', missing:['Funding Evidence','Euroclear Verification'], correlationId:'NCD-TEST'});
assert.match(blocked, /Funding Evidence/);
assert.match(blocked, /Euroclear Verification/);
assert.match(blocked, /NCD-TEST/);
assert.doesNotMatch(ncdSaveError({message:{expectedRecordCount:1}}), /object Object/);
assert.doesNotMatch(ncdSaveError({}), /Unknown error/);
assert.match(ncdSaveError({validationResults:{cinsMatchesIsinCountry:false}}), /CINS matching the ISIN country/);
assert.doesNotMatch(ncdSaveError({validationResults:{crossRecordImpactDetected:false,cinsRequired:false}}), /Requirements/);
const authoritative = ncdSaveError({validationResults:{cinsMatchesIsinCountry:false,fundsEvidenceLinked:false,failedChecks:['fundsEvidenceLinked']}});
assert.match(authoritative, /Funding Evidence/);
assert.doesNotMatch(authoritative, /CINS/);
assert.doesNotMatch(ncdSaveError({validationResults:{cinsMatchesIsinCountry:false,failedChecks:[]}}), /Requirements/);
assert.match(ncdSaveError({validationResults:{fundsEvidenceLinked:false,failedChecks:null}}), /Funding Evidence/);
assert.doesNotMatch(ncdSaveError({missing:[],validationResults:{fundsEvidenceLinked:false,failedChecks:['fundsEvidenceLinked']}}), /Requirements/);
(async () => {
    const response = {status:502,ok:false,headers:{get:()=> 'NCD-PROXY'},json:async()=>{throw new Error('HTML response');}};
    const parsed = await ncdSaveResponse(response);
    assert.equal(parsed.success, false);
    assert.match(ncdSaveError(parsed), /HTTP 502/);
    assert.match(ncdSaveError(parsed), /NCD-PROXY/);
    for (const body of [{success:'false'}, {success:'true'}, {success:1}, {status:'SUCCESS'}, {success:true,status:'BLOCKED'}]) {
        const outcome = await ncdSaveResponse({ok:true,status:200,headers:{get:()=> 'NCD-TEST'},json:async()=>body});
        assert.equal(outcome.success,false);
    }
    const valid = await ncdSaveResponse({ok:true,status:200,headers:{get:()=>null},json:async()=>({success:true})});
    assert.equal(valid.success,true);
    const warnings = [];
    globalThis.alert = message => warnings.push(message);
    const saved = await ncdSaveResponse({ok:true,status:200,headers:{get:()=> 'NCD-WARNING'},json:async()=>({success:true,warnings:[null,{}, {message:'Audit recording failed; do not resubmit.'}]})});
    assert.equal(saved.success,true);
    assert.equal(warnings.length,1);
    assert.match(warnings[0], /do not resubmit/);
    assert.match(warnings[0], /NCD-WARNING/);
    const failure = await ncdSaveResponse({ok:false,status:409,headers:{get:()=> 'NCD-TEST'},json:async()=>({success:true})});
    assert.equal(failure.success,false);
})().catch(error => {process.stderr.write(String(error));process.exitCode=1;});
"""
    result = subprocess.run(
        [node, "-e", parser.group(0) + match.group(0) + scenario],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    for function in ("saveInstrument", "saveDeposit"):
        body = re.search(
            r"async function " + function + r"\(\) \{.*?\n\}", source, re.S
        )
        assert body and "ncdSaveError(result)" in body.group(0)
        assert "Unknown error" not in body.group(0)


@pytest.mark.parametrize("filename", ["app.py", "_portal.js", "_portal_runtime.js"])
def test_failed_identifier_search_never_submits_save(filename):
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary unavailable")
    with open(os.path.join(NCD_PORTAL_DIR, filename), encoding="utf-8-sig") as handle:
        source = handle.read()
    if filename == "app.py":
        source = next(
            item.value
            for item in ast.walk(ast.parse(source))
            if isinstance(item, ast.Constant)
            and isinstance(item.value, str)
            and "async function saveInstrument()" in item.value
        )
    helpers = []
    for name in ("ncdSaveResponse", "ncdSaveError", "saveInstrument"):
        match = re.search(
            r"(?:async )?function " + name + r"\([^)]*\) \{.*?\n\}", source, re.S
        )
        assert match
        helpers.append(match.group(0))
    scenario = """
const assert = require('node:assert/strict');
const _editingNcdId = 'TEST-NCD';
const _editingInstrument = {isin:'US0378331005',cusip:'037833100',cins:'',instrument_type:'NCD'};
const button = {disabled:false,textContent:'SAVE CHANGES'};
const document = {querySelector:()=>button,getElementById:id=>id==='edit-isin'?{value:'US5949181045'}:null};
const _editChecked = ()=>true;
const collectEditIdentifierPayload = ()=>({});
const alerts = [];
const alert = message=>alerts.push(message);
const closeEditModal = ()=>{throw new Error('Unexpected modal close');};
const loadRegistry = ()=>{throw new Error('Unexpected registry refresh');};
let calls = [];
let searchResponse;
const fetch = async (url,options)=>{calls.push({url,options});assert(!options,'No mutation allowed');return searchResponse;};
(async()=>{
    for (const kind of ['http','malformed','blocked']) {
        calls = []; alerts.length = 0;
        searchResponse = {ok:kind!=='http',status:kind==='http'?503:200,headers:{get:()=> 'SEARCH-CORRELATION'},json:async()=>{
            if(kind==='malformed') throw new Error('HTML response');
            return {success:false,status:'BLOCKED',message:'Identifier search unavailable'};
        }};
        await saveInstrument();
        assert.equal(calls.length,1);
        assert.match(calls[0].url,/^\\/api\\/identifiers\\/search/);
        assert.equal(alerts.length,1);
        assert.match(alerts[0],/SEARCH-CORRELATION/);
        assert.equal(button.disabled,false);
    }
})().catch(error=>{process.stderr.write(String(error));process.exitCode=1;});
"""
    result = subprocess.run(
        [node, "-e", "\n".join(helpers) + scenario],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("filename", ["app.py", "_portal.js", "_portal_runtime.js"])
def test_mapping_ui_actions_are_version_bound(filename):
    with open(os.path.join(NCD_PORTAL_DIR, filename), encoding="utf-8-sig") as handle:
        source = handle.read()
    if filename == "app.py":
        literals = [
            item.value
            for item in ast.walk(ast.parse(source))
            if isinstance(item, ast.Constant) and isinstance(item.value, str)
        ]
        source = next(
            value for value in literals if "function renderEvidenceMapping" in value
        )
    helpers = []
    for name in (
        "renderEvidenceMapping",
        "loadEvidenceMapping",
        "submitEvidenceMapping",
    ):
        match = re.search(
            r"(?:async )?function " + name + r"\([^)]*\) \{.*?\n\}", source, re.S
        )
        assert match
        helpers.append(match.group(0))
    scenario = """
const assert = require('node:assert/strict');
let _editingNcdId = 'NCD-1';
let _editingInstrument = {evidence_mapping:{version:3,status:'PENDING_REVIEW',connector_id:'BANK',provider_transaction_id:'TX-1',settlement_id:'SET-1'}};
const inputs = {'edit-connector_id':{value:'BANK'},'edit-provider_transaction_id':{value:'TX-1'},'edit-settlement_id':{value:'SET-1'}};
const panel = {querySelectorAll:()=>[],innerHTML:''};
const document = {getElementById:id=>id==='edit-evidence-mapping'?panel:inputs[id]};
const escHtml = value=>String(value).replaceAll('<','&lt;');
const _editInp = (field,label,type,record)=>label;
const confirm = ()=>true;
const alert = ()=>{};
const loadRegistry = ()=>{};
const ncdSaveResponse = async response=>response;
const ncdSaveError = value=>value.message;
const calls = [];
let fetch = async (url,options)=>{calls.push(JSON.parse(options.body));return {success:true,mapping:{..._editingInstrument.evidence_mapping,status:'APPROVED',version:4}};};
(async()=>{
assert.match(renderEvidenceMapping(_editingInstrument), /UNVERIFIED/);
assert.match(renderEvidenceMapping(_editingInstrument), /Approve Mapping/);
_editingInstrument.evidence_mapping.verification_status = 'VERIFIED';
_editingInstrument.evidence_assessment = {mappingVersion:3,reviewReadyForVerification:false,blockingChecks:['<untrusted>']};
assert.match(renderEvidenceMapping(_editingInstrument), /Provider: UNVERIFIED/);
assert.match(renderEvidenceMapping(_editingInstrument), /Registry readiness: NOT DETERMINED/);
assert.match(renderEvidenceMapping(_editingInstrument), /&lt;untrusted>/);
_editingInstrument.evidence_assessment.mappingVersion = 2;
assert.doesNotMatch(renderEvidenceMapping(_editingInstrument), /Review checks:/);
await submitEvidenceMapping('approve');
assert.deepEqual(calls[0],{action:'approve',expected_version:3});
inputs['edit-connector_id'].value='OTHER';
await submitEvidenceMapping('approve');
assert.equal(calls.length,1);
await submitEvidenceMapping('propose');
assert.equal(calls[1].connector_id,'OTHER');
assert.equal(calls[1].expected_version,4);
assert(!('verification_status' in calls[1]));
fetch = async (url, options)=>{
    assert.equal(url, '/api/instruments/NCD-1/evidence-mapping');
    assert.equal(options.cache, 'no-store');
    return {success:true,mapping:{version:5,status:'PENDING_REVIEW'},assessment:{mappingVersion:5,reviewReadyForVerification:false,blockingChecks:['mappingApproved']}};
};
await loadEvidenceMapping();
assert.equal(_editingInstrument.evidence_mapping.version, 5);
assert.match(panel.innerHTML, /mappingApproved/);
fetch = async ()=>{throw new Error('unavailable');};
await loadEvidenceMapping();
assert.match(panel.textContent, /Evidence assessment unavailable/);
assert.equal(_editingInstrument.evidence_assessment, undefined);
let complete;
fetch = ()=>new Promise(resolve=>{complete=resolve;});
const loading = loadEvidenceMapping();
const otherInstrument = {evidence_mapping:{version:8,status:'PENDING_REVIEW'}};
_editingInstrument = otherInstrument;
_editingNcdId = 'NCD-2';
complete({success:true,mapping:{version:6},assessment:{mappingVersion:6}});
await loading;
assert.equal(otherInstrument.evidence_mapping.version, 8);
const posting = submitEvidenceMapping('propose');
_editingInstrument = {evidence_mapping:{version:20}};
_editingNcdId = 'NCD-3';
complete({success:true,mapping:{version:9},assessment:{mappingVersion:9}});
await posting;
assert.equal(_editingInstrument.evidence_mapping.version, 20);
})().catch(error=>{process.stderr.write(String(error));process.exitCode=1;});
"""
    node = shutil.which("node")
    if not node:
        pytest.skip("node unavailable")
    result = subprocess.run(
        [node, "-e", "\n".join(helpers) + scenario],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_complete_embedded_portal_script_parses_without_startup(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary unavailable")
    with open(os.path.join(NCD_PORTAL_DIR, "app.py"), encoding="utf-8-sig") as handle:
        tree = ast.parse(handle.read())
    templates = [
        item.value
        for item in ast.walk(tree)
        if isinstance(item, ast.Constant)
        and isinstance(item.value, str)
        and "function renderEvidenceMapping" in item.value
        and "<script>" in item.value
    ]
    assert len(templates) == 1
    scripts = re.findall(r"<script>(.*?)</script>", templates[0], re.S)
    assert scripts
    for index, body in enumerate(scripts):
        script = tmp_path / f"portal-{index}.js"
        script.write_text(body, encoding="utf-8")
        result = subprocess.run(
            [node, "--check", str(script)], capture_output=True, text=True, timeout=30
        )
        assert result.returncode == 0, result.stderr


@pytest.fixture(scope="module")
def ncd_app(tmp_path_factory):
    """Import services/ncd-portal/app.py as a Flask app fixture.

    The hyphen in the directory name prevents normal package import, so we
    load it explicitly from the file path. ``/data`` is created on import,
    so make sure it exists and is writable.
    """
    import secrets

    data_dir = tmp_path_factory.mktemp("ncd-html-data")
    os.makedirs(data_dir / "packs" / "cis_uploads", exist_ok=True)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATA_DIR", str(data_dir))
        patch.setenv("AUTH_SESSION_SECRET", secrets.token_urlsafe(32))
        patch.setenv("AUTH_BYPASS_PATHS", "/,/auth,/static,/api,/health,/ready")
        patch.setenv("NCD_PERSISTENCE_TEST_MODE", "true")
        patch.delenv("NCD_SQL_WRITER_CONNECTION_STRING", raising=False)
        patch.delenv("NCD_EVENT_OUTBOX_ENABLED", raising=False)
        patch.syspath_prepend(NCD_PORTAL_DIR)
        spec = importlib.util.spec_from_file_location(
            "ncd_portal_app", os.path.join(NCD_PORTAL_DIR, "app.py")
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        yield module.app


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
    with tempfile.NamedTemporaryFile(
        "w", suffix=".js", delete=False, encoding="utf-8"
    ) as tmp:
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
    match = re.search(
        r"async function repairIdentifiers\(encodedId\) \{.*?\n\}", script, re.S
    )
    assert match
    scenario = (
        """
const assert = require('node:assert/strict');
const _registryData = [{ncd_id:'TEST-REPAIR',identifiers_locked:LOCKED,include_euroclear:true}];
const answers = ['Correct inconsistent identifiers', 'REPAIR IDENTIFIERS TEST-REPAIR'];
const prompt = () => answers.shift();
const confirm = () => true;
const alert = () => {};
let submitted;
const fetch = async (url, options) => { submitted={url, body:JSON.parse(options.body)}; return {json:async()=>({success:true,isin:'TEST'})}; };
const loadRegistry = () => {};
"""
        + match.group(0)
        + """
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
    )
    scenario = scenario.replace("LOCKED", str(locked).lower())
    result = subprocess.run(
        [node, "-e", scenario], capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    assert 'disabled title="Identifiers locked"' not in script


@pytest.mark.parametrize("locked", [True, False])
def test_repair_visible_in_register_and_edit_dialog(ncd_app, locked):
    node = shutil.which("node")
    if not node:
        pytest.skip("node binary unavailable")
    script = _script_body(_rendered_html(ncd_app))
    functions = []
    for name in (
        "escHtml",
        "_regOnclick",
        "detailButton",
        "renderRegistry",
        "_editIdRow",
    ):
        match = re.search(r"function " + name + r"\([^\n]*\) \{.*?\n\}", script, re.S)
        assert match, name
        functions.append(match.group(0))
    scenario = (
        """
const assert = require('node:assert/strict');
const wrap = {innerHTML:''};
const document = {getElementById:()=>wrap};
const _registryData = [];
let instrumentDetailRows = [];
const _instrTypeLabels = {}, _instrBadge = {};
const packAgeSeconds = () => 0;
const enhanceAllGrids = () => {};
const syncRegistryGlobalFilter = () => {};
const _editSafeVal = value => value || '';
"""
        + "\n".join(functions)
        + r"""
const record = {ncd_id:'TEST-REPAIR', identifiers_locked:LOCKED, sovereign_certified:LOCKED};
renderRegistry([record]);
assert.match(wrap.innerHTML, /onclick="repairIdentifiers\('TEST-REPAIR'\)"/);
const row = _editIdRow('isin','ISIN',record,LOCKED);
const button = row.match(/<button[^>]*onclick="editRepairIdentifiers\(\)"[^>]*>/);
assert.ok(button);
assert.ok(!button[0].includes('disabled'));
"""
    )
    result = subprocess.run(
        [node, "-e", scenario.replace("LOCKED", str(locked).lower())],
        capture_output=True,
        text=True,
        timeout=30,
    )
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


def test_health_service_name_satisfies_ncd_rollout_verifier(monkeypatch):
    """/health serviceName is a deployment contract, not a branding surface.

    The NCD rollout verifier requires serviceName to contain "ncd-portal" and
    rolls back when it does not. register_auth slugifies its display name into
    that field, so rebranding would silently fail every rollout with a healthy
    image - the failure CRM took four rollbacks to diagnose.
    """
    from flask import Flask

    # Portals ship several korenet_auth copies; a bare import resolves to
    # whichever a previous test cached, so load NCD's by explicit path.
    spec = importlib.util.spec_from_file_location(
        "ncd_pin_korenet_auth", os.path.join(NCD_PORTAL_DIR, "korenet_auth.py")
    )
    korenet_auth = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(korenet_auth)

    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-only-shared-secret")
    app = Flask(__name__)
    korenet_auth.register_auth(
        app,
        service_name="NCD Portal - ncd.korenet.cloud",
        observability_service="ncd-portal",
    )
    payload = app.test_client().get("/health").get_json()
    service = payload.get("serviceName") or payload.get("service")
    assert payload["status"] == "healthy"
    assert isinstance(service, str)
    assert (
        "ncd-portal" in service.lower()
    ), f"serviceName {service!r} would fail the NCD rollout verifier"

    # Without the pin a display rename silently breaks the contract.
    unpinned = Flask(__name__)
    korenet_auth.register_auth(unpinned, service_name="KoreNation Sovereign NCD")
    drifted = unpinned.test_client().get("/health").get_json().get("serviceName", "")
    assert "ncd-portal" not in drifted.lower()

    with open(os.path.join(NCD_PORTAL_DIR, "app.py"), encoding="utf-8") as handle:
        assert 'observability_service="ncd-portal"' in handle.read()


def test_certified_instruments_do_not_offer_an_unlock_that_always_fails(ncd_app):
    """Unlock 403s on any certified instrument, so it must not be offered as one.

    Every instrument in the live register is certified, which made the active
    button a guaranteed dead end: it collected a reason and an exact
    confirmation phrase before the server refused it.
    """
    script = _script_body(_rendered_html(ncd_app))
    unlock_choice = re.search(
        r"\(!m\.sovereign_certified && m\.status !== 'CERTIFIED'\s*"
        r"\?\s*'<button[^\n]*?unlockIdentifiers[^\n]*?'\s*"
        r":\s*'<button[^\n]*?disabled[^\n]*?'\)",
        script,
        re.S,
    )
    assert (
        unlock_choice
    ), "Unlock must be gated on certification like the Certify button"

    certified_branch = unlock_choice.group(0).split(":", 1)[1]
    assert "unlockIdentifiers" not in certified_branch
    assert "Repair" in certified_branch, "the disabled button must name the real route"
    assert "do not require unlocking" in certified_branch

    # Repair stays reachable for every row - it is the supported path.
    assert "repairIdentifiers" in script
