from __future__ import annotations

import argparse
from pathlib import Path

import yaml


def validate(repo_root: Path, require_live_inputs: bool) -> list[str]:
    catalog_path = repo_root / "config" / "banks" / "emirates-banks.yaml"
    manifest_path = (
        repo_root / "Infrastructure" / "k8s" / "korenet-portal" / "deployment.yaml"
    )
    pvc_path = repo_root / "Infrastructure" / "k8s" / "korenet-portal" / "pvc.yaml"
    catalog = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
    manifest_text = manifest_path.read_text(encoding="utf-8")
    # deployment.yaml is a multi-document manifest (Deployment + PodDisruptionBudget);
    # the contract under test is the Deployment document.
    deployment = next(
        (
            doc
            for doc in yaml.safe_load_all(manifest_text)
            if doc and doc.get("kind") == "Deployment"
        ),
        {},
    )
    pvc = yaml.safe_load(pvc_path.read_text(encoding="utf-8"))
    errors: list[str] = []

    tenants = catalog.get("spec", {}).get("tenants", [])
    if {tenant.get("bankCode") for tenant in tenants} != {"ENBD", "EIB"}:
        errors.append("catalog must contain exactly ENBD and EIB")
    if deployment.get("metadata", {}).get("name") != "korenet-portal":
        errors.append(
            "Emirates tenants must enhance the existing korenet-portal Deployment"
        )
    if pvc.get("metadata", {}).get("name") != "korenet-portal-data":
        errors.append("existing portal tenant-intake PVC is missing")
    if "KORENET_TENANT_INTAKE_CREDENTIAL_KEY" not in manifest_text:
        errors.append("existing portal credential encryption key is not injected")
    if (repo_root / "deploy" / "k8s" / "emirates-banks").exists():
        errors.append("duplicate Emirates deployment directory must not exist")

    for tenant in tenants:
        if not tenant.get("credentialAllowlist"):
            errors.append(f"{tenant.get('bankCode')}: credential allowlist is empty")
        if len(tenant.get("credentialAllowlist", [])) != len(
            set(tenant.get("credentialAllowlist", []))
        ):
            errors.append(
                f"{tenant.get('bankCode')}: credential allowlist has duplicates"
            )

    if require_live_inputs:
        defaults = catalog["spec"]["defaults"]
        if not defaults["network"].get("sourceCidrs"):
            errors.append("bank source CIDR allowlist is empty")
        if not defaults["network"].get("outboundDestinations"):
            errors.append("bank outbound destination allowlist is empty")
        if defaults.get("productionEnabled") is not True:
            errors.append("catalog productionEnabled is not true")
        for tenant in tenants:
            if tenant.get("bicValidationState") != "BANK_CONFIRMED":
                errors.append(f"{tenant['bankCode']}: BIC is not bank-confirmed")
            if any(
                rail.get("state") != "BANK_CERTIFIED"
                for rail in tenant.get("rails", [])
            ):
                errors.append(
                    f"{tenant['bankCode']}: one or more rails are not bank-certified"
                )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--require-live-inputs", action="store_true")
    args = parser.parse_args()
    errors = validate(args.repo_root.resolve(), args.require_live_inputs)
    if errors:
        for error in errors:
            print(f"BLOCKED: {error}")
        return 1
    print("Emirates bank rollout contract is valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
