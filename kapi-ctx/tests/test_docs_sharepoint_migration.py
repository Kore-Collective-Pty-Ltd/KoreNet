from pathlib import Path, PurePosixPath

import pytest

from Scripts import migrate_static_to_sharepoint as migration


def test_destination_preserves_relative_path_and_scope():
    assert migration.destination_for(PurePosixPath("artifacts/a/report.pdf")) == (
        "06-Kore-Corpus/Artifacts/a/report.pdf"
    )
    assert migration.destination_for(PurePosixPath("evidence/run/result.json")) == (
        "06-Kore-Corpus/Evidence/run/result.json"
    )
    with pytest.raises(ValueError):
        migration.destination_for(PurePosixPath("docs/design.md"))


def test_build_plan_fails_closed_for_missing_tracked_file(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        migration.build_plan(
            tmp_path, [PurePosixPath("artifacts/missing.pdf")]
        )


def test_tracked_blob_bytes_reads_git_objects_without_checkout(tmp_path: Path):
    import subprocess

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    source = tmp_path / "artifacts" / "proof.pdf"
    source.parent.mkdir()
    source.write_bytes(b"proof")
    subprocess.run(["git", "-C", str(tmp_path), "add", "artifacts/proof.pdf"], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "test",
        ],
        check=True,
    )
    source.unlink()
    assert migration.tracked_blob_bytes(
        tmp_path, [PurePosixPath("artifacts/proof.pdf")]
    ) == 5


def test_receipt_must_be_outside_repository(tmp_path: Path):
    with pytest.raises(ValueError):
        migration._receipt_path(str(tmp_path / "receipt.json"), tmp_path)
    expected = (tmp_path.parent / "receipt.json").resolve()
    assert migration._receipt_path(str(expected), tmp_path) == expected


def test_migrate_requires_verified_remote_item(tmp_path: Path, monkeypatch):
    source = tmp_path / "proof.pdf"
    source.write_bytes(b"verified")
    monkeypatch.setattr(migration, "_upload", lambda *args: {"id": "upload"})
    monkeypatch.setattr(
        migration,
        "_verify",
        lambda *args: {
            "id": "item-1",
            "webUrl": "https://example/item",
            "size": 8,
        },
    )
    result = migration.migrate(
        [
            (
                source,
                PurePosixPath("artifacts/proof.pdf"),
                "06-Kore-Corpus/Artifacts/proof.pdf",
            )
        ],
        "token",
        "drive",
    )
    assert result[0].sharepoint_item_id == "item-1"
    assert result[0].bytes == 8
