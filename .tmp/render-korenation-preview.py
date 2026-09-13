import importlib.util
from pathlib import Path

import pytest

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "korenation_view_fixtures",
    root / "services/banking-portal/tests/test_korebank_views.py",
)
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
destination = root / ".tmp/korenation-preview"
destination.mkdir(exist_ok=True)
with pytest.MonkeyPatch.context() as monkeypatch:
    module, api = fixtures.portal.__wrapped__(monkeypatch)
    client = module.app.test_client()
    for name, route in (
        ("cards", "/cards/management"),
        ("payroll", "/payroll"),
        ("accounts", "/accounts"),
        ("login", "/auth/login"),
    ):
        response = client.get(route, headers=fixtures._auth_headers(module))
        assert response.status_code == 200
        (destination / f"{name}.html").write_bytes(response.data)
    assert api.posts == []