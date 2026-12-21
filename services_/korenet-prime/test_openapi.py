"""Guards the committed OpenAPI contract against drift.

If a route is added/removed/renamed without regenerating openapi.json, this test
fails — keeping the published client contract honest. Regenerate with:

    python -c "import json,app; open('openapi.json','w').write(json.dumps(app.app.openapi(), indent=2))"
"""

from __future__ import annotations

import json
import pathlib

import app as app_module

_SPEC_PATH = pathlib.Path(__file__).parent / "openapi.json"


def test_committed_openapi_matches_app_paths():
    committed = json.loads(_SPEC_PATH.read_text(encoding="utf-8"))
    live = app_module.app.openapi()
    assert set(committed["paths"]) == set(live["paths"]), (
        "openapi.json is out of date — regenerate it (see module docstring)"
    )


def test_committed_openapi_matches_operations():
    committed = json.loads(_SPEC_PATH.read_text(encoding="utf-8"))
    live = app_module.app.openapi()
    def ops(spec):
        return {
            (path, method)
            for path, item in spec["paths"].items()
            for method in item
        }
    assert ops(committed) == ops(live), "openapi.json operations drifted from app"
