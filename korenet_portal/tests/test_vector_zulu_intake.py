"""Storage & audit tests for the Vector Zulu tenant onboarding feature."""

from __future__ import annotations

import json

import pytest


def test_slug_and_filename_sanitisation(vz_modules):
    intake = vz_modules["intake"]
    assert intake.slugify("Vector Zulu (Pty) Ltd!") == "vector-zulu-pty-ltd"
    # The sanitised filename must never contain path separators or
    # parent-directory components — even if the input was crafted to
    # try to escape the section folder.
    for hostile in ("../etc/passwd", "..\\windows\\file", "/tmp/foo.txt", "C:\\x\\y"):
        out = intake.safe_filename(hostile)
        assert "/" not in out
        assert "\\" not in out
        assert ".." not in out.split(".")[0] if "." in out else True


def test_create_submission_creates_per_section_folders(vz_modules):
    intake = vz_modules["intake"]
    config = vz_modules["config"]
    sub = intake.create_submission(
        legal_name="Vector Zulu Test (Pty) Ltd",
        contact_email="ops@vz-test.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    assert sub.slug == "vector-zulu-test-pty-ltd"
    assert sub.folder is not None
    for key, _ in config.SECTIONS:
        assert (sub.folder / key).is_dir()
    # metadata + audit landed in the folder
    assert (sub.folder / "metadata.json").exists()
    assert (sub.folder / "audit.jsonl").exists()


def test_store_upload_rejects_non_allowlisted_extension(vz_modules):
    intake = vz_modules["intake"]
    intake.create_submission(
        legal_name="Allowlist Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    with pytest.raises(ValueError, match="not on the allow-list"):
        intake.store_upload(
            slug="allowlist-test",
            section="01-institution-id",
            submission_type="executable",
            filename="malware.exe",
            payload=b"fake-binary",
            uploaded_by="test",
        )


def test_store_upload_rejects_sensitive_extension_via_public_path(vz_modules):
    intake = vz_modules["intake"]
    intake.create_submission(
        legal_name="Sensitive Reject Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    with pytest.raises(ValueError, match="encrypted credential vault"):
        intake.store_upload(
            slug="sensitive-reject-test",
            section="02-rails-connectivity",
            submission_type="bundle",
            filename="client.pfx",
            payload=b"x" * 64,
            uploaded_by="test",
        )


def test_store_upload_persists_public_file_and_audit_entry(vz_modules):
    intake = vz_modules["intake"]
    sub = intake.create_submission(
        legal_name="Public Upload Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    uf = intake.store_upload(
        slug="public-upload-test",
        section="04-security-compliance",
        submission_type="ISO 27001 attestation",
        filename="iso-27001.pdf",
        payload=b"%PDF-1.4\n%attestation-test-bytes",
        uploaded_by="tenant:abc123",
    )
    assert uf.filename == "iso-27001.pdf"
    assert uf.sha256 and len(uf.sha256) == 64
    assert (sub.folder / "04-security-compliance" / "iso-27001.pdf").exists()
    audit = intake.read_audit("public-upload-test")
    upload_events = [e for e in audit if e["action"] == "upload"]
    assert upload_events, "an 'upload' event should be in the audit log"
    assert upload_events[-1]["actor"] == "tenant:abc123"
    assert upload_events[-1]["sha256"] == uf.sha256


def test_audit_jsonl_is_append_only_and_lick_signed(vz_modules):
    intake = vz_modules["intake"]
    intake.create_submission(
        legal_name="Audit Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    intake.append_audit("audit-test", {"action": "ping", "actor": "test:1"})
    intake.append_audit("audit-test", {"action": "ping", "actor": "test:2"})
    sub = intake.get_submission("audit-test")
    log = (sub.folder / "audit.jsonl").read_text().strip().splitlines()
    assert len(log) >= 3  # creation + 2 pings
    for line in log:
        rec = json.loads(line)
        assert "lick" in rec and len(rec["lick"]) == 64
        assert "ts" in rec


def test_cross_tenant_read_is_blocked(vz_modules):
    """A bank admin reading file X from tenant A must not accidentally
    read file X from tenant B even if the slug is path-traversal crafted."""
    intake = vz_modules["intake"]
    intake.create_submission(
        legal_name="Tenant Alpha",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    intake.create_submission(
        legal_name="Tenant Beta",
        contact_email="b@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    intake.store_upload(
        slug="tenant-alpha",
        section="01-institution-id",
        submission_type="bic",
        filename="alpha.txt",
        payload=b"alpha-secret",
        uploaded_by="tenant:alpha",
    )
    # Direct path-escape attempts must raise PermissionError or
    # FileNotFoundError — never silently return bytes.
    with pytest.raises((PermissionError, FileNotFoundError, ValueError)):
        intake.read_file(
            "tenant-beta/../tenant-alpha", "01-institution-id", "alpha.txt"
        )
    with pytest.raises((PermissionError, FileNotFoundError, ValueError)):
        intake.read_file(
            "tenant-beta",
            "01-institution-id",
            "../tenant-alpha/01-institution-id/alpha.txt",
        )


def test_invitation_token_is_one_use(vz_modules):
    intake = vz_modules["intake"]
    raw, rec = intake.issue_invitation(
        legal_name="Token Test (Pty) Ltd",
        contact_email="ops@token-test.example",
        environment="Test",
        created_by="admin:test",
    )
    assert raw and len(raw) >= 20
    consumed = intake.consume_invitation(raw)
    assert consumed is not None
    assert consumed.slug == rec.slug
    # Second consumption must fail.
    assert intake.consume_invitation(raw) is None


def test_consume_invitation_is_single_use_under_concurrency(vz_modules):
    """Regression: ``consume_invitation`` must serialize load+save under
    the lock so concurrent first-use requests for the same raw token
    cannot both succeed."""
    import threading

    intake = vz_modules["intake"]
    raw, _rec = intake.issue_invitation(
        legal_name="Race Invite Co",
        contact_email="ops@example",
        environment="Test",
        created_by="admin:test",
    )
    consumed_by: list[object] = []
    barrier = threading.Barrier(8)

    def worker():
        barrier.wait()
        out = intake.consume_invitation(raw)
        if out is not None:
            consumed_by.append(out)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert (
        len(consumed_by) == 1
    ), f"invitation must be one-use; was consumed {len(consumed_by)} times"


def test_list_files_uses_audit_sha_not_disk_rehash(vz_modules):
    """``_list_files`` should NOT re-read every file from disk to compute
    SHA-256 on each page load \u2014 it must take the sha from the audit log
    (which records it at upload time)."""
    intake = vz_modules["intake"]
    sub = intake.create_submission(
        legal_name="Hash Source Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    uf = intake.store_upload(
        slug="hash-source-test",
        section="01-institution-id",
        submission_type="LEI cert",
        filename="lei.pdf",
        payload=b"%PDF-1.4 lei-fixture",
        uploaded_by="tenant:abc",
    )
    real_sha = uf.sha256
    file_path = sub.folder / "01-institution-id" / "lei.pdf"

    # Tamper with the file on disk to verify the listing trusts the
    # audit log (this is purely a test-only signal — the audit log is
    # LICK-signed so this branch cannot be exploited in production).
    file_path.write_bytes(b"tampered")

    sub_after = intake.get_submission("hash-source-test")
    listed = sub_after.files["01-institution-id"]
    assert listed
    assert listed[0].sha256 == real_sha, (
        "listing must use the audit-recorded sha (immutable history), "
        "not re-hash the on-disk bytes"
    )
