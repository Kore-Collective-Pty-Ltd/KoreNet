from pathlib import Path
import os
import re
import shutil
import subprocess

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
TARGETS = [
    (
        "deploy/k8s/mcp-bob/deployment.yaml",
        "mcp-bob",
        "korenet-copilot",
        "mcp/bob",
        "8df77cecd40512ca1216ce6a38f46ec6b054f04dea5a27936a7f69f67d2fc9f2",
    ),
    (
        "deploy/k8s/mcp-sql/deployment.yaml",
        "mcp-sql",
        "korenet-copilot",
        "mcp/sql",
        "0508c4089f86ba28d215e160f8bf17de9dd1a9b47d60ef61f7ab7f2481c64bf6",
    ),
    (
        "deploy/k8s/mcp-sql-crm/deployment.yaml",
        "mcp-sql-crm",
        "korenet-copilot",
        "mcp/sql",
        "0508c4089f86ba28d215e160f8bf17de9dd1a9b47d60ef61f7ab7f2481c64bf6",
    ),
    (
        "deploy/k8s/mcp-treasury-ops/deployment.yaml",
        "mcp-treasury-ops",
        "korenet-copilot",
        "mcp/treasury-ops",
        "2b34e499ea0a24ce5498adabb1777c6f602cecff5524a808d5170f4f1e1c9498",
    ),
    (
        "deploy/k8s/mcp-workiq.yaml",
        "mcp-workiq-sharepoint",
        "korenet-copilot",
        "mcp/workiq-sharepoint",
        "604d1d44dde7865502fbab84b5e3797a3294770dce6032b7c4252bfb6587c557",
    ),
    (
        "deploy/omega20/obs-coverage-intelligence/k8s.yaml",
        "mcp-obs-coverage-intelligence",
        "default",
        "mcp-obs-coverage-intelligence-server",
        "c0a4208adceda4c0f84f4d13e07edbd8d4856c1b9ccadf633a47e1d20f06c5a3",
    ),
]


@pytest.mark.parametrize("path,name,namespace,repository,digest", TARGETS)
def test_audited_mcp_images_are_ready_pod_attested_immutable_pins(
    path, name, namespace, repository, digest
):
    documents = yaml.safe_load_all((ROOT / path).read_text(encoding="utf-8"))
    deployments = [
        item
        for item in documents
        if item
        and item.get("kind") == "Deployment"
        and item["metadata"]["name"] == name
    ]
    assert len(deployments) == 1
    deployment = deployments[0]
    assert deployment["metadata"]["namespace"] == namespace
    pod = deployment["spec"]["template"]["spec"]
    assert pod["securityContext"]["runAsNonRoot"] is True
    assert len(pod["containers"]) == 1
    container = pod["containers"][0]
    assert container["image"] == f"korenetsacr.azurecr.io/{repository}@sha256:{digest}"
    assert re.fullmatch(r"[a-f0-9]{64}", digest)
    assert container["readinessProbe"]["httpGet"]["path"]
    assert container["resources"]["limits"]["cpu"]
    assert container["resources"]["limits"]["memory"]
    assert container["securityContext"]["allowPrivilegeEscalation"] is False
    assert container["securityContext"]["readOnlyRootFilesystem"] is True


def obs_rollout_script():
    path = ROOT / "deploy/omega20/obs-coverage-intelligence/azure-devops/pipeline.yml"
    pipeline = yaml.safe_load(path.read_text(encoding="utf-8"))
    deploy = next(stage for stage in pipeline["stages"] if stage["stage"] == "Deploy")
    steps = deploy["jobs"][0]["strategy"]["runOnce"]["deploy"]["steps"]
    script = next(
        step["inputs"]["inlineScript"]
        for step in steps
        if step.get("task") == "AzureCLI@2"
    )
    return script


def test_obs_pipeline_resolves_and_validates_digests_before_rollout():
    script = obs_rollout_script()
    assert "set -euo pipefail" in script
    assert script.count("--query digest -o tsv") == 2
    assert "^sha256:[a-f0-9]{64}$" in script
    assert script.index("INVALID_IMAGE_DIGEST") < script.index("kubectl set image")
    assert "$(mcpImage)@$mcpDigest" in script
    assert "$(obsImage)@$obsDigest" in script


@pytest.mark.parametrize("digest", ["sha256:" + "a" * 64, "", "sha256:invalid"])
def test_obs_pipeline_executes_only_digest_bound_images(digest):
    git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
    bash = (
        str(git_bash)
        if os.name == "nt" and git_bash.is_file()
        else shutil.which("bash")
    )
    if bash is None:
        pytest.skip(
            "Bash is required to execute the existing Azure DevOps shell script"
        )
    script = obs_rollout_script()
    values = {
        "acrName": "korenetsacr",
        "obsImage": "omega20-obs-coverage-intelligence",
        "mcpImage": "mcp-obs-coverage-intelligence-server",
        "imageTag": "test",
        "resourceGroup": "test-resource-group",
        "aksCluster": "test-cluster",
        "Build.BuildId": "test-build",
    }
    for name, value in values.items():
        script = script.replace(f"$({name})", value)
    harness = """
az() {
  if [[ "$1" == "acr" ]]; then printf '%s\\n' "$TEST_DIGEST_RESULT"; fi
}
kubectl() { printf 'KUBECTL'; printf ' [%s]' "$@"; printf '\\n'; }
"""
    result = subprocess.run(
        [bash, "-s"],
        input=harness + script,
        capture_output=True,
        text=True,
        env={**os.environ, "TEST_DIGEST_RESULT": digest},
        timeout=20,
    )
    if re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        assert result.returncode == 0, result.stderr
        assert (
            f"[obs=korenetsacr.azurecr.io/omega20-obs-coverage-intelligence@{digest}]"
            in result.stdout
        )
        assert (
            f"[mcp=korenetsacr.azurecr.io/mcp-obs-coverage-intelligence-server@{digest}]"
            in result.stdout
        )
    else:
        assert result.returncode != 0
        assert "INVALID_IMAGE_DIGEST" in result.stderr
        assert "KUBECTL" not in result.stdout
