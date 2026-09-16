from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
TARGETS = [
    ("bridges-deployment.yaml", "korenet-bridges", "bitcoin-bsc-bridge"),
    ("bridges-deployment.yaml", "korenet-bridges", "ethereum-bsc-bridge"),
    ("bridges-deployment.yaml", "korenet-bridges", "ethereum-polygon-bridge"),
    ("koresafe-validator-wallets.yaml", "koresafe-wallets", "wise-ovex-vale-bridge"),
]


@pytest.mark.parametrize("filename,namespace,name", TARGETS)
def test_bridge_process_readiness_probe(filename, namespace, name):
    path = ROOT / "Infrastructure" / "k8s" / filename
    documents = list(yaml.safe_load_all(path.read_text(encoding="utf-8")))
    matches = [
        document
        for document in documents
        if document
        and document.get("kind") == "Deployment"
        and document["metadata"].get("namespace") == namespace
        and document["metadata"]["name"] == name
    ]
    assert len(matches) == 1
    containers = matches[0]["spec"]["template"]["spec"]["containers"]
    bridges = [container for container in containers if container["name"] == "bridge"]
    assert len(bridges) == 1
    assert bridges[0]["readinessProbe"] == {
        "httpGet": {"path": "/health/ready", "port": 8080},
        "initialDelaySeconds": 10,
        "periodSeconds": 10,
        "timeoutSeconds": 5,
        "failureThreshold": 3,
    }
    assert 8080 in {port["containerPort"] for port in bridges[0]["ports"]}


def test_probe_endpoint_declares_process_only_evidence():
    source = (ROOT / "KoreBridge.Module" / "Program.cs").read_text(encoding="utf-8")
    endpoint = source.split('app.MapGet("/health/ready",', 1)[1].split("}));", 1)[0]
    assert (
        'evidence_basis = "process is serving HTTP; no dependency probed"' in endpoint
    )


@pytest.mark.parametrize("filename", ["Dockerfile", "Dockerfile.recovery"])
def test_container_configures_separate_http_and_grpc_listeners(filename):
    source = (ROOT / "KoreBridge.Module" / filename).read_text(encoding="utf-8")
    environment = dict(
        line[4:].split("=", 1)
        for line in source.splitlines()
        if line.startswith("ENV ")
    )
    assert environment["Kestrel__Endpoints__Http__Url"] == "http://+:8080"
    assert environment["Kestrel__Endpoints__Http__Protocols"] == "Http1"
    assert environment["Kestrel__Endpoints__Grpc__Url"] == "http://+:50051"
    assert environment["Kestrel__Endpoints__Grpc__Protocols"] == "Http2"
    assert "ASPNETCORE_URLS" not in environment
