from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "Watchdog.Module" / "Services" / "WatchdogService.cs"


def method_body(source: str, method: str, next_method: str) -> str:
    start = source.index(method)
    end = source.index(next_method, start)
    return source[start:end]


def test_watchdog_health_reads_use_local_monitoring_without_recursive_http():
    source = SOURCE.read_text(encoding="utf-8")
    single = method_body(
        source,
        "CheckServiceHealthAsync",
        "CheckAllServicesHealthAsync",
    )
    all_services = method_body(
        source,
        "CheckAllServicesHealthAsync",
        "ConfigureHealthCheckAsync",
    )

    for body in (single, all_services):
        assert "_monitoring.GetAllServicesStatusAsync()" in body
        assert "WATCHDOG_API_ENDPOINT" not in body
        assert "GetAsync(" not in body
        assert "api.korenet.cloud" not in body

    assert "FirstOrDefault" in single
    assert "Select(ToServiceHealth)" in all_services


def test_service_health_mapping_preserves_real_probe_evidence():
    source = SOURCE.read_text(encoding="utf-8")
    mapping = method_body(source, "ToServiceHealth", "ConfigureHealthCheckAsync")

    for field in (
        "status.ServiceId",
        "status.Status",
        "status.LastChecked",
        "status.ResponseTime",
        "status.Message",
        "status.ServiceName",
        "status.Priority",
    ):
        assert field in mapping
    assert 'status.Status == "healthy" ? null : status.Message' in mapping
