from pathlib import Path


SCRIPT = (
    Path(__file__).resolve().parents[1] / "Scripts/Align-ManagedServicesConfig.ps1"
)


def test_legacy_database_alignment_fails_before_file_writes():
    source = SCRIPT.read_text(encoding="utf-8")
    replacements = source.split("$managed = @{", 1)[1].split("\n}", 1)[0]
    assert "postgres" not in replacements.lower()
    assert "redis-master.korenet" in replacements
    assert "$legacyDatabaseFiles.Count -gt 0" in source
    barrier_index = source.index("$legacyDatabaseFiles.Count -gt 0")
    assert barrier_index < source.index("Set-Content")
    assert "throw \"Legacy database configuration found" in source
    assert "korenet-servicebus.servicebus.windows.net" in source
