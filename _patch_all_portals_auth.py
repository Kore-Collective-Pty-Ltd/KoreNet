"""
Patch ALL portal/dashboard deployments in the default namespace to ensure
correct M365 OIDC auth env vars are set: AZURE_TENANT_ID, AZURE_CLIENT_ID,
AZURE_CLIENT_SECRET, AUTH_SESSION_SECRET, AUTH_REQUIRE_M365_DOMAIN,
KORENET_AUTH_COOKIE_SECURE, AUTH_SUPERADMIN_EMAILS.

Run locally — uses kubectl.
"""
import subprocess
import json

NAMESPACE = "default"
TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
CLIENT_ID = "806affba-91cf-427b-b5bd-2442e24b4961"
M365_DOMAIN = "korenet.cloud"
SUPERADMIN_EMAILS = ",".join(
    [
        "bryan@korenet.cloud",
        "buddyf@korenet.cloud",
        "lara@korenet.cloud",
        "luke@korenet.cloud",
        "guy@korenet.cloud",
        "millicent@korenet.cloud",
        "zaheer@korenet.cloud",
        "brett@korenet.cloud",
        "francis@korenet.cloud",
        "sarah@korenet.cloud",
        "kris@korenet.cloud",
        "michael@korenet.cloud",
        "corne@korenet.cloud",
        "shaun@korenet.cloud",
        "thabiso.mokoena@korenet.cloud",
        "morrisonbank@korenet.cloud",
    ]
)

# Auth env vars to ensure on every portal container
AUTH_ENVS = [
    {"name": "AZURE_TENANT_ID", "value": TENANT_ID},
    {"name": "AZURE_CLIENT_ID", "value": CLIENT_ID},
    {"name": "AZURE_CLIENT_SECRET", "valueFrom": {"secretKeyRef": {"name": "korenet-portal-auth", "key": "AZURE_CLIENT_SECRET"}}},
    {"name": "AUTH_SESSION_SECRET", "valueFrom": {"secretKeyRef": {"name": "korenet-portal-auth", "key": "AUTH_SESSION_SECRET"}}},
    {"name": "AUTH_REQUIRE_M365_DOMAIN", "value": M365_DOMAIN},
    {"name": "KORENET_AUTH_COOKIE_SECURE", "value": "true"},
    {"name": "AUTH_SUPERADMIN_EMAILS", "value": SUPERADMIN_EMAILS},
]

# Replace these even when already present so stale short admin lists or literal
# session secrets are remediated instead of being skipped as "already OK".
FORCE_REPLACE_ENVS = {"AUTH_SESSION_SECRET", "AUTH_SUPERADMIN_EMAILS"}


def run(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return r.stdout.strip(), r.returncode


def get_deployments():
    out, _ = run(f"kubectl get deploy -n {NAMESPACE} --no-headers -o custom-columns=NAME:.metadata.name")
    return [d.strip() for d in out.splitlines() if d.strip()]


def get_deploy_containers(deploy_name):
    """Get container names for a deployment."""
    out, _ = run(f'kubectl get deploy {deploy_name} -n {NAMESPACE} -o jsonpath="{{.spec.template.spec.containers[*].name}}"')
    return out.split()


def get_container_env_indexes(deploy_name, container_idx):
    """Get env var indexes for a specific container keyed by name."""
    out, _ = run(f'kubectl get deploy {deploy_name} -n {NAMESPACE} -o jsonpath="{{.spec.template.spec.containers[{container_idx}].env[*].name}}"')
    return {name: idx for idx, name in enumerate(out.split())}


def patch_deploy(deploy_name, container_idx, envs_to_add, envs_to_replace):
    """Add or replace auth env vars on the specified container."""
    patches = []
    for env in envs_to_add:
        patches.append({"op": "add", "path": f"/spec/template/spec/containers/{container_idx}/env/-", "value": env})
    for env, env_idx in envs_to_replace:
        patches.append({"op": "replace", "path": f"/spec/template/spec/containers/{container_idx}/env/{env_idx}", "value": env})
    patch_json = json.dumps(patches)
    # Use a temp file to avoid shell escaping issues on Windows
    import tempfile, os
    fd, tmp = tempfile.mkstemp(suffix='.json')
    with os.fdopen(fd, 'w') as f:
        f.write(patch_json)
    _, rc = run(f'kubectl patch deploy {deploy_name} -n {NAMESPACE} --type=json -p "$(cat {tmp})"')
    if rc != 0:
        # Try alternative approach
        _, rc = run(f'kubectl patch deploy {deploy_name} -n {NAMESPACE} --type=json --patch-file={tmp}')
    os.unlink(tmp)
    return rc == 0


def main():
    deploys = get_deployments()
    # Filter to portal/dashboard/bank type apps
    keywords = ['portal', 'dashboard', 'bank', 'card', 'bond', 'certif', 'green', 'elite',
                'verification', 'onboarding', 'module', 'vip']
    targets = [d for d in deploys if any(k in d.lower() for k in keywords)]
    print(f"Target deployments: {len(targets)}")

    patched = 0
    skipped = 0
    failed = 0

    for deploy in targets:
        containers = get_deploy_containers(deploy)
        if not containers:
            print(f"  {deploy}: NO CONTAINERS (skipped)")
            skipped += 1
            continue

        # Find the app container (not sidecar)
        # Prefer the container whose name matches the deploy or is not 'african-ai-sidecar'
        app_idx = 0
        for i, c in enumerate(containers):
            if c != 'african-ai-sidecar' and c != 'init-migration':
                app_idx = i
                break

        # Check what's already set
        existing_env_indexes = get_container_env_indexes(deploy, app_idx)

        # Determine what's missing and what must be force-replaced.
        missing = []
        replace = []
        for env in AUTH_ENVS:
            env_name = env["name"]
            if env_name not in existing_env_indexes:
                missing.append(env)
            elif env_name in FORCE_REPLACE_ENVS:
                replace.append((env, existing_env_indexes[env_name]))

        if not missing and not replace:
            print(f"  {deploy}: OK (all auth envs present on container[{app_idx}]={containers[app_idx]})")
            skipped += 1
            continue

        missing_names = [e["name"] for e in missing]
        replace_names = [e["name"] for e, _ in replace]
        print(f"  {deploy}: PATCHING container[{app_idx}]={containers[app_idx]} - adding {missing_names}, replacing {replace_names}")
        if patch_deploy(deploy, app_idx, missing, replace):
            patched += 1
        else:
            print(f"    FAILED to patch {deploy}")
            failed += 1

    print(f"\n{'='*60}")
    print(f"SUMMARY: {patched} patched, {skipped} already OK, {failed} failed")
    print(f"Total targets: {len(targets)}")


if __name__ == "__main__":
    main()
