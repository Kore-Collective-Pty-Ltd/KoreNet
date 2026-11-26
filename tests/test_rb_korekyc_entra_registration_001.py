import copy
import importlib.util
import json
from pathlib import Path
from uuid import uuid4

import pytest

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location(
    "rb_korekyc_entra_registration_001",
    ROOT / "Scripts" / "rb_korekyc_entra_registration_001.py",
)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)
PROVISIONING_ID = "c5761905-d5ba-4558-bec8-604215d78b09"
API_APP_ID = "93a89b53-dcb0-4f50-98be-c8b1f480ee12"


def parameters(**changes):
    return {
        "tenantId": runbook.TENANT_ID,
        "provisioningId": PROVISIONING_ID,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": runbook.ACTION,
            "verificationOnly": False,
        },
        **changes,
    }


@pytest.mark.parametrize(
    "change",
    [
        {"tenantId": "other"},
        {"execute": "true"},
        {"provisioningId": "../escape"},
        {"executionIntentObject": {}},
        {"users": ["somebody"]},
        {"clientSecret": "forbidden"},
        {
            "executionIntentObject": {
                "runbookId": runbook.RUNBOOK_ID,
                "requestedAction": runbook.ACTION,
                "verificationOnly": 0,
            }
        },
    ],
)
def test_rejects_scope_expansion(change):
    with pytest.raises(runbook.RunbookError):
        runbook.validate_parameters(parameters(**change))


def test_parameters_default_to_dry_run():
    runbook.validate_parameters(parameters())
    runbook.validate_parameters(parameters(execute=True))


def test_payloads_only_define_dedicated_delegated_access():
    api = runbook.application_body("api", "test-marker")
    client = runbook.application_body("client", "test-marker", API_APP_ID)
    assert api["api"]["requestedAccessTokenVersion"] == 2
    assert api["api"]["preAuthorizedApplications"] == []
    assert api["api"]["oauth2PermissionScopes"][0]["type"] == "Admin"
    assert all(role["allowedMemberTypes"] == ["User"] for role in api["appRoles"])
    assert client["spa"]["redirectUris"] == [runbook.WEB_CALLBACK]
    assert client["publicClient"]["redirectUris"] == [runbook.NATIVE_CALLBACK]
    assert client["requiredResourceAccess"] == [
        {
            "resourceAppId": API_APP_ID,
            "resourceAccess": [{"id": runbook.SCOPE_ID, "type": "Scope"}],
        }
    ]
    for body in (api, client):
        assert body["passwordCredentials"] == body["keyCredentials"] == []
        assert body["signInAudience"] == "AzureADMyOrg"
        assert not any(body["web"]["implicitGrantSettings"].values())


class FakeGraph:
    def __init__(self):
        self.objects = {"applications": {}, "servicePrincipals": {}}
        self.writes = []
        self.fail_after_create = False
        self.hide = False
        self.grants = False

    def collection(self, route):
        if self.hide:
            return []
        if "/appRole" in route or route.startswith("/oauth2PermissionGrants"):
            return [{"id": "unexpected-grant"}] if self.grants else []
        from urllib.parse import parse_qs, urlsplit

        parsed = urlsplit(route)
        field, value = parse_qs(parsed.query)["$filter"][0].split(" eq ")
        return [
            copy.deepcopy(item)
            for item in self.objects[parsed.path[1:]].values()
            if item.get(field) == value.strip("'")
        ]

    def request(self, method, route, body=None):
        segments = route.split("?")[0].strip("/").split("/")
        collection = segments[0]
        if method == "POST":
            self.writes.append((method, route, copy.deepcopy(body)))
            identifier = str(uuid4())
            item = {**copy.deepcopy(body), "id": identifier}
            if collection == "applications":
                item.update(appId=str(uuid4()), identifierUris=[])
            else:
                item.update(
                    appOwnerOrganizationId=runbook.TENANT_ID,
                    servicePrincipalType="Application",
                    passwordCredentials=[],
                    keyCredentials=[],
                )
            self.objects[collection][identifier] = item
            if self.fail_after_create:
                self.fail_after_create = False
                raise runbook.RunbookError("Unknown POST outcome")
            return copy.deepcopy(item)
        item = self.objects[collection][segments[1]]
        if method == "PATCH":
            self.writes.append((method, route, copy.deepcopy(body)))
            item.update(body)
            return {}
        assert method == "GET"
        return copy.deepcopy(item)


def execute(graph, directory):
    with runbook.journal(directory, PROVISIONING_ID) as state:
        return runbook.provision(graph, state, PROVISIONING_ID, PROVISIONING_ID)


def test_complete_registration_repeats_without_writes(tmp_path):
    graph = FakeGraph()
    result = execute(graph, tmp_path)
    assert result["status"] == "REGISTERED_ACCESS_DISABLED"
    assert result["assignmentsPerformed"] is result["consentGranted"] is False
    assert len(graph.writes) == 5
    assert execute(graph, tmp_path) == result
    assert len(graph.writes) == 5
    assert all(
        not item["accountEnabled"] and item["appRoleAssignmentRequired"]
        for item in graph.objects["servicePrincipals"].values()
    )


def test_unknown_create_recovers_by_owned_readback_without_duplicate(tmp_path):
    graph = FakeGraph()
    graph.fail_after_create = True
    with pytest.raises(runbook.RunbookError, match="Unknown POST"):
        execute(graph, tmp_path)
    result = execute(graph, tmp_path)
    assert result["status"] == "REGISTERED_ACCESS_DISABLED"
    assert len(graph.writes) == 5


def test_unknown_create_with_no_visible_object_never_reposts(tmp_path):
    graph = FakeGraph()
    graph.fail_after_create = True
    with pytest.raises(runbook.RunbookError):
        execute(graph, tmp_path)
    graph.hide = True
    with pytest.raises(runbook.RunbookError, match="refusing another POST"):
        execute(graph, tmp_path)
    assert len(graph.writes) == 1


def test_preexisting_same_name_is_not_adopted_or_mutated(tmp_path):
    graph = FakeGraph()
    graph.request("POST", "/applications", runbook.application_body("api", "unowned"))
    graph.writes.clear()
    with pytest.raises(runbook.RunbookError, match="unowned"):
        execute(graph, tmp_path)
    assert graph.writes == []


def test_journal_rejects_concurrent_writer_and_different_intent(tmp_path):
    with runbook.journal(tmp_path, PROVISIONING_ID):
        with pytest.raises(runbook.RunbookError, match="busy"):
            with runbook.journal(tmp_path, PROVISIONING_ID):
                pytest.fail("Concurrent writer entered")
    with pytest.raises(runbook.RunbookError, match="different provisioning"):
        with runbook.journal(tmp_path, str(uuid4())):
            pytest.fail("Different intent reused journal")


def test_drift_or_assignments_fail_without_repair(tmp_path):
    graph = FakeGraph()
    execute(graph, tmp_path)
    before = len(graph.writes)
    graph.grants = True
    with pytest.raises(runbook.RunbookError, match="Assignments"):
        execute(graph, tmp_path)
    graph.grants = False
    next(iter(graph.objects["applications"].values()))["passwordCredentials"] = [
        {"keyId": str(uuid4())}
    ]
    with pytest.raises(runbook.RunbookError, match="read-back"):
        execute(graph, tmp_path)
    assert len(graph.writes) == before


def test_main_disabled_before_credentials(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.CONFIRMATION)
    monkeypatch.delenv("RUNBOOK_DISABLE_KOREKYC_ENTRA_REGISTRATION", raising=False)
    monkeypatch.setattr(
        runbook, "acquire_token", lambda: pytest.fail("Credential acquired")
    )
    with pytest.raises(runbook.RunbookError, match="disabled"):
        runbook.main()


def test_main_dry_run_has_no_writes_or_journal(monkeypatch, tmp_path):
    graph = FakeGraph()
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.CONFIRMATION)
    monkeypatch.setenv("KORENET_CORRELATION_ID", PROVISIONING_ID)
    monkeypatch.setenv("RUNBOOK_DISABLE_KOREKYC_ENTRA_REGISTRATION", "false")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters()))
    monkeypatch.setenv("KOREKYC_REGISTRATION_STATE_DIRECTORY", str(tmp_path))
    monkeypatch.setattr(runbook, "acquire_token", lambda: "synthetic-token")
    monkeypatch.setattr(runbook, "Graph", lambda *_args: graph)
    assert runbook.main() == 0
    assert graph.writes == []
    assert list(tmp_path.iterdir()) == []


def test_executor_registration_and_image_keep_candidate_disabled():
    source = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    start = source.index("runbookId: KOREKYC_ENTRA_REGISTRATION_RUNBOOK_ID")
    registration = source[start : source.index("\n  },", start)]
    for required in (
        "parseBooleanEnv('RUNBOOK_DISABLE_KOREKYC_ENTRA_REGISTRATION', true)",
        "directExecutionSupported: false",
        "pnrPreflightRequired: true",
        "approvalEnvelopeRequired: true",
        "executionIntentRequired: true",
        "registrationStatus: 'PENDING_IMPLEMENTATION'",
    ):
        assert required in registration
    start = source.index(
        "} else if (runbookId === KOREKYC_ENTRA_REGISTRATION_RUNBOOK_ID)"
    )
    dispatch = source[
        start : source.index(
            "} else if (runbookId === PORTAL_AAD_CALLBACKS_RUNBOOK_ID)", start
        )
    ]
    assert "await dispatchSimplePythonRunbookAsync(" in dispatch
    assert "'Scripts', 'rb_korekyc_entra_registration_001.py'" in dispatch
    assert "'korenet-infrastructure-errors'" in dispatch
    assert "RUNBOOK_EXECUTION_FAILED" in dispatch
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    manifest = (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt").read_text(
        encoding="utf-8"
    )
    stager = (ROOT / "Scripts/deploy/stage-runbook-executor-context.ps1").read_text(
        encoding="utf-8"
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for file in (
        "Scripts/rb_korekyc_entra_registration_001.py",
        "config/runbooks/RB-KOREKYC-ENTRA-REGISTRATION-001.yaml",
    ):
        assert f"{file}|{file}" in manifest.splitlines()
        assert f'Copy-RepoPath "{file}"' in stager
        assert (ROOT / file).exists()


@pytest.mark.parametrize("applied", [False, True])
def test_unknown_uri_patch_is_reconciled_not_repeated(tmp_path, applied):
    graph = FakeGraph()
    original = graph.request

    def uncertain(method, route, body=None):
        if method == "PATCH":
            if applied:
                original(method, route, body)
            else:
                graph.writes.append((method, route, body))
            raise runbook.RunbookError("Unknown PATCH outcome")
        return original(method, route, body)

    graph.request = uncertain
    with pytest.raises(runbook.RunbookError, match="Unknown PATCH"):
        execute(graph, tmp_path)
    graph.request = original
    if applied:
        assert execute(graph, tmp_path)["status"] == "REGISTERED_ACCESS_DISABLED"
    else:
        with pytest.raises(runbook.RunbookError, match="unresolved PATCH"):
            execute(graph, tmp_path)
    assert len([write for write in graph.writes if write[0] == "PATCH"]) == 1


def test_corrupt_journal_stops_before_graph_writes(tmp_path):
    graph = FakeGraph()
    with runbook.journal(tmp_path, PROVISIONING_ID) as state:
        state.execute(
            "INSERT INTO checkpoint(name, value) VALUES (?, ?)", ("api", "not-json")
        )
        state.commit()
    with pytest.raises(json.JSONDecodeError):
        execute(graph, tmp_path)
    assert graph.writes == []


def test_pagination_is_complete_and_rejects_external_links(monkeypatch):
    graph = runbook.Graph("synthetic", PROVISIONING_ID)
    responses = iter(
        [
            {
                "value": [{"id": "first"}],
                "@odata.nextLink": "https://graph.microsoft.com/v1.0/applications?$skiptoken=next",
            },
            {"value": [{"id": "second"}]},
        ]
    )
    monkeypatch.setattr(graph, "request", lambda *_args: next(responses))
    assert graph.collection("/applications") == [{"id": "first"}, {"id": "second"}]
    monkeypatch.setattr(
        graph,
        "request",
        lambda *_args: {
            "value": [],
            "@odata.nextLink": "https://example.invalid/token",
        },
    )
    with pytest.raises(runbook.RunbookError, match="Untrusted"):
        graph.collection("/applications")
    assert (
        runbook.NoRedirect().redirect_request(
            None, None, 302, None, None, "https://example.invalid"
        )
        is None
    )


def test_http_failure_never_logs_response_or_token(monkeypatch):
    import io
    import urllib.error

    graph = runbook.Graph("must-not-appear", PROVISIONING_ID)

    def denied(*_args, **_kwargs):
        raise urllib.error.HTTPError(
            "https://graph.microsoft.com",
            403,
            "unsafe detail",
            {},
            io.BytesIO(b"private-response"),
        )

    monkeypatch.setattr(graph.opener, "open", denied)
    with pytest.raises(runbook.RunbookError) as failure:
        graph.request("POST", "/applications", {})
    assert str(failure.value) == "Graph HTTP 403; reconcile any pending write"


def test_readback_drift_prevents_additional_creates(tmp_path):
    graph = FakeGraph()
    original = graph.request

    def drift(method, route, body=None):
        response = original(method, route, body)
        if method == "GET":
            response["signInAudience"] = "AzureADMultipleOrgs"
        return response

    graph.request = drift
    with pytest.raises(runbook.RunbookError, match="read-back"):
        execute(graph, tmp_path)
    assert len(graph.writes) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("KORENET_RUNBOOK_ID", "other"),
        ("KORENET_CONFIRMATION_PHRASE", "continue"),
        ("KORENET_CORRELATION_ID", "not-a-uuid"),
        ("KORENET_RUNBOOK_PARAMETERS", "invalid-json"),
        ("KOREKYC_REGISTRATION_STATE_DIRECTORY", ""),
    ],
)
def test_context_failures_precede_credentials(monkeypatch, field, value):
    environment = {
        "KORENET_RUNBOOK_ID": runbook.RUNBOOK_ID,
        "KORENET_CONFIRMATION_PHRASE": runbook.CONFIRMATION,
        "KORENET_CORRELATION_ID": PROVISIONING_ID,
        "RUNBOOK_DISABLE_KOREKYC_ENTRA_REGISTRATION": "false",
        "KORENET_RUNBOOK_PARAMETERS": json.dumps(parameters(execute=True)),
        "KOREKYC_REGISTRATION_STATE_DIRECTORY": "unused",
    }
    for name, content in {**environment, field: value}.items():
        monkeypatch.setenv(name, content)
    monkeypatch.setattr(
        runbook,
        "acquire_token",
        lambda: pytest.fail("Acquired credentials before validation"),
    )
    with pytest.raises((runbook.RunbookError, ValueError)):
        runbook.main()
