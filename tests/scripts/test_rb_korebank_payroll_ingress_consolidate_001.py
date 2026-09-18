from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "rb_korebank_payroll_ingress_consolidate_001.py"


def load_module():
    spec = importlib.util.spec_from_file_location("payroll_ingress_cleanup", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


module = load_module()


def completed(args: list[str], stdout: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args, 0, stdout=stdout, stderr="")


def resource(host: str, service: str) -> str:
    return json.dumps(
        {
            "metadata": {},
            "spec": {
                "rules": [
                    {
                        "host": host,
                        "http": {
                            "paths": [
                                {
                                    "path": "/",
                                    "pathType": "Prefix",
                                    "backend": {
                                        "service": {
                                            "name": service,
                                            "port": {"number": 80},
                                        }
                                    },
                                }
                            ]
                        },
                    }
                ]
            },
        }
    )


def fake_runner(args: list[str]) -> subprocess.CompletedProcess[str]:
    if args[:2] == ["get", "application.argoproj.io"]:
        return completed(
            args,
            json.dumps(
                {
                    "spec": {"source": {"targetRevision": "a" * 40}},
                    "status": {"sync": {"revision": "a" * 40}, "resources": []},
                }
            ),
        )
    if args[:2] == ["get", "ingress"]:
        name = args[2]
        namespace = args[args.index("-n") + 1]
        for target in module.TARGETS:
            for owner in (target.canonical, *target.obsolete):
                if owner.ingress == name and owner.namespace == namespace:
                    return completed(args, resource(target.host, owner.service))
    if args[:2] == ["get", "endpoints"]:
        return completed(
            args, json.dumps({"subsets": [{"addresses": [{"ip": "10.0.0.1"}]}]})
        )
    return completed(args, "ingress.networking.k8s.io/deleted")


def test_preflight_returns_only_reviewed_obsolete_owners() -> None:
    obsolete, evidence = module.preflight(fake_runner, lambda _: 200)

    assert [owner.key for _, owner, _ in obsolete] == [
        "korenet/korenet-akskoreneet-compliance",
        "korenet-umbrella/korenet-akskoreneet-compliance",
        "default/kma",
        "default/settlements-dashboard",
        "korenet-umbrella/korenet-akskoreneet-treasury",
        "default/uma",
    ]
    assert len(evidence) == 5


def test_preflight_fails_when_canonical_service_has_no_endpoints() -> None:
    def no_endpoints(args: list[str]) -> subprocess.CompletedProcess[str]:
        if args[:2] == ["get", "endpoints"]:
            return completed(args, json.dumps({"subsets": []}))
        return fake_runner(args)

    with pytest.raises(module.RunbookError, match="no endpoints"):
        module.preflight(no_endpoints, lambda _: 200)


def test_owner_route_mismatch_fails_closed() -> None:
    def wrong_route(args: list[str]) -> subprocess.CompletedProcess[str]:
        if args[:2] == ["get", "ingress"] and args[2] == "kma":
            return completed(args, resource("other.korenet.cloud", "kma"))
        return fake_runner(args)

    with pytest.raises(module.RunbookError, match="matching host rule"):
        module.preflight(wrong_route, lambda _: 200)


@pytest.mark.parametrize("extra", ["host", "catch-all", "default-backend"])
def test_obsolete_ingress_cannot_include_unreviewed_routes(extra):
    mutations = []

    def runner(args):
        if args[0] in ("delete", "patch", "apply", "replace"):
            mutations.append(args)
        result = fake_runner(args)
        if (
            args[:3] == ["get", "ingress", "kma"]
            and args[args.index("-n") + 1] == "default"
        ):
            document = json.loads(result.stdout)
            if extra == "default-backend":
                document["spec"]["defaultBackend"] = {
                    "service": {"name": "unrelated", "port": {"number": 80}}
                }
            else:
                rule = json.loads(resource("unrelated.example", "unrelated"))["spec"][
                    "rules"
                ][0]
                if extra == "catch-all":
                    rule.pop("host")
                document["spec"]["rules"].append(rule)
            return completed(args, json.dumps(document))
        return result

    with pytest.raises(module.RunbookError, match="matching host rule|default backend"):
        module.preflight(runner, lambda _: 200)
    assert mutations == []


def test_preflight_blocks_argo_desired_obsolete_ingress() -> None:
    def still_desired(args: list[str]) -> subprocess.CompletedProcess[str]:
        if args[:2] == ["get", "application.argoproj.io"]:
            return completed(
                args,
                json.dumps(
                    {
                        "spec": {"source": {"targetRevision": "a" * 40}},
                        "status": {
                            "sync": {"revision": "a" * 40},
                            "resources": [
                                {
                                    "kind": "Ingress",
                                    "namespace": "korenet-umbrella",
                                    "name": "korenet-akskoreneet-treasury",
                                }
                            ],
                        },
                    }
                ),
            )
        return fake_runner(args)

    with pytest.raises(module.RunbookError, match="Argo desired state"):
        module.preflight(still_desired, lambda _: 200)


def test_preflight_allows_argo_prune_candidate_obsolete_ingress() -> None:
    def requires_pruning(args: list[str]) -> subprocess.CompletedProcess[str]:
        if args[:2] == ["get", "application.argoproj.io"]:
            return completed(
                args,
                json.dumps(
                    {
                        "spec": {"source": {"targetRevision": "a" * 40}},
                        "status": {
                            "sync": {"revision": "a" * 40},
                            "resources": [
                                {
                                    "kind": "Ingress",
                                    "namespace": "korenet-umbrella",
                                    "name": "korenet-akskoreneet-treasury",
                                    "requiresPruning": True,
                                }
                            ],
                        },
                    }
                ),
            )
        return fake_runner(args)

    obsolete, _ = module.preflight(requires_pruning, lambda _: 200)

    assert any(
        owner.key == "korenet-umbrella/korenet-akskoreneet-treasury"
        for _, owner, _ in obsolete
    )
