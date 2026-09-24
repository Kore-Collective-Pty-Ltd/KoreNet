"""Unit tests for the PR-14 sovereign cloud deploy orchestrator."""

from __future__ import annotations

import hashlib
import hmac
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

import pytest

from korenet_infrastructure.sovereign_deploy import (
    DEPLOY_PHASE_DNS_RECONCILE,
    DEPLOY_PHASE_HELM_DEPLOY,
    DEPLOY_PHASE_POSTFLIGHT,
    DEPLOY_PHASE_PREFLIGHT,
    DEPLOY_PHASE_PVC_REATTACH,
    DEPLOY_STATUS_FAILED,
    DEPLOY_STATUS_OK,
    DEPLOY_STATUS_SKIPPED,
    DnsReconciler,
    DnsRecord,
    HelmDeployer,
    HelmRelease,
    PvcBinding,
    PvcReattacher,
    SovereignCloudDeployError,
    SovereignCloudDeployOrchestrator,
    resolve_lick_hmac_key,
)
from korenet_infrastructure.sovereign_deploy.sovereign_cloud_deploy_orchestrator import (
    SovereignCloudDeployConfigError,
    _canonical_bytes,
)

# ---------------------------------------------------------------------------
# Helpers / fakes
# ---------------------------------------------------------------------------


def _completed(
    returncode: int = 0, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(
        args=[], returncode=returncode, stdout=stdout, stderr=stderr
    )


class FakeSubprocess:
    """Deterministic subprocess caller keyed on ``argv[0:3]``."""

    def __init__(self) -> None:
        self.calls: List[List[str]] = []
        self._handlers: Dict[str, subprocess.CompletedProcess] = {}

    def on(self, matcher: str, result: subprocess.CompletedProcess) -> None:
        self._handlers[matcher] = result

    def __call__(
        self, argv: Sequence[str], timeout_seconds: int
    ) -> subprocess.CompletedProcess:
        self.calls.append(list(argv))
        joined = " ".join(argv)
        for matcher, result in self._handlers.items():
            if matcher in joined:
                return result
        return _completed(returncode=0, stdout="", stderr="")


class FakeHttp:
    """Deterministic HTTP caller keyed on URL substring."""

    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []
        self._handlers: Dict[str, Dict[str, Any]] = {}
        self.default: Dict[str, Any] = {"status_code": 200, "body": b"", "headers": {}}

    def on(self, matcher: str, response: Dict[str, Any]) -> None:
        self._handlers[matcher] = response

    def __call__(
        self,
        url: str,
        method: str,
        headers: Optional[Mapping[str, str]],
        body: Optional[bytes],
        timeout_seconds: float,
    ) -> Dict[str, Any]:
        self.calls.append(
            {
                "url": url,
                "method": method,
                "headers": dict(headers or {}),
                "body": body,
                "timeout": timeout_seconds,
            }
        )
        for matcher, response in self._handlers.items():
            if matcher in url:
                return response
        return self.default


HEX_HMAC_KEY = "00" * 32  # 64-char hex → 32 bytes


def _base_env(tmp_path: Path, registry_file: Optional[Path] = None) -> Dict[str, str]:
    env: Dict[str, str] = {
        "SOVEREIGN_DEPLOY_CLUSTER_NAME": "akskorenet",
        "SOVEREIGN_DEPLOY_CLUSTER_REGION": "southafricanorth",
        "SOVEREIGN_DEPLOY_RESOURCE_GROUP": "korenet-prod",
        "SOVEREIGN_DEPLOY_SUBSCRIPTION_ID": "00000000-0000-0000-0000-000000000001",
        "SOVEREIGN_DEPLOY_DNS_ZONE": "korenet.cloud",
        "LICK_HMAC_KEY": HEX_HMAC_KEY,
        "AZURE_ACCESS_TOKEN": "bearer-token-abc",
    }
    if registry_file is not None:
        env["SOVEREIGN_DEPLOY_REGISTRY_FILE"] = str(registry_file)
    return env


def _simple_release(name: str = "korechain-besu") -> HelmRelease:
    return HelmRelease(
        release_name=name,
        chart_path=f"charts/{name}",
        namespace="korenet-prod",
        values_file=f"charts/{name}/values-prod.yaml",
        image_tag="7.7.7",
        timeout_seconds=300,
    )


def _fixed_clock_factory() -> Any:
    counter = [0]
    base = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    def clock() -> datetime:
        counter[0] += 1
        return base.replace(microsecond=counter[0] * 1000)

    return clock


# ---------------------------------------------------------------------------
# resolve_lick_hmac_key
# ---------------------------------------------------------------------------


class TestResolveLickHmacKey:
    def test_zero_x_hex_decodes(self) -> None:
        assert resolve_lick_hmac_key("0x" + "ab" * 16) == b"\xab" * 16

    def test_raw_hex_decodes(self) -> None:
        assert resolve_lick_hmac_key("ab" * 16) == b"\xab" * 16

    def test_utf8_fallback(self) -> None:
        assert resolve_lick_hmac_key("lick-secret-key!") == b"lick-secret-key!"

    def test_empty_raises(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            resolve_lick_hmac_key("   ")

    def test_invalid_0x_raises(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            resolve_lick_hmac_key("0xZZ")

    def test_lick_parity_with_bytes_signature(self) -> None:
        """The same string must produce a byte-identical HMAC-SHA256 against
        the canonical envelope as a naive ``hmac.new`` would — this is the
        cross-orchestrator verification contract."""
        key = resolve_lick_hmac_key("0x" + "11" * 32)
        msg = b"sovereign-cloud-deploy"
        assert (
            hmac.new(key, msg, hashlib.sha256).hexdigest()
            == hmac.new(b"\x11" * 32, msg, hashlib.sha256).hexdigest()
        )


# ---------------------------------------------------------------------------
# Dataclass validation
# ---------------------------------------------------------------------------


class TestHelmReleaseValidation:
    def test_empty_release_name(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            HelmRelease(release_name="", chart_path="x", namespace="ns")

    def test_empty_chart_path(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            HelmRelease(release_name="a", chart_path="", namespace="ns")

    def test_empty_namespace(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            HelmRelease(release_name="a", chart_path="x", namespace="")

    def test_latest_tag_forbidden(self) -> None:
        """Per user standing rule: no `latest` tags in production."""
        with pytest.raises(SovereignCloudDeployConfigError):
            HelmRelease(
                release_name="a", chart_path="x", namespace="ns", image_tag="latest"
            )

    def test_non_positive_timeout(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            HelmRelease(
                release_name="a", chart_path="x", namespace="ns", timeout_seconds=0
            )


class TestDnsRecordValidation:
    def test_fqdn_without_dot(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            DnsRecord(fqdn="korenet", record_type="A", target="1.2.3.4")

    def test_bad_record_type(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            DnsRecord(fqdn="x.korenet.cloud", record_type="SOA", target="1.2.3.4")

    def test_empty_target(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            DnsRecord(fqdn="x.korenet.cloud", record_type="A", target="")

    def test_ttl_out_of_range(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            DnsRecord(
                fqdn="x.korenet.cloud", record_type="A", target="1.2.3.4", ttl_seconds=0
            )
        with pytest.raises(SovereignCloudDeployConfigError):
            DnsRecord(
                fqdn="x.korenet.cloud",
                record_type="A",
                target="1.2.3.4",
                ttl_seconds=86401,
            )


class TestPvcBindingValidation:
    def test_empty_pv(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            PvcBinding(persistent_volume_name="", claim_name="c", namespace="ns")

    def test_empty_claim(self) -> None:
        with pytest.raises(SovereignCloudDeployConfigError):
            PvcBinding(persistent_volume_name="pv", claim_name="", namespace="ns")


# ---------------------------------------------------------------------------
# Fail-closed config
# ---------------------------------------------------------------------------


class TestOrchestratorFailClosed:
    def test_missing_cluster_name_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        del env["SOVEREIGN_DEPLOY_CLUSTER_NAME"]
        with pytest.raises(SovereignCloudDeployConfigError, match="CLUSTER_NAME"):
            SovereignCloudDeployOrchestrator(helm_releases=[_simple_release()], env=env)

    def test_missing_region_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        del env["SOVEREIGN_DEPLOY_CLUSTER_REGION"]
        with pytest.raises(SovereignCloudDeployConfigError, match="CLUSTER_REGION"):
            SovereignCloudDeployOrchestrator(helm_releases=[_simple_release()], env=env)

    def test_missing_resource_group_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        del env["SOVEREIGN_DEPLOY_RESOURCE_GROUP"]
        with pytest.raises(SovereignCloudDeployConfigError, match="RESOURCE_GROUP"):
            SovereignCloudDeployOrchestrator(helm_releases=[_simple_release()], env=env)

    def test_missing_subscription_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        del env["SOVEREIGN_DEPLOY_SUBSCRIPTION_ID"]
        with pytest.raises(SovereignCloudDeployConfigError, match="SUBSCRIPTION_ID"):
            SovereignCloudDeployOrchestrator(helm_releases=[_simple_release()], env=env)

    def test_missing_dns_zone_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        del env["SOVEREIGN_DEPLOY_DNS_ZONE"]
        with pytest.raises(SovereignCloudDeployConfigError, match="DNS_ZONE"):
            SovereignCloudDeployOrchestrator(helm_releases=[_simple_release()], env=env)

    def test_missing_lick_key_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        del env["LICK_HMAC_KEY"]
        with pytest.raises(SovereignCloudDeployConfigError, match="LICK_HMAC_KEY"):
            SovereignCloudDeployOrchestrator(helm_releases=[_simple_release()], env=env)

    def test_invalid_region_chars_raise(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        env["SOVEREIGN_DEPLOY_CLUSTER_REGION"] = "south africa!"
        with pytest.raises(SovereignCloudDeployConfigError, match="invalid chars"):
            SovereignCloudDeployOrchestrator(helm_releases=[_simple_release()], env=env)

    def test_http_timeout_out_of_range(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        env["SOVEREIGN_DEPLOY_HTTP_TIMEOUT_SECONDS"] = "0"
        with pytest.raises(SovereignCloudDeployConfigError, match="HTTP_TIMEOUT"):
            SovereignCloudDeployOrchestrator(helm_releases=[_simple_release()], env=env)

    def test_http_timeout_non_numeric(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        env["SOVEREIGN_DEPLOY_HTTP_TIMEOUT_SECONDS"] = "abc"
        with pytest.raises(SovereignCloudDeployConfigError, match="numeric"):
            SovereignCloudDeployOrchestrator(helm_releases=[_simple_release()], env=env)

    def test_no_releases_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        with pytest.raises(
            SovereignCloudDeployConfigError, match="at least one Helm release"
        ):
            SovereignCloudDeployOrchestrator(helm_releases=[], env=env)

    def test_no_registry_file_and_no_releases_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        with pytest.raises(
            SovereignCloudDeployConfigError, match="REGISTRY_FILE is required"
        ):
            SovereignCloudDeployOrchestrator(env=env)

    def test_dns_outside_zone_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        with pytest.raises(SovereignCloudDeployConfigError, match="not under"):
            SovereignCloudDeployOrchestrator(
                helm_releases=[_simple_release()],
                dns_records=[
                    DnsRecord(fqdn="x.other.com", record_type="A", target="1.2.3.4")
                ],
                env=env,
            )

    def test_dns_records_without_token_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        del env["AZURE_ACCESS_TOKEN"]
        with pytest.raises(SovereignCloudDeployConfigError, match="token_provider"):
            SovereignCloudDeployOrchestrator(
                helm_releases=[_simple_release()],
                dns_records=[
                    DnsRecord(
                        fqdn="rpc.korenet.cloud", record_type="A", target="1.2.3.4"
                    )
                ],
                env=env,
            )

    def test_hmac_override_rejects_empty_bytes(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        with pytest.raises(SovereignCloudDeployConfigError, match="non-empty bytes"):
            SovereignCloudDeployOrchestrator(
                helm_releases=[_simple_release()], env=env, hmac_key=b""
            )


# ---------------------------------------------------------------------------
# Registry JSON loader
# ---------------------------------------------------------------------------


class TestRegistryLoader:
    def test_loads_full_registry(self, tmp_path: Path) -> None:
        registry = tmp_path / "registry.json"
        registry.write_text(
            json.dumps(
                {
                    "helm_releases": [
                        {
                            "release_name": "korechain-besu",
                            "chart_path": "charts/korechain-besu",
                            "namespace": "korenet-prod",
                            "image_tag": "7.7.7",
                        }
                    ],
                    "dns_records": [
                        {
                            "fqdn": "rpc.korenet.cloud",
                            "record_type": "A",
                            "target": "1.2.3.4",
                            "ttl_seconds": 300,
                        }
                    ],
                    "pvc_bindings": [
                        {
                            "persistent_volume_name": "pv-chaindata",
                            "claim_name": "korechain-besu-chaindata",
                            "namespace": "korenet-prod",
                        }
                    ],
                    "postflight_endpoints": ["https://rpc.korenet.cloud/health"],
                }
            ),
            encoding="utf-8",
        )
        env = _base_env(tmp_path, registry)
        orch = SovereignCloudDeployOrchestrator(env=env)
        assert len(orch.helm_releases) == 1
        assert len(orch.dns_records) == 1
        assert len(orch.pvc_bindings) == 1
        assert len(orch.postflight_endpoints) == 1

    def test_missing_file_raises(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path, tmp_path / "does-not-exist.json")
        with pytest.raises(SovereignCloudDeployConfigError, match="not found"):
            SovereignCloudDeployOrchestrator(env=env)

    def test_invalid_json_raises(self, tmp_path: Path) -> None:
        bad = tmp_path / "bad.json"
        bad.write_text("not json", encoding="utf-8")
        env = _base_env(tmp_path, bad)
        with pytest.raises(SovereignCloudDeployConfigError, match="not valid JSON"):
            SovereignCloudDeployOrchestrator(env=env)

    def test_non_object_top_level_raises(self, tmp_path: Path) -> None:
        bad = tmp_path / "bad.json"
        bad.write_text("[1, 2, 3]", encoding="utf-8")
        env = _base_env(tmp_path, bad)
        with pytest.raises(SovereignCloudDeployConfigError, match="JSON object"):
            SovereignCloudDeployOrchestrator(env=env)

    def test_duplicate_release_raises(self, tmp_path: Path) -> None:
        registry = tmp_path / "registry.json"
        registry.write_text(
            json.dumps(
                {
                    "helm_releases": [
                        {
                            "release_name": "korechain-besu",
                            "chart_path": "c1",
                            "namespace": "ns",
                            "image_tag": "7.7.7",
                        },
                        {
                            "release_name": "korechain-besu",
                            "chart_path": "c2",
                            "namespace": "ns",
                            "image_tag": "7.7.7",
                        },
                    ]
                }
            ),
            encoding="utf-8",
        )
        env = _base_env(tmp_path, registry)
        with pytest.raises(
            SovereignCloudDeployConfigError, match="duplicate helm release"
        ):
            SovereignCloudDeployOrchestrator(env=env)

    def test_duplicate_dns_fqdn_raises(self, tmp_path: Path) -> None:
        registry = tmp_path / "registry.json"
        registry.write_text(
            json.dumps(
                {
                    "helm_releases": [
                        {
                            "release_name": "a",
                            "chart_path": "c",
                            "namespace": "ns",
                            "image_tag": "7.7.7",
                        }
                    ],
                    "dns_records": [
                        {
                            "fqdn": "x.korenet.cloud",
                            "record_type": "A",
                            "target": "1.2.3.4",
                        },
                        {
                            "fqdn": "x.korenet.cloud",
                            "record_type": "A",
                            "target": "5.6.7.8",
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )
        env = _base_env(tmp_path, registry)
        with pytest.raises(SovereignCloudDeployConfigError, match="duplicate DNS fqdn"):
            SovereignCloudDeployOrchestrator(env=env)

    def test_duplicate_pv_raises(self, tmp_path: Path) -> None:
        registry = tmp_path / "registry.json"
        registry.write_text(
            json.dumps(
                {
                    "helm_releases": [
                        {
                            "release_name": "a",
                            "chart_path": "c",
                            "namespace": "ns",
                            "image_tag": "7.7.7",
                        }
                    ],
                    "pvc_bindings": [
                        {
                            "persistent_volume_name": "pv",
                            "claim_name": "c1",
                            "namespace": "ns",
                        },
                        {
                            "persistent_volume_name": "pv",
                            "claim_name": "c2",
                            "namespace": "ns",
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )
        env = _base_env(tmp_path, registry)
        with pytest.raises(SovereignCloudDeployConfigError, match="duplicate PV name"):
            SovereignCloudDeployOrchestrator(env=env)

    def test_postflight_must_be_http_url(self, tmp_path: Path) -> None:
        registry = tmp_path / "registry.json"
        registry.write_text(
            json.dumps(
                {
                    "helm_releases": [
                        {
                            "release_name": "a",
                            "chart_path": "c",
                            "namespace": "ns",
                            "image_tag": "7.7.7",
                        }
                    ],
                    "postflight_endpoints": ["ftp://x.korenet.cloud"],
                }
            ),
            encoding="utf-8",
        )
        env = _base_env(tmp_path, registry)
        with pytest.raises(SovereignCloudDeployConfigError, match="http"):
            SovereignCloudDeployOrchestrator(env=env)


# ---------------------------------------------------------------------------
# Helm deployer
# ---------------------------------------------------------------------------


class TestHelmDeployer:
    def test_builds_expected_argv(self) -> None:
        fake = FakeSubprocess()
        deployer = HelmDeployer(
            kubeconfig="/tmp/kubeconfig",
            subprocess_caller=fake,
        )
        release = _simple_release()
        deployer.upgrade_install(release)
        argv = fake.calls[0]
        assert argv[0] == "helm"
        assert "upgrade" in argv and "--install" in argv
        assert release.release_name in argv
        assert release.chart_path in argv
        assert "--namespace" in argv and release.namespace in argv
        assert "--values" in argv and release.values_file in argv
        assert "--set" in argv and "image.tag=7.7.7" in argv
        assert "--kubeconfig" in argv and "/tmp/kubeconfig" in argv
        assert "--atomic" in argv and "--wait" in argv
        assert "--create-namespace" in argv

    def test_surfaces_exit_code_and_tails(self) -> None:
        fake = FakeSubprocess()
        fake.on(
            "helm upgrade",
            _completed(
                returncode=1,
                stdout="line1\nline2\nline3\nline4\nline5\nline6\n",
                stderr="bang",
            ),
        )
        deployer = HelmDeployer(kubeconfig=None, subprocess_caller=fake)
        result = deployer.upgrade_install(_simple_release())
        assert result["exit_code"] == 1
        assert result["stdout_tail"] == ["line2", "line3", "line4", "line5", "line6"]
        assert result["stderr_tail"] == ["bang"]


# ---------------------------------------------------------------------------
# PVC reattacher
# ---------------------------------------------------------------------------


class TestPvcReattacher:
    def test_patch_body_drops_uid_and_points_at_new_claim(self) -> None:
        fake = FakeSubprocess()
        reattacher = PvcReattacher(
            kubeconfig="/tmp/kubeconfig",
            subprocess_caller=fake,
        )
        binding = PvcBinding(
            persistent_volume_name="pv-besu-chaindata",
            claim_name="korechain-besu-chaindata",
            namespace="korenet-prod",
        )
        reattacher.reattach(binding)
        argv = fake.calls[0]
        assert argv[0] == "kubectl"
        assert "patch" in argv and "pv" in argv and "pv-besu-chaindata" in argv
        assert "--type=merge" in argv
        patch_json = argv[argv.index("-p") + 1]
        patch = json.loads(patch_json)
        assert patch["spec"]["claimRef"]["name"] == "korechain-besu-chaindata"
        assert patch["spec"]["claimRef"]["namespace"] == "korenet-prod"
        assert patch["spec"]["claimRef"]["uid"] is None


# ---------------------------------------------------------------------------
# DNS reconciler
# ---------------------------------------------------------------------------


class TestDnsReconciler:
    def _reconciler(self, http: FakeHttp) -> DnsReconciler:
        return DnsReconciler(
            subscription_id="sub-1",
            resource_group="rg-korenet",
            dns_zone="korenet.cloud",
            token_provider=lambda: "test-token",
            http_caller=http,
            http_timeout_seconds=5.0,
        )

    def test_a_record_url_and_body(self) -> None:
        http = FakeHttp()
        reconciler = self._reconciler(http)
        reconciler.upsert(
            DnsRecord(
                fqdn="rpc.korenet.cloud",
                record_type="A",
                target="4.157.37.241",
                ttl_seconds=60,
            )
        )
        call = http.calls[0]
        assert call["method"] == "PUT"
        assert "/dnsZones/korenet.cloud/A/rpc" in call["url"]
        assert "api-version=2018-05-01" in call["url"]
        assert call["headers"]["Authorization"] == "Bearer test-token"
        body = json.loads((call["body"] or b"").decode("utf-8"))
        assert body == {
            "properties": {"TTL": 60, "ARecords": [{"ipv4Address": "4.157.37.241"}]}
        }

    def test_cname_record_body(self) -> None:
        http = FakeHttp()
        reconciler = self._reconciler(http)
        reconciler.upsert(
            DnsRecord(
                fqdn="explorer.korenet.cloud",
                record_type="CNAME",
                target="rpc.korenet.cloud.",
            )
        )
        body = json.loads((http.calls[0]["body"] or b"").decode("utf-8"))
        assert body["properties"]["CNAMERecord"]["cname"] == "rpc.korenet.cloud"

    def test_apex_record_uses_at(self) -> None:
        http = FakeHttp()
        reconciler = self._reconciler(http)
        reconciler.upsert(
            DnsRecord(fqdn="korenet.cloud", record_type="A", target="1.2.3.4")
        )
        assert "/dnsZones/korenet.cloud/A/@" in http.calls[0]["url"]

    def test_fqdn_outside_zone_raises(self) -> None:
        http = FakeHttp()
        reconciler = self._reconciler(http)
        with pytest.raises(SovereignCloudDeployConfigError):
            reconciler.upsert(
                DnsRecord(fqdn="rpc.other.com", record_type="A", target="1.2.3.4")
            )

    def test_empty_token_raises(self) -> None:
        http = FakeHttp()
        reconciler = DnsReconciler(
            subscription_id="sub-1",
            resource_group="rg",
            dns_zone="korenet.cloud",
            token_provider=lambda: "",
            http_caller=http,
        )
        with pytest.raises(SovereignCloudDeployError, match="bearer token"):
            reconciler.upsert(
                DnsRecord(fqdn="rpc.korenet.cloud", record_type="A", target="1.2.3.4")
            )


# ---------------------------------------------------------------------------
# End-to-end run
# ---------------------------------------------------------------------------


class TestRunAllGreen:
    def test_happy_path_produces_signed_evidence(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        fake = FakeSubprocess()
        fake.on(
            "kubectl get ns",
            _completed(
                returncode=0,
                stdout="namespace/default\nnamespace/korenet-prod\n",
            ),
        )
        fake.on("helm upgrade", _completed(returncode=0, stdout="deployed"))
        fake.on("kubectl patch", _completed(returncode=0))
        http = FakeHttp()
        http.on(
            "management.azure.com", {"status_code": 200, "body": b"{}", "headers": {}}
        )
        http.on("https://rpc.korenet.cloud/health", {"status_code": 200, "body": b"ok"})
        clock = _fixed_clock_factory()
        evidence_dir = tmp_path / "evidence"
        orch = SovereignCloudDeployOrchestrator(
            helm_releases=[_simple_release()],
            dns_records=[
                DnsRecord(
                    fqdn="rpc.korenet.cloud", record_type="A", target="4.157.37.241"
                )
            ],
            pvc_bindings=[
                PvcBinding(
                    persistent_volume_name="pv-chaindata",
                    claim_name="korechain-besu-chaindata",
                    namespace="korenet-prod",
                )
            ],
            postflight_endpoints=["https://rpc.korenet.cloud/health"],
            env=env,
            clock=clock,
            evidence_dir=evidence_dir,
            subprocess_caller=fake,
            http_caller=http,
        )
        result = orch.run()
        phases = {p.phase: p for p in result.phase_results}
        assert phases[DEPLOY_PHASE_PREFLIGHT].status == DEPLOY_STATUS_OK
        assert phases[DEPLOY_PHASE_PVC_REATTACH].status == DEPLOY_STATUS_OK
        assert phases[DEPLOY_PHASE_HELM_DEPLOY].status == DEPLOY_STATUS_OK
        assert phases[DEPLOY_PHASE_DNS_RECONCILE].status == DEPLOY_STATUS_OK
        assert phases[DEPLOY_PHASE_POSTFLIGHT].status == DEPLOY_STATUS_OK
        assert result.summary["overall_status"] == DEPLOY_STATUS_OK

        # Evidence file persisted.
        assert result.evidence_path is not None
        payload = json.loads(Path(result.evidence_path).read_text(encoding="utf-8"))
        envelope = payload["envelope"]
        canonical = _canonical_bytes(envelope)
        expected_sig = hmac.new(
            resolve_lick_hmac_key(HEX_HMAC_KEY), canonical, hashlib.sha256
        ).hexdigest()
        assert (
            payload["evidence_signature"] == expected_sig == result.evidence_signature
        )
        assert payload["evidence_sha256"] == hashlib.sha256(canonical).hexdigest()


class TestRunShortCircuits:
    def test_helm_failure_skips_dns_and_postflight(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        fake = FakeSubprocess()
        fake.on(
            "kubectl get ns",
            _completed(returncode=0, stdout="namespace/korenet-prod\n"),
        )
        fake.on("helm upgrade", _completed(returncode=1, stderr="chart not found"))
        http = FakeHttp()
        clock = _fixed_clock_factory()
        orch = SovereignCloudDeployOrchestrator(
            helm_releases=[_simple_release()],
            dns_records=[
                DnsRecord(fqdn="rpc.korenet.cloud", record_type="A", target="1.2.3.4")
            ],
            postflight_endpoints=["https://rpc.korenet.cloud/health"],
            env=env,
            clock=clock,
            subprocess_caller=fake,
            http_caller=http,
        )
        result = orch.run()
        phases = {p.phase: p for p in result.phase_results}
        assert phases[DEPLOY_PHASE_HELM_DEPLOY].status == DEPLOY_STATUS_FAILED
        assert phases[DEPLOY_PHASE_DNS_RECONCILE].status == DEPLOY_STATUS_SKIPPED
        assert phases[DEPLOY_PHASE_POSTFLIGHT].status == DEPLOY_STATUS_SKIPPED
        # DNS HTTP must NOT have been called.
        assert all("management.azure.com" not in c["url"] for c in http.calls)
        # Postflight HTTP must NOT have been called.
        assert all("rpc.korenet.cloud/health" not in c["url"] for c in http.calls)
        assert result.summary["overall_status"] == DEPLOY_STATUS_FAILED

    def test_preflight_failure_skips_everything_downstream(
        self, tmp_path: Path
    ) -> None:
        env = _base_env(tmp_path)
        fake = FakeSubprocess()
        fake.on("kubectl get ns", _completed(returncode=1, stderr="unauthorized"))
        http = FakeHttp()
        orch = SovereignCloudDeployOrchestrator(
            helm_releases=[_simple_release()],
            env=env,
            clock=_fixed_clock_factory(),
            subprocess_caller=fake,
            http_caller=http,
        )
        result = orch.run()
        phases = {p.phase: p for p in result.phase_results}
        assert phases[DEPLOY_PHASE_PREFLIGHT].status == DEPLOY_STATUS_FAILED
        for other in (
            DEPLOY_PHASE_PVC_REATTACH,
            DEPLOY_PHASE_HELM_DEPLOY,
            DEPLOY_PHASE_DNS_RECONCILE,
            DEPLOY_PHASE_POSTFLIGHT,
        ):
            assert phases[other].status == DEPLOY_STATUS_SKIPPED

    def test_dns_failure_short_circuits_postflight(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        fake = FakeSubprocess()
        fake.on(
            "kubectl get ns",
            _completed(returncode=0, stdout="namespace/korenet-prod\n"),
        )
        fake.on("helm upgrade", _completed(returncode=0))
        http = FakeHttp()
        http.on("management.azure.com", {"status_code": 500, "body": b"boom"})
        orch = SovereignCloudDeployOrchestrator(
            helm_releases=[_simple_release()],
            dns_records=[
                DnsRecord(fqdn="rpc.korenet.cloud", record_type="A", target="1.2.3.4")
            ],
            postflight_endpoints=["https://rpc.korenet.cloud/health"],
            env=env,
            clock=_fixed_clock_factory(),
            subprocess_caller=fake,
            http_caller=http,
        )
        result = orch.run()
        phases = {p.phase: p for p in result.phase_results}
        assert phases[DEPLOY_PHASE_DNS_RECONCILE].status == DEPLOY_STATUS_FAILED
        assert phases[DEPLOY_PHASE_POSTFLIGHT].status == DEPLOY_STATUS_SKIPPED

    def test_postflight_failure_marks_overall_failed(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        fake = FakeSubprocess()
        fake.on(
            "kubectl get ns",
            _completed(returncode=0, stdout="namespace/korenet-prod\n"),
        )
        fake.on("helm upgrade", _completed(returncode=0))
        http = FakeHttp()
        http.on("management.azure.com", {"status_code": 200, "body": b"{}"})
        http.on(
            "https://rpc.korenet.cloud/health", {"status_code": 503, "body": b"down"}
        )
        orch = SovereignCloudDeployOrchestrator(
            helm_releases=[_simple_release()],
            dns_records=[
                DnsRecord(fqdn="rpc.korenet.cloud", record_type="A", target="1.2.3.4")
            ],
            postflight_endpoints=["https://rpc.korenet.cloud/health"],
            env=env,
            clock=_fixed_clock_factory(),
            subprocess_caller=fake,
            http_caller=http,
        )
        result = orch.run()
        phases = {p.phase: p for p in result.phase_results}
        assert phases[DEPLOY_PHASE_POSTFLIGHT].status == DEPLOY_STATUS_FAILED
        assert result.summary["overall_status"] == DEPLOY_STATUS_FAILED

    def test_dns_phase_is_noop_when_no_records(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        del env["AZURE_ACCESS_TOKEN"]  # not needed when no DNS records
        fake = FakeSubprocess()
        fake.on(
            "kubectl get ns",
            _completed(returncode=0, stdout="namespace/korenet-prod\n"),
        )
        fake.on("helm upgrade", _completed(returncode=0))
        http = FakeHttp()
        orch = SovereignCloudDeployOrchestrator(
            helm_releases=[_simple_release()],
            env=env,
            clock=_fixed_clock_factory(),
            subprocess_caller=fake,
            http_caller=http,
        )
        result = orch.run()
        phases = {p.phase: p for p in result.phase_results}
        assert phases[DEPLOY_PHASE_DNS_RECONCILE].status == DEPLOY_STATUS_OK
        assert phases[DEPLOY_PHASE_DNS_RECONCILE].details == []


class TestDeployResultCanonicalRoundTrip:
    """PR-14 Devin Review BUG #1: DeployResult.to_canonical_dict() must
    produce bytes byte-identical to the signed envelope so the HMAC
    signature verifies round-trip from the DeployResult object alone."""

    def test_to_canonical_dict_matches_signed_envelope_bytes(
        self, tmp_path: Path
    ) -> None:
        env = _base_env(tmp_path)
        fake = FakeSubprocess()
        fake.on(
            "kubectl get ns",
            _completed(returncode=0, stdout="namespace/korenet-prod\n"),
        )
        fake.on("helm upgrade", _completed(returncode=0, stdout="deployed"))
        fake.on("kubectl patch", _completed(returncode=0))
        http = FakeHttp()
        http.on(
            "management.azure.com", {"status_code": 200, "body": b"{}", "headers": {}}
        )
        http.on("https://rpc.korenet.cloud/health", {"status_code": 200, "body": b"ok"})
        orch = SovereignCloudDeployOrchestrator(
            helm_releases=[_simple_release()],
            dns_records=[
                DnsRecord(
                    fqdn="rpc.korenet.cloud", record_type="A", target="4.157.37.241"
                )
            ],
            pvc_bindings=[
                PvcBinding(
                    persistent_volume_name="pv-chaindata",
                    claim_name="korechain-besu-chaindata",
                    namespace="korenet-prod",
                )
            ],
            postflight_endpoints=["https://rpc.korenet.cloud/health"],
            env=env,
            clock=_fixed_clock_factory(),
            subprocess_caller=fake,
            http_caller=http,
        )
        result = orch.run()

        canonical = _canonical_bytes(result.to_canonical_dict())
        expected_digest = hashlib.sha256(canonical).hexdigest()
        expected_sig = hmac.new(
            resolve_lick_hmac_key(HEX_HMAC_KEY), canonical, hashlib.sha256
        ).hexdigest()

        assert expected_digest == result.evidence_sha256
        assert expected_sig == result.evidence_signature

    def test_to_canonical_dict_includes_region_and_subscription_id(
        self, tmp_path: Path
    ) -> None:
        env = _base_env(tmp_path)
        fake = FakeSubprocess()
        fake.on(
            "kubectl get ns",
            _completed(returncode=0, stdout="namespace/korenet-prod\n"),
        )
        fake.on("helm upgrade", _completed(returncode=0))
        http = FakeHttp()
        orch = SovereignCloudDeployOrchestrator(
            helm_releases=[_simple_release()],
            env=env,
            clock=_fixed_clock_factory(),
            subprocess_caller=fake,
            http_caller=http,
        )
        result = orch.run()
        canonical_dict = result.to_canonical_dict()
        assert canonical_dict["region"] == env["SOVEREIGN_DEPLOY_CLUSTER_REGION"]
        assert (
            canonical_dict["subscription_id"] == env["SOVEREIGN_DEPLOY_SUBSCRIPTION_ID"]
        )


class TestClassifyPhasePvcNaming:
    """PR-14 Devin Review BUG #2: PVC reattach failures must surface the
    persistent_volume name in the phase error summary, not ``?``."""

    def test_pvc_failure_summary_names_persistent_volume(self, tmp_path: Path) -> None:
        env = _base_env(tmp_path)
        fake = FakeSubprocess()
        fake.on(
            "kubectl get ns",
            _completed(returncode=0, stdout="namespace/korenet-prod\n"),
        )
        fake.on(
            "kubectl patch",
            _completed(returncode=1, stderr="PersistentVolume not found"),
        )
        http = FakeHttp()
        orch = SovereignCloudDeployOrchestrator(
            helm_releases=[_simple_release()],
            pvc_bindings=[
                PvcBinding(
                    persistent_volume_name="pv-besu-chaindata",
                    claim_name="korechain-besu-chaindata",
                    namespace="korenet-prod",
                )
            ],
            env=env,
            clock=_fixed_clock_factory(),
            subprocess_caller=fake,
            http_caller=http,
        )
        result = orch.run()
        pvc_phase = next(
            p for p in result.phase_results if p.phase == DEPLOY_PHASE_PVC_REATTACH
        )
        assert pvc_phase.status == DEPLOY_STATUS_FAILED
        assert pvc_phase.error is not None
        assert "pv-besu-chaindata" in pvc_phase.error
        assert "?" not in pvc_phase.error.split(":")[0]
