from __future__ import annotations

import ast
from pathlib import Path


SERVICE_DIR = Path(__file__).resolve().parent


def test_legacy_app_entrypoint_reexports_truthful_app():
    source = (SERVICE_DIR / "app.py").read_text(encoding="utf-8")
    module = ast.parse(source)

    imports = [node for node in module.body if isinstance(node, ast.ImportFrom)]
    assert any(
        node.module == "truthful_app"
        and any(alias.name == "app" for alias in node.names)
        for node in imports
    )


def test_readiness_endpoint_is_public_by_default():
    source = (SERVICE_DIR / "korenet_auth.py").read_text(encoding="utf-8")
    module = ast.parse(source)
    bypass = next(
        node.value
        for node in module.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "_DEFAULT_BYPASS"
            for target in node.targets
        )
    )

    values = {item.value for item in bypass.elts if isinstance(item, ast.Constant)}
    assert "/healthz" in values
    assert "/readyz" in values