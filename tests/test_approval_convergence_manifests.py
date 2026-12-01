from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_signer_and_executor_use_one_registry_and_approved_revision():
    proposals = [
        ROOT
        / "deploy"
        / "k8s"
        / "mcp-sovereign-signing"
        / "approval.deployment.proposal.yaml",
        ROOT
        / "deploy"
        / "k8s"
        / "mcp-runbook-executor"
        / "authority-convergence.deployment.proposal.yaml",
    ]
    for path in proposals:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
        pod = document["spec"]["template"]["spec"]
        container = pod["containers"][0]
        pin = next(
            e
            for e in container["env"]
            if e["name"] == "KORENET_AUTHORITY_REGISTRY_SHA256"
        )
        assert pin["valueFrom"]["configMapKeyRef"] == {
            "name": "mcp-approval-convergence",
            "key": "AUTHORITY_REGISTRY_SHA256",
            "optional": False,
        }
        registry = next(
            v["secret"]
            for v in pod["volumes"]
            if "secret" in v
            and v["secret"]["secretName"] == "korenet-trusted-authorities"
        )
        assert registry["items"] == [{"key": "registry-json", "path": "registry.json"}]
        assert registry["optional"] is False
        assert all(m["readOnly"] for m in container["volumeMounts"])
        assert not any("subPath" in m for m in container["volumeMounts"])
        if document["metadata"]["name"] == "mcp-sovereign-signing":
            binding_pin = next(
                e
                for e in container["env"]
                if e["name"] == "KORENET_APPROVAL_BINDINGS_SHA256"
            )
            assert binding_pin["valueFrom"]["configMapKeyRef"] == {
                "name": "mcp-approval-convergence",
                "key": "APPROVAL_BINDINGS_SHA256",
                "optional": False,
            }
