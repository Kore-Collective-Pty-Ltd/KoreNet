#!/usr/bin/env python3
"""RB-ONBOARD-BBVAESMM-001 - BBVA S.A. shadow-mode onboarding completion handler.

Dedicated westeurope completion runbook (see
config/runbooks/RB-ONBOARD-BBVAESMM-001.yaml). A partial bootstrap was applied
2026-11-30: namespace bank-bbvaesmm exists on aks-korenet-banks-westeurope and
deployment bbva-agent-node is already running 1/1. This handler completes the
governed substrate and never recreates what exists:

  1. validate parameters: digest-pinned immutable images, Service Bus FQDN,
     DNS zone resource id, CSI secret bindings, execution intent
  2. acquire AKS user kubeconfig via workload identity (never admin creds);
     env override BBVA_BANK_KUBECONFIG supplies a pre-fetched operator
     kubeconfig instead
  3. verify namespace bank-bbvaesmm exists (never creates, never deletes)
  4. verify required secrets exist (CSI-hydrated; never reads values)
  5. verify existing bbva-agent-node deployment Ready (rollout + EndpointSlice);
     redeploy only on immutable-digest change via helm upgrade --install
  6. helm upgrade --install edge-bbvaesmm (server-side dry-run first),
     rollout status, EndpointSlice ready addresses, health
  7. publish A record for bbvaesmm.edge.korenet.cloud via Azure DNS ARM API
  8. insert railsync.bank_agent_node rows through the rails-provisioning
     service HTTP endpoint ONLY (directSqlForbidden); production_enabled=false
  9. emit evidence event; on any failure after mutation, exact rollback of
     ONLY the resources this handler created (edge release + DNS record) -
     the pre-existing namespace and bbva-agent-node are never rolled back.

Fail-closed:
  - KORENET_* env contract required; confirmation phrase verified by executor
  - dry-run default: execute=true required for any mutation
  - productionEnabledFlipForbidden: no code path sets production_enabled=true
  - bank-side endpoint_host/credentials stay NULL until supplied by the bank
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

# westeurope targets BEFORE importing the shared handler - its kubeconfig
# acquisition reads SA_BANK_AKS_* env at call time.
os.environ.setdefault(
    "SA_BANK_AKS_SUBSCRIPTION_ID", "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
)
os.environ.setdefault("SA_BANK_AKS_RESOURCE_GROUP", "rg-korenet-banks-westeurope")
os.environ.setdefault("SA_BANK_AKS_CLUSTER_NAME", "aks-korenet-banks-westeurope")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rb_bank_onboard_shadow_001 import (  # noqa: E402
    BANKS,
    ValidationError,
    acquire_aks_user_kubeconfig,
    delete_dns_a_record,
    emit,
    gateway_load_balancer_ipv4,
    get_azure_management_token,
    helm_arguments,
    kubectl_arguments,
    kubectl_json,
    provision_registry_rows,
    run,
    run_helm,
    validate_parameters,
    validate_user_kubeconfig,
    verify_rollout,
    verify_secret_prerequisites,
    write_dns_a_record,
)

RUNBOOK_ID = "RB-ONBOARD-BBVAESMM-001"
BANK = BANKS[RUNBOOK_ID]
AGENT_DEPLOYMENT = "bbva-agent-node"  # pre-existing bootstrap name, never recreated
EDGE_RELEASE = "edge-bbvaesmm"
NAMESPACE = BANK["namespace"]


def acquire_kubeconfig(destination: Path) -> Path:
    """Operator override BBVA_BANK_KUBECONFIG wins; else workload identity."""
    override = os.environ.get("BBVA_BANK_KUBECONFIG")
    if override:
        source = Path(override)
        if not source.is_file():
            raise RuntimeError("BBVA_BANK_KUBECONFIG points at a missing file")
        destination.write_bytes(source.read_bytes())
        destination.chmod(0o600)
        validate_user_kubeconfig(destination)
        return destination
    return acquire_aks_user_kubeconfig(destination)


def verify_namespace_exists(kubeconfig: Path) -> None:
    existing = run(
        kubectl_arguments(kubeconfig, "get", "namespace", NAMESPACE), timeout=60
    )
    if existing.returncode != 0:
        raise RuntimeError(
            f"namespace {NAMESPACE} does not exist on aks-korenet-banks-westeurope; "
            "bootstrap is expected complete - refusing to create it"
        )


def resolve_acr_tag_digest(image_ref: str) -> str | None:
    """Resolve repo:tag -> repo@sha256:<digest> via the ACR data plane.

    Returns the canonical repo@digest string, or None when the reference is
    already a digest or resolution fails (caller treats unresolvable tags as
    a mismatch requiring convergence to the pinned digest).
    """
    if "@sha256:" in image_ref:
        return image_ref
    if ":" not in image_ref.split("/", 1)[-1]:
        return None
    repo_and_tag = image_ref.split("/", 1)[-1]
    repo, _, tag = repo_and_tag.rpartition(":")
    try:
        from azure.identity import DefaultAzureCredential
        credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
        try:
            aad_token = credential.get_token(
                "https://containerregistry.azure.net/.default"
            ).token
        finally:
            credential.close()
        from urllib.request import Request, urlopen
        from urllib.parse import urlencode
        exchange = Request(
            "https://korenetsacr.azurecr.io/oauth2/token",
            data=urlencode(
                {"grant_type": "access_token", "service": "korenetsacr.azurecr.io",
                 "access_token": aad_token}
            ).encode(),
            method="POST",
        )
        with urlopen(exchange, timeout=30) as resp:
            access = json.loads(resp.read().decode("utf-8"))["access_token"]
        manifest = Request(
            f"https://korenetsacr.azurecr.io/v2/{repo}/manifests/{tag}",
            headers={
                "Authorization": f"Bearer {access}",
                "Accept": ", ".join([
                    "application/vnd.oci.image.manifest.v1+json",
                    "application/vnd.oci.image.index.v1+json",
                    "application/vnd.docker.distribution.manifest.v2+json",
                    "application/vnd.docker.distribution.manifest.list.v2+json",
                ]),
            },
        )
        with urlopen(manifest, timeout=30) as resp:
            digest = resp.headers.get("Docker-Content-Digest")
        if digest and digest.startswith("sha256:"):
            return f"korenetsacr.azurecr.io/{repo}@{digest}"
    except Exception:  # noqa: BLE001
        return None
    return None


def verify_existing_agent(kubeconfig: Path, required_digest: str,
                          execute: bool) -> dict[str, object]:
    """bbva-agent-node must already exist; verify image digest + readiness.

    Deployed image may be a tag (bootstrap applied raw manifests). Resolve the
    tag to its ACR digest: equal -> verify only; different/unresolvable -> in
    execute mode converge to the pinned digest via `kubectl set image`
    ("redeploy only on digest change"), then verify rollout.
    """
    doc = kubectl_json(
        kubeconfig, "get", "deployment", AGENT_DEPLOYMENT, "-n", NAMESPACE
    )
    containers = (
        doc.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    )
    images = [c.get("image") for c in containers if isinstance(c, dict)]
    evidence: dict[str, object] = {
        "deployment": AGENT_DEPLOYMENT, "images": images,
        "requiredDigest": required_digest,
    }
    if required_digest in images:
        evidence["imagePolicy"] = "PINNED_DIGEST_VERIFIED"
        return {**evidence, **verify_rollout(kubeconfig, NAMESPACE, AGENT_DEPLOYMENT)}

    resolved = [resolve_acr_tag_digest(i or "") for i in images]
    evidence["resolvedDigests"] = resolved
    if required_digest in resolved:
        evidence["imagePolicy"] = "TAG_RESOLVES_TO_REQUIRED_DIGEST"
        return {**evidence, **verify_rollout(kubeconfig, NAMESPACE, AGENT_DEPLOYMENT)}

    if not execute:
        evidence["imagePolicy"] = "DIGEST_CHANGE_REQUIRED"
        return evidence

    names = [c.get("name") for c in containers if isinstance(c, dict)]
    set_args = ["set", "image", f"deployment/{AGENT_DEPLOYMENT}", "-n", NAMESPACE]
    set_args += [f"{name}={required_digest}" for name in names if name]
    applied = run(kubectl_arguments(kubeconfig, *set_args), timeout=120)
    if applied.returncode != 0:
        raise RuntimeError(
            f"kubectl set image {AGENT_DEPLOYMENT} failed: {applied.stderr[-800:]}"
        )
    evidence["imagePolicy"] = "CONVERGED_TO_PINNED_DIGEST"
    return {**evidence, **verify_rollout(kubeconfig, NAMESPACE, AGENT_DEPLOYMENT)}


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "")
    if runbook_id != RUNBOOK_ID:
        emit(runbook_id or "UNKNOWN", "FAILED", correlation_id,
             f"this handler only serves {RUNBOOK_ID}")
        return 2
    expected_phrase = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != expected_phrase:
        emit(runbook_id, "REJECTED", correlation_id, "confirmation phrase mismatch")
        return 2
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError:
        emit(runbook_id, "FAILED", correlation_id,
             "KORENET_RUNBOOK_PARAMETERS is not JSON")
        return 2

    try:
        resolved = validate_parameters(runbook_id, BANK, parameters)
    except ValidationError as exc:
        emit(runbook_id, "FAILED", correlation_id, str(exc))
        return 2

    execute = resolved["execute"]
    evidence: dict[str, Any] = {
        "runbookId": runbook_id, "correlationId": correlation_id,
        "bank": BANK["slug"], "namespace": NAMESPACE,
        "cluster": os.environ["SA_BANK_AKS_CLUSTER_NAME"],
        "dryRun": not execute,
    }

    with tempfile.TemporaryDirectory(prefix="bbvaesmm-onboard-") as workdir:
        kubeconfig = acquire_kubeconfig(Path(workdir) / "kubeconfig")
        mutations: list[str] = []
        dns_token: str | None = None
        try:
            # Helm server-side dry-run for the edge release (always performed).
            rendered = run_helm(
                helm_arguments(NAMESPACE, EDGE_RELEASE,
                               resolved["edgeGatewayImage"],
                               resolved["serviceBusNamespaceFqdn"], dry_run=True),
                timeout=300,
            )
            if rendered.returncode != 0:
                raise RuntimeError(
                    f"helm server-side dry-run for {EDGE_RELEASE} failed: "
                    f"{rendered.stderr[-1000:]}"
                )
            evidence["helmDryRun"] = "PASSED"

            verify_namespace_exists(kubeconfig)
            evidence["namespacePreExists"] = True
            evidence["secrets"] = verify_secret_prerequisites(
                kubeconfig, NAMESPACE, resolved["bindings"]
            )
            evidence["bankAgent"] = verify_existing_agent(
                kubeconfig, resolved["image"], execute
            )

            if not execute:
                evidence["status"] = "DRY_RUN_PASSED"
                emit(runbook_id, "COMPLETED", correlation_id,
                     "dry-run passed; execute=true required for mutation",
                     evidence=evidence)
                return 0

            applied = run_helm(
                helm_arguments(NAMESPACE, EDGE_RELEASE,
                               resolved["edgeGatewayImage"],
                               resolved["serviceBusNamespaceFqdn"], dry_run=False),
                timeout=660,
            )
            if applied.returncode != 0:
                raise RuntimeError(
                    f"helm install {EDGE_RELEASE} failed: {applied.stderr[-1000:]}"
                )
            mutations.append(f"helm:{EDGE_RELEASE}")

            evidence["workloads"] = [
                verify_rollout(kubeconfig, NAMESPACE, EDGE_RELEASE),
            ]

            ipv4 = gateway_load_balancer_ipv4(kubeconfig, NAMESPACE, EDGE_RELEASE)
            dns_token = get_azure_management_token()
            write_dns_a_record(dns_token, resolved["dnsZoneResourceId"],
                               BANK["gatewayHost"], ipv4)
            mutations.append("dns")
            evidence["gatewayHost"] = {"host": BANK["gatewayHost"], "ipv4": ipv4}

            evidence["registryRows"] = provision_registry_rows(
                resolved["railsProvisioningEndpoint"], BANK, correlation_id
            )
            evidence["productionEnabled"] = False

            emit(runbook_id, "COMPLETED", correlation_id,
                 "shadow-mode onboarding complete; production_enabled=false",
                 evidence=evidence)
            return 0
        except Exception as exc:  # noqa: BLE001 - exact rollback then report
            rollback_notes: list[str] = []
            for item in reversed(mutations):
                try:
                    if item.startswith("helm:"):
                        release = item.split(":", 1)[1]
                        run_helm(["helm", "uninstall", release,
                                  "--namespace", NAMESPACE], timeout=300)
                        rollback_notes.append(f"uninstalled {release}")
                    elif item == "dns" and dns_token:
                        delete_dns_a_record(
                            dns_token, resolved["dnsZoneResourceId"],
                            BANK["gatewayHost"])
                        rollback_notes.append("dns record removed")
                except Exception as rb_exc:  # noqa: BLE001
                    rollback_notes.append(f"{item} rollback failed: {rb_exc}")
            emit(runbook_id, "FAILED", correlation_id, str(exc),
                 rollback=rollback_notes, evidence=evidence)
            return 2


if __name__ == "__main__":
    sys.exit(main())
