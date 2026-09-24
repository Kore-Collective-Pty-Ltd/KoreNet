"""Encryption-at-rest tests for the Vector Zulu credential vault."""

from __future__ import annotations

import pytest


def test_paste_deposit_round_trips_under_fernet(vz_modules):
    intake = vz_modules["intake"]
    credentials = vz_modules["credentials"]
    intake.create_submission(
        legal_name="Cred Round Trip",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    rec = credentials.deposit_paste(
        slug="cred-round-trip",
        section="02-rails-connectivity",
        name="settlements-hmac-2026Q2",
        credential_type="hmac_key",
        value="super-secret-hmac-key-do-not-share",
        deposited_by="tenant:abc",
    )
    assert rec.cid.startswith("vzc-")
    assert rec.payload_size == len("super-secret-hmac-key-do-not-share")
    revealed_rec, plaintext = credentials.reveal(
        slug="cred-round-trip",
        cid=rec.cid,
        actor="admin:owner-test",
        actor_role="owner",
        reason="acceptance test",
    )
    assert plaintext == b"super-secret-hmac-key-do-not-share"
    assert revealed_rec.cid == rec.cid


def test_blob_on_disk_is_not_plaintext(vz_modules, vz_env):
    intake = vz_modules["intake"]
    credentials = vz_modules["credentials"]
    intake.create_submission(
        legal_name="Cred Disk Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    plaintext_value = "PLAINTEXT-MARKER-DEADBEEF"
    rec = credentials.deposit_paste(
        slug="cred-disk-test",
        section="01-institution-id",
        name="marker",
        credential_type="api_key",
        value=plaintext_value,
        deposited_by="tenant:abc",
    )
    blob_path = vz_env / "intake" / rec.slug / "_credentials" / f"{rec.cid}.enc"
    assert blob_path.exists()
    raw = blob_path.read_bytes()
    # The plaintext marker MUST NOT appear in the ciphertext.
    assert plaintext_value.encode() not in raw
    # Fernet tokens start with the byte 0x80 (version 0x80).
    assert raw.startswith(b"gAAAAA") or raw[0] == 0x80


def test_non_owner_cannot_reveal(vz_modules):
    intake = vz_modules["intake"]
    credentials = vz_modules["credentials"]
    intake.create_submission(
        legal_name="RBAC Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    rec = credentials.deposit_paste(
        slug="rbac-test",
        section="01-institution-id",
        name="api_key",
        credential_type="api_key",
        value="secret",
        deposited_by="tenant:abc",
    )
    for bad_role in ("processor", "auditor", "", "admin"):
        with pytest.raises(PermissionError):
            credentials.reveal(
                slug="rbac-test",
                cid=rec.cid,
                actor="admin:bad",
                actor_role=bad_role,
                reason="should-be-denied",
            )


def test_reveal_writes_audit_event_with_actor(vz_modules):
    intake = vz_modules["intake"]
    credentials = vz_modules["credentials"]
    intake.create_submission(
        legal_name="Reveal Audit",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    rec = credentials.deposit_paste(
        slug="reveal-audit",
        section="02-rails-connectivity",
        name="endpoint-secret",
        credential_type="client_secret",
        value="reveal-me",
        deposited_by="tenant:t1",
    )
    credentials.reveal(
        slug="reveal-audit",
        cid=rec.cid,
        actor="admin:bryan",
        actor_role="owner",
        reason="bilateral-alignment",
    )
    audit = intake.read_audit("reveal-audit")
    reveal_events = [e for e in audit if e["action"] == "credential_revealed"]
    assert reveal_events, "credential_revealed must be in audit"
    e = reveal_events[-1]
    assert e["actor"] == "admin:bryan"
    assert e["actor_role"] == "owner"
    assert e["reason"] == "bilateral-alignment"
    assert e["cid"] == rec.cid
    assert e["ciphertext_sha256"] == rec.ciphertext_sha256


def test_file_deposit_via_intake_upload_routes_to_vault(vz_modules):
    """A sensitive extension uploaded through ``intake.store_upload`` is
    rejected — the route layer must redirect it to the vault. Verify the
    route helper ``is_sensitive_extension`` returns True for the matrix."""
    intake = vz_modules["intake"]
    for fname in [
        "client.pfx",
        "bundle.p12",
        "rails.key",
        "ts.jks",
        "blob.enc",
        "pgp.asc",
    ]:
        assert intake.is_sensitive_extension(fname), fname
    for fname in [
        "letter.pdf",
        "ca.cer",
        "ca.crt",
        "ca.pem",
        "config.json",
        "notes.txt",
    ]:
        assert not intake.is_sensitive_extension(fname), fname


def test_revoke_removes_ciphertext_but_keeps_metadata(vz_modules):
    intake = vz_modules["intake"]
    credentials = vz_modules["credentials"]
    intake.create_submission(
        legal_name="Revoke Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    rec = credentials.deposit_paste(
        slug="revoke-test",
        section="01-institution-id",
        name="dead-cred",
        credential_type="password",
        value="rotated-out",
        deposited_by="tenant:x",
    )
    ok = credentials.revoke(
        slug="revoke-test",
        cid=rec.cid,
        actor="admin:bryan",
        actor_role="owner",
        reason="rotation 2026-Q3",
    )
    assert ok
    after = credentials.get("revoke-test", rec.cid)
    assert after is not None
    assert "REVOKED" in after.notes
    # Subsequent reveal must fail because ciphertext is gone.
    with pytest.raises(FileNotFoundError):
        credentials.reveal(
            slug="revoke-test",
            cid=rec.cid,
            actor="admin:bryan",
            actor_role="owner",
            reason="after-revoke",
        )


def test_rejects_oversize_paste(vz_modules):
    intake = vz_modules["intake"]
    credentials = vz_modules["credentials"]
    intake.create_submission(
        legal_name="Oversize Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    with pytest.raises(ValueError, match="64 KiB cap"):
        credentials.deposit_paste(
            slug="oversize-test",
            section="01-institution-id",
            name="huge",
            credential_type="other",
            value="x" * (64 * 1024 + 1),
            deposited_by="tenant:x",
        )


def test_unknown_section_rejected(vz_modules):
    intake = vz_modules["intake"]
    credentials = vz_modules["credentials"]
    intake.create_submission(
        legal_name="Bad Section Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    with pytest.raises(ValueError, match="unknown section"):
        credentials.deposit_paste(
            slug="bad-section-test",
            section="99-something-else",
            name="x",
            credential_type="api_key",
            value="x",
            deposited_by="tenant:x",
        )


def test_concurrent_revoke_and_deposit_do_not_lose_records(vz_modules):
    """Regression: ``revoke()`` must hold the lock across load+save so a
    concurrent ``deposit_paste`` on the same tenant slug cannot have its
    index entry silently overwritten by a stale revoke save.

    This is a probabilistic test \u2014 we run a tight loop of ``revoke``
    and ``deposit_paste`` from different threads against the same slug
    and assert that every deposit's cid is still present in the index
    when both threads are done.
    """
    import threading

    intake = vz_modules["intake"]
    credentials = vz_modules["credentials"]
    intake.create_submission(
        legal_name="Race Test",
        contact_email="a@b.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    slug = "race-test"
    deposited_cids: list[str] = []
    errors: list[BaseException] = []

    def depositor():
        try:
            for i in range(50):
                rec = credentials.deposit_paste(
                    slug=slug,
                    section="01-institution-id",
                    name=f"dep-{i}",
                    credential_type="api_key",
                    value=f"value-{i}",
                    deposited_by="tenant:race",
                )
                deposited_cids.append(rec.cid)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    def revoker():
        try:
            seed = credentials.deposit_paste(
                slug=slug,
                section="01-institution-id",
                name="seed",
                credential_type="api_key",
                value="seed",
                deposited_by="tenant:race",
            )
            deposited_cids.append(seed.cid)
            for _ in range(50):
                credentials.revoke(
                    slug=slug,
                    cid=seed.cid,
                    actor="admin:race",
                    actor_role="owner",
                    reason="loop",
                )
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    t1 = threading.Thread(target=depositor)
    t2 = threading.Thread(target=revoker)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert not errors, f"race threw: {errors!r}"
    listed = {rec.cid for rec in credentials.list_credentials(slug)}
    for cid in deposited_cids:
        assert cid in listed, f"cid {cid} silently dropped by concurrent revoke"
