"""Tests for the mcp-runbook-executor deploy guard stack.

Covers the two components added to prevent concurrent/invalid deployment
writes racing `deployment/mcp-runbook-executor`:

* Scripts/deploy/deploy_runbook_executor.py — digest validation, ACR
  resolution, Lease acquire/release, atomic image+env+lock-annotation patch.
* Infrastructure/executor-deploy-guard/main.py — the admission webhook's
  _validate decision tree.

All kubectl/az/HTTP surface is mocked; these tests never touch a cluster.
"""

import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

REPO = Path(__file__).resolve().parent.parent


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


deployer = _load(
    "deploy_runbook_executor", REPO / "Scripts/deploy/deploy_runbook_executor.py"
)
guard = _load(
    "executor_deploy_guard", REPO / "Infrastructure/executor-deploy-guard/main.py"
)

GOOD_DIGEST = "sha256:" + "ab" * 32
IMG = f"korenetsacr.azurecr.io/mcp/runbook-executor@{GOOD_DIGEST}"


def _cp(stdout="", rc=0, stderr=""):
    return subprocess.CompletedProcess([], rc, stdout=stdout, stderr=stderr)


# ---------------------------------------------------------------- deployer


class TestResolveImage:
    def test_full_digest_accepted_and_acr_checked(self):
        def fake_run(cmd, check=True, capture=True):
            return _cp(stdout=GOOD_DIGEST + "\n")

        with patch.object(deployer, "run", fake_run):
            out = deployer.resolve_image(IMG, "korenetsacr")
        assert out == IMG

    def test_truncated_digest_rejected(self):
        bad = f"mcp/runbook-executor@sha256:{ab if (ab := '3bda42f83a47') else ''}"
        with pytest.raises(SystemExit, match="not full sha256"):
            deployer.resolve_image(bad, "korenetsacr")

    def test_missing_ref_rejected(self):
        with pytest.raises(SystemExit, match="pass name:tag"):
            deployer.resolve_image("mcp/runbook-executor", "korenetsacr")

    def test_latest_rejected(self):
        with pytest.raises(SystemExit, match="latest"):
            deployer.resolve_image("mcp/runbook-executor:latest", "korenetsacr")

    def test_digest_not_in_acr_rejected(self):
        with patch.object(
            deployer, "run", lambda *a, **k: _cp(rc=1, stdout="", stderr="nf")
        ):
            with pytest.raises(SystemExit, match="not found in"):
                deployer.resolve_image(IMG, "korenetsacr")

    def test_tag_resolves_to_digest(self):
        with patch.object(
            deployer, "run", lambda *a, **k: _cp(stdout=GOOD_DIGEST + "\n")
        ):
            out = deployer.resolve_image("mcp/runbook-executor:v1.2.3", "korenetsacr")
        # Unqualified refs are pinned to the ACR host so kubelet never
        # falls back to docker.io (2d5efc5dcc, 9ae65e1b7b).
        assert out == f"korenetsacr.azurecr.io/mcp/runbook-executor@{GOOD_DIGEST}"

    def test_missing_tag_rejected(self):
        with patch.object(deployer, "run", lambda *a, **k: _cp(rc=1)):
            with pytest.raises(SystemExit, match="no ACR manifest"):
                deployer.resolve_image("mcp/runbook-executor:nope", "korenetsacr")


class TestApplyImageAndEnv:
    DEPLOYMENT = {
        "spec": {
            "template": {
                "spec": {
                    "containers": [
                        {
                            "name": "mcp-runbook-executor",
                            "image": "old@sha256:" + "cd" * 32,
                            "env": [
                                {"name": "KEEP_ME", "value": "stay"},
                                {"name": "OVERRIDE_ME", "value": "old"},
                            ],
                        }
                    ]
                }
            }
        }
    }

    def _run_and_capture(self):
        captured = {}

        def fake_run(cmd, check=True, capture=True):
            captured["patch"] = json.loads(cmd[cmd.index("-p") + 1])
            return _cp()

        with (
            patch.object(
                deployer,
                "kubectl_json",
                return_value=json.loads(json.dumps(self.DEPLOYMENT)),
            ),
            patch.object(deployer, "run", fake_run),
        ):
            deployer.apply_image_and_env(
                "korenet-copilot",
                "mcp-runbook-executor",
                IMG,
                {"OVERRIDE_ME": "new", "NEW_VAR": "yes"},
                "mcp-runbook-executor",
                "holder:abc",
            )
        return captured["patch"]

    def test_env_merge_preserves_unrelated_vars(self):
        env = self._run_and_capture()["spec"]["template"]["spec"]["containers"][0][
            "env"
        ]
        by_name = {e["name"]: e["value"] for e in env}
        assert by_name["KEEP_ME"] == "stay"  # untouched
        assert by_name["OVERRIDE_ME"] == "new"  # overridden
        assert by_name["NEW_VAR"] == "yes"  # added

    def test_patch_carries_lock_annotation_and_pin(self):
        patch = self._run_and_capture()
        assert (
            patch["metadata"]["annotations"]["deploy.korenet/lock-holder"]
            == "holder:abc"
        )
        assert patch["spec"]["template"]["spec"]["containers"][0]["image"] == IMG

    def test_unknown_container_refused(self):
        with patch.object(
            deployer,
            "kubectl_json",
            return_value=json.loads(json.dumps(self.DEPLOYMENT)),
        ):
            with pytest.raises(SystemExit, match="not in"):
                deployer.apply_image_and_env(
                    "korenet-copilot",
                    "mcp-runbook-executor",
                    IMG,
                    {},
                    "wrong-name",
                    "h",
                )


class TestLease:
    def _fresh_lease(self, holder="other", seconds_ago=0):
        renew = datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)
        return {
            "spec": {
                "holderIdentity": holder,
                "leaseDurationSeconds": 600,
                "renewTime": renew.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
            },
            "metadata": {"name": "l", "resourceVersion": "1"},
        }

    def test_acquire_creates_when_absent(self):
        calls = []

        def fake_run(cmd, check=True, capture=True):
            return _cp(rc=1, stderr="NotFound")  # get -> missing

        def fake_pipe(cmd, stdin_text):
            calls.append(stdin_text)
            return _cp()  # create -> ok

        with (
            patch.object(deployer, "run", fake_run),
            patch.object(deployer, "pipe", fake_pipe),
        ):
            lease = deployer.acquire_lease("ns", "me:s1")
        assert json.loads(calls[0])["spec"]["holderIdentity"] == "me:s1"
        assert lease["spec"]["holderIdentity"] == "me:s1"

    def test_acquire_reclaims_expired_lease(self):
        stale = self._fresh_lease(holder="dead-writer", seconds_ago=3600)
        got = {"n": 0}

        def fake_run(cmd, check=True, capture=True):
            got["n"] += 1
            return _cp(stdout=json.dumps(stale))

        def fake_pipe(cmd, stdin_text):
            return _cp()  # replace ok

        with (
            patch.object(deployer, "run", fake_run),
            patch.object(deployer, "pipe", fake_pipe),
        ):
            deployer.acquire_lease("ns", "me:s1")  # must not raise

    def test_acquire_refuses_live_foreign_holder(self):
        live = self._fresh_lease(holder="other:x", seconds_ago=5)

        def fake_run(cmd, check=True, capture=True):
            return _cp(stdout=json.dumps(live))

        clock = {"t": 1000.0}

        with (
            patch.object(deployer, "run", fake_run),
            patch.object(deployer.time, "time", lambda: clock["t"]),
            patch.object(
                deployer.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s)
            ),
        ):
            with pytest.raises(SystemExit, match="deploy lock is live"):
                with patch.object(deployer, "ACQUIRE_BUDGET_S", 20):
                    clock["t"] = 1000.0
                    deployer.acquire_lease("ns", "me:s1")

    def test_release_always_deletes(self):
        seen = []

        def fake_run(cmd, check=True, capture=True):
            seen.append(cmd)
            return _cp()

        with patch.object(deployer, "run", fake_run):
            deployer.release_lease("ns", "me:s1")
        assert "delete" in seen[0] and deployer.LEASE_NAME in seen[0]


class TestHolder:
    def test_default_holder_is_username_colon_session(self):
        whoami = {"status": {"userInfo": {"username": "masterclient"}}}
        with patch.object(
            deployer, "run", lambda *a, **k: _cp(stdout=json.dumps(whoami))
        ):
            holder = deployer.default_holder()
        user, _, session = holder.partition(":")
        assert user == "masterclient"
        assert len(session) == 8 and all(c in "0123456789abcdef" for c in session)

    def test_two_sessions_differ(self):
        with patch.object(deployer, "current_username", return_value="u"):
            assert deployer.default_holder() != deployer.default_holder()


# ---------------------------------------------------------------- webhook


def _deploy_obj(
    annotations=None, image=IMG, name="mcp-runbook-executor", ns="korenet-copilot"
):
    return {
        "metadata": {"name": name, "namespace": ns, "annotations": annotations or {}},
        "spec": {"template": {"spec": {"containers": [{"name": "c", "image": image}]}}},
    }


class TestGuardValidate:
    def test_other_deployments_pass_through(self):
        ok, _ = guard._validate(_deploy_obj(name="someone-else"))
        assert ok

    def test_bad_image_denied_before_lease_check(self):
        ok, msg = guard._validate(_deploy_obj(image="repo:mutable-tag"))
        assert not ok and "sha256" in msg

    def test_truncated_digest_denied(self):
        ok, msg = guard._validate(_deploy_obj(image="repo@sha256:abc123"))
        assert not ok and "sha256" in msg

    def test_missing_lease_denied(self):
        with patch.object(
            guard, "_lease_holder", return_value=(None, "lease lookup failed: 404")
        ):
            ok, msg = guard._validate(_deploy_obj())
        assert not ok and "lease" in msg

    def test_forged_holder_denied(self):
        with patch.object(guard, "_lease_holder", return_value=("real:holder9", None)):
            ok, msg = guard._validate(
                _deploy_obj(annotations={"deploy.korenet/lock-holder": "forged"})
            )
        assert not ok and "real:holder9" in msg

    def test_expired_lease_denied(self):
        with patch.object(
            guard, "_lease_holder", return_value=(None, "lease held by 'x' but expired")
        ):
            ok, msg = guard._validate(
                _deploy_obj(annotations={"deploy.korenet/lock-holder": "x"})
            )
        assert not ok and "expired" in msg

    def test_matching_holder_admitted(self):
        with patch.object(guard, "_lease_holder", return_value=("me:s1", None)):
            ok, _ = guard._validate(
                _deploy_obj(annotations={"deploy.korenet/lock-holder": "me:s1"})
            )
        assert ok
