from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
MONITORING = ROOT / "Infrastructure/k8s/korenation/benjii/monitoring-stack.yaml"
VERIFIER = ROOT / "Scripts/Invoke-KoreNetVerificationSuite.ps1"


def test_prometheus_storage_is_time_size_and_wal_bounded() -> None:
    documents = [
        document
        for document in yaml.safe_load_all(MONITORING.read_text(encoding="utf-8"))
        if document
    ]
    deployment = next(document for document in documents if document["kind"] == "Deployment")
    prometheus = next(
        container
        for container in deployment["spec"]["template"]["spec"]["containers"]
        if container["name"] == "prometheus"
    )

    assert "--storage.tsdb.retention.time=7d" in prometheus["args"]
    assert "--storage.tsdb.retention.size=80GB" in prometheus["args"]
    assert "--storage.tsdb.wal-compression" in prometheus["args"]
    assert "--storage.tsdb.min-block-duration=2h" in prometheus["args"]
    assert "--storage.tsdb.max-block-duration=2h" in prometheus["args"]


def test_trading_verifier_uses_the_dedicated_hostname_and_healthz_route() -> None:
    verifier = VERIFIER.read_text(encoding="utf-8")

    contract = next(
        line
        for line in verifier.splitlines()
        if "Key='tier-one-trading-health'" in line
    )
    assert "Hosts=@('trading.korenet.cloud')" in contract
    assert "Paths=@('/healthz')" in contract
    assert "Expect=@(200)" in contract