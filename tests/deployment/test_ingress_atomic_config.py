import hashlib
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "infra" / "ingress-nginx" / "atomic-config"
spec = importlib.util.spec_from_file_location(
    "prepare_ingress_atomic", SOURCE / "prepare_source.py"
)
assert spec and spec.loader
PATCH = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PATCH)


def fixture(tmp_path, monkeypatch):
    target = tmp_path / "internal" / "ingress" / "controller" / "nginx.go"
    target.parent.mkdir(parents=True)
    raw = ("before\n" + PATCH.BEFORE + "\nafter\n").encode()
    target.write_bytes(raw)
    monkeypatch.setattr(PATCH, "NGINX_SOURCE_SHA256", hashlib.sha256(raw).hexdigest())
    return target, raw


def test_preparation_only_replaces_reviewed_publication_and_copies_helpers(
    tmp_path, monkeypatch
):
    target, raw = fixture(tmp_path, monkeypatch)
    report = PATCH.prepare(tmp_path)
    assert (
        target.read_bytes().replace(PATCH.AFTER.encode(), PATCH.BEFORE.encode()) == raw
    )
    assert report["deploymentPerformed"] is False
    assert report["authenticationOrValidationChanges"] is False
    for name, expected in report["helpers"].items():
        assert (
            hashlib.sha256((target.parent / name).read_bytes()).hexdigest() == expected
        )


def test_unreviewed_source_is_rejected_without_mutation(tmp_path, monkeypatch):
    target, raw = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(PATCH, "NGINX_SOURCE_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="Unreviewed"):
        PATCH.prepare(tmp_path)
    assert target.read_bytes() == raw
    assert not (target.parent / "atomic_config.go").exists()


def test_existing_helper_is_not_overwritten(tmp_path, monkeypatch):
    target, raw = fixture(tmp_path, monkeypatch)
    helper = target.parent / "atomic_config.go"
    helper.write_text("existing")
    with pytest.raises(ValueError, match="overwrite"):
        PATCH.prepare(tmp_path)
    assert target.read_bytes() == raw
    assert helper.read_text() == "existing"


def test_unexpected_call_shape_fails_before_mutation(tmp_path, monkeypatch):
    target, _ = fixture(tmp_path, monkeypatch)
    raw = b"unexpected source"
    target.write_bytes(raw)
    monkeypatch.setattr(PATCH, "NGINX_SOURCE_SHA256", hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError, match="exactly one"):
        PATCH.prepare(tmp_path)
    assert target.read_bytes() == raw
