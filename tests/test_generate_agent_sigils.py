from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = (
    REPO_ROOT / "MSTeamsNotification.Module" / "tools" / "generate_agent_sigils.py"
)


def _load_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("generate_agent_sigils", MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_access_token_uses_default_credential(monkeypatch) -> None:
    module = _load_module()
    credential = Mock()
    credential.get_token.return_value.token = "short-lived-token"
    credential_factory = Mock(return_value=credential)
    monkeypatch.setattr(module, "_default_credential", credential_factory)

    token = module._get_access_token()

    assert token == "short-lived-token"
    credential_factory.assert_called_once_with()
    credential.get_token.assert_called_once_with(
        "https://cognitiveservices.azure.com/.default"
    )


def test_generate_master_sends_bearer_token_without_api_key(
    monkeypatch, tmp_path: Path
) -> None:
    module = _load_module()
    response = Mock()
    response.read.return_value = json.dumps(
        {"data": [{"b64_json": "aW1hZ2U="}]}
    ).encode()
    urlopen = Mock(return_value=response)
    monkeypatch.setattr(module.urllib.request, "urlopen", urlopen)
    get_access_token = Mock(return_value="short-lived-token")
    monkeypatch.setattr(module, "_get_access_token", get_access_token)
    output = tmp_path / "master.png"

    assert module._generate_master("prompt", output)

    get_access_token.assert_called_once_with()
    request = urlopen.call_args.args[0]
    assert request.get_header("Authorization") == "Bearer short-lived-token"
    assert request.get_header("Api-key") is None
    assert output.read_bytes() == b"image"
