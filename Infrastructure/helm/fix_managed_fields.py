#!/usr/bin/env python3
"""
fix_managed_fields.py
Patches managedFields on AKS resources to remove conflicting field-managers
that block helm upgrade --install --server-side.

Categories fixed:
  A) kube-controller-manager owns scale subresource on 21 deployments
  B) kubectl-patch / kubectl-set owns .image on 3 deployments
  C) kubectl-patch owns secret data fields on Secret korenet-secrets
"""

import json
import subprocess
import sys

NAMESPACE = "korenet-umbrella"
CONTEXT   = "akskoreneet-admin"

# ── Category A ──────────────────────────────────────────────────────────────
# Deployments where kube-controller-manager holds scale subresource entries
CAT_A_DEPLOYMENTS = [
    "korenet-umbrella-approvals",
    "korenet-umbrella-cases",
    "korenet-umbrella-channel-sa",
    "korenet-umbrella-clearing-sa",
    "korenet-umbrella-command-dashboard",
    "korenet-umbrella-configmap-governance",
    "korenet-umbrella-glcontrol-sa",
    "korenet-umbrella-module-registry",
    "korenet-umbrella-network-token-service",
    "korenet-umbrella-onboarding-portal",
    "korenet-umbrella-rail-maturity-scoring",
    "korenet-umbrella-rails-provisioning",
    "korenet-umbrella-reporting-platform",
    "korenet-umbrella-sentinel-chat",
    "korenet-umbrella-sre-monitoring",
    "korenet-umbrella-tenant-identity",
    "korenet-umbrella-tenant-provisioning",
    "korenet-umbrella-treasury-sa",
    "korenet-umbrella-universal-settlement",
    "korenet-umbrella-visibility-engine-sa",
]

# ── Category B ──────────────────────────────────────────────────────────────
# Deployments where kubectl-patch or kubectl-set owns the .image field
CAT_B_DEPLOYMENTS = {
    "korenet-umbrella-atomic-settlement": "kubectl-patch",
    "korenet-umbrella-korenet-api":       "kubectl-patch",
    "korenet-umbrella-verify":            "kubectl-set",
}

# ── Category C ──────────────────────────────────────────────────────────────
# Secret where kubectl-patch owns sensitive data fields
CAT_C_SECRET = "korenet-secrets"


# ── helpers ─────────────────────────────────────────────────────────────────

def kubectl(*args):
    cmd = ["kubectl", "--context", CONTEXT, "-n", NAMESPACE, *args]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"kubectl {' '.join(args)} failed:\n{result.stderr}")
    return result.stdout


def get_resource(kind, name):
    raw = kubectl("get", kind, name, "-o", "json")
    return json.loads(raw)


def patch_resource(kind, name, patch_obj):
    patch_str = json.dumps(patch_obj)
    kubectl("patch", kind, name,
            "--type=merge",
            "--patch", patch_str)


def strip_managed_fields(obj, predicate):
    """Return (new_managed_fields, removed_count) after removing entries matching predicate."""
    original = obj.get("metadata", {}).get("managedFields", [])
    kept = [e for e in original if not predicate(e)]
    return kept, len(original) - len(kept)


def apply_managed_fields(kind, name, new_fields):
    """
    Patch managedFields directly via a strategic merge patch on metadata.
    Uses kubectl patch with --subresource='' to stay off SSA path.
    """
    patch = {"metadata": {"managedFields": new_fields}}
    patch_str = json.dumps(patch)
    cmd = [
        "kubectl", "--context", CONTEXT, "-n", NAMESPACE,
        "patch", kind, name,
        "--type=merge",
        "--subresource=",
        "--patch", patch_str,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    # --subresource= not universally supported; fall back to replace
    if result.returncode != 0:
        # Fallback: use replace after setting managedFields in full object
        return False
    return True


def replace_managed_fields(kind, name, full_obj, new_fields):
    """Replace the full object with patched managedFields using kubectl replace --raw."""
    full_obj["metadata"]["managedFields"] = new_fields
    patch_str = json.dumps(full_obj)
    cmd = [
        "kubectl", "--context", CONTEXT, "-n", NAMESPACE,
        "replace", "--raw",
        f"/apis/apps/v1/namespaces/{NAMESPACE}/deployments/{name}",
        "-f", "-",
    ]
    result = subprocess.run(cmd, input=patch_str, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"replace --raw failed for {kind}/{name}:\n{result.stderr}")


def patch_managed_fields_via_annotate_trick(kind, name, full_obj, new_fields):
    """
    Strategy: use kubectl apply --server-side after injecting cleaned managedFields
    into the object — or use a direct JSON patch on /metadata/managedFields.
    """
    full_obj["metadata"]["managedFields"] = new_fields
    # Remove resourceVersion fields that would cause conflicts
    full_obj["metadata"].pop("resourceVersion", None)

    patch_json = json.dumps([
        {"op": "replace", "path": "/metadata/managedFields",
         "value": new_fields}
    ])
    cmd = [
        "kubectl", "--context", CONTEXT, "-n", NAMESPACE,
        "patch", kind, name,
        "--type=json",
        "--patch", patch_json,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"json-patch managedFields failed for {kind}/{name}:\n{result.stderr}"
        )
    print(f"  ✓ Patched {kind}/{name}")


# ── Category A fix ───────────────────────────────────────────────────────────

def fix_category_a():
    print("\n=== Category A: remove kube-controller-manager scale entries ===")
    for name in CAT_A_DEPLOYMENTS:
        try:
            obj = get_resource("deployment", name)
        except RuntimeError as e:
            print(f"  SKIP {name}: {e}")
            continue

        def is_kcm_scale(entry):
            return (
                entry.get("manager") == "kube-controller-manager"
                and entry.get("subresource") == "scale"
            )

        new_fields, removed = strip_managed_fields(obj, is_kcm_scale)
        if removed == 0:
            print(f"  ok   deployment/{name} (no kube-controller-manager scale entries)")
            continue

        try:
            patch_managed_fields_via_annotate_trick("deployment", name, obj, new_fields)
            print(f"  fixed deployment/{name} (removed {removed} entry/entries)")
        except RuntimeError as e:
            print(f"  ERROR deployment/{name}: {e}")


# ── Category B fix ───────────────────────────────────────────────────────────

def fix_category_b():
    print("\n=== Category B: remove kubectl-patch/kubectl-set image ownership ===")
    for name, manager in CAT_B_DEPLOYMENTS.items():
        try:
            obj = get_resource("deployment", name)
        except RuntimeError as e:
            print(f"  SKIP {name}: {e}")
            continue

        def is_image_manager(entry, mgr=manager):
            return entry.get("manager") == mgr

        new_fields, removed = strip_managed_fields(obj, is_image_manager)
        if removed == 0:
            print(f"  ok   deployment/{name} (no {manager} entries)")
            continue

        try:
            patch_managed_fields_via_annotate_trick("deployment", name, obj, new_fields)
            print(f"  fixed deployment/{name} (removed {removed} {manager} entry/entries)")
        except RuntimeError as e:
            print(f"  ERROR deployment/{name}: {e}")


# ── Category C fix ───────────────────────────────────────────────────────────

def fix_category_c():
    print("\n=== Category C: remove kubectl-patch ownership from korenet-secrets ===")
    try:
        obj = get_resource("secret", CAT_C_SECRET)
    except RuntimeError as e:
        print(f"  SKIP secret/{CAT_C_SECRET}: {e}")
        return

    def is_kubectl_patch(entry):
        return entry.get("manager") == "kubectl-patch"

    new_fields, removed = strip_managed_fields(obj, is_kubectl_patch)
    if removed == 0:
        print(f"  ok   secret/{CAT_C_SECRET} (no kubectl-patch entries)")
        return

    patch_json = json.dumps([
        {"op": "replace", "path": "/metadata/managedFields",
         "value": new_fields}
    ])
    cmd = [
        "kubectl", "--context", CONTEXT, "-n", NAMESPACE,
        "patch", "secret", CAT_C_SECRET,
        "--type=json",
        "--patch", patch_json,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  ERROR secret/{CAT_C_SECRET}: {result.stderr}")
    else:
        print(f"  fixed secret/{CAT_C_SECRET} (removed {removed} kubectl-patch entry/entries)")


# ── main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    fix_category_a()
    fix_category_b()
    fix_category_c()
    print("\nDone. Run helm upgrade --install to verify.")
