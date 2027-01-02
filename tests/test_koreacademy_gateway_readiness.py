"""Guard the Academy status-only gateway contract against deployment drift."""

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_academy_readiness_registration():
    hub = json.loads((ROOT / "config/fleet/mcp-hub.json").read_text(encoding="utf-8"))
    (entry,) = [s for s in hub["servers"] if s["key"].lower() == "koreacademy"]
    assert entry["kind"] == "ControlPlane"
    assert entry["tier"] == "Read"
    manifest = (ROOT / "services/koreacademy/k8s.yaml").read_text(encoding="utf-8")
    resources = {
        d["kind"]: d["spec"]
        for d in yaml.safe_load_all(manifest)
        if d and d.get("kind") in ("Deployment", "Ingress")
    }
    containers = resources["Deployment"]["template"]["spec"]["containers"]
    portal = next(c for c in containers if c["name"] == "koreacademy")
    assert (
        entry["statusPath"]
        == portal["readinessProbe"]["httpGet"]["path"]
        == "/health/ready"
    )
    ingress = resources["Ingress"]
    host = "academy.korenet.cloud"
    assert any(host in tls["hosts"] for tls in ingress["tls"])
    assert any(
        rule["host"] == host
        and path["path"] == "/"
        and path["backend"]["service"]["name"] == "koreacademy"
        for rule in ingress["rules"]
        for path in rule["http"]["paths"]
    )
    assert entry["defaultBaseUrl"] == "https://" + host
    source = (
        ROOT / "KoreNet.API/Services/Gateway/SovereignEndpointRegistry.cs"
    ).read_text(encoding="utf-8")
    (block,) = re.findall(
        r'new\(\)\s*\{\s*Key\s*=\s*"koreacademy"([^}]*)\}', source, re.I
    )
    assert "Kind = SovereignSurfaceKind.ControlPlane" in block
    for field in ("DefaultBaseUrl", "StatusPath", "BaseUrlEnvVar"):
        value = entry[field[0].lower() + field[1:]]
        assert f'{field} = "{value}"' in block
    assert "SendAgentKey = false" in block
    sender = (
        ROOT / "KoreNet.API/Services/Gateway/SovereignGatewayService.cs"
    ).read_text(encoding="utf-8")
    assert re.search(
        r"if \(ep\.SendAgentKey && !string\.IsNullOrWhiteSpace\(agentKey\)\)\s+"
        r'req\.Headers\.TryAddWithoutValidation\("X-Api-Key",',
        sender,
    )
