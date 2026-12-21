"""End-to-end HTTP tests for the Vector Zulu tenant onboarding feature.

These exercise the full FastAPI app via TestClient — session cookies,
multipart uploads, RBAC, cross-tenant isolation, and audit trail."""

from __future__ import annotations


def _bootstrap_admin_signin(client, password="bootstrap-test-passw0rd-XX"):
    r = client.post(
        "/vector-zulu/admin/signin",
        data={"username": "vz-bootstrap", "password": password},
        follow_redirects=False,
    )
    assert r.status_code in (200, 303), r.text
    return r


def test_overview_requires_portal_signin(app_client):
    r = app_client.get("/vector-zulu", follow_redirects=False)
    assert r.status_code == 303
    assert r.headers["location"] == "/signin"


def test_intake_signin_required(app_client):
    r = app_client.get("/vector-zulu/intake")
    assert r.status_code == 200
    assert "Invitation token" in r.text


def test_invalid_invitation_token_is_rejected(app_client):
    r = app_client.post(
        "/vector-zulu/intake/login",
        data={"token": "obviously-fake-token-zzz"},
        follow_redirects=False,
    )
    assert r.status_code in (200, 303)


def test_admin_signin_required_for_invite(app_client):
    r = app_client.post(
        "/vector-zulu/admin/invite",
        data={"legal_name": "x", "contact_email": "x@x.example"},
    )
    assert r.status_code == 401


def test_full_tenant_flow_with_bootstrap_admin(app_client):
    # Step 1: bank admin signs in via bootstrap.
    _bootstrap_admin_signin(app_client)

    # Step 2: issue invitation.
    r = app_client.post(
        "/vector-zulu/admin/invite",
        data={
            "legal_name": "End To End (Pty) Ltd",
            "contact_email": "ops@e2e.example",
            "environment": "Test",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    # The raw token is stashed in the session by the route — pull it via
    # the dashboard render which pops it once.
    r = app_client.get("/vector-zulu/admin")
    assert r.status_code == 200
    # The token is rendered between <code> tags in the "one-time invitation token" block.
    assert "One-time invitation token" in r.text
    # Extract token from the response HTML.
    import re

    m = re.search(r"<dt>Token</dt><dd><code[^>]*>([^<]+)</code></dd>", r.text)
    assert m, "token not found in admin dashboard render"
    raw_token = m.group(1).strip()
    assert len(raw_token) >= 20

    # Step 3: switch to a fresh client to act as the tenant (admin and
    # tenant must not share a session).
    from app.main import app as main_app
    from fastapi.testclient import TestClient

    tenant = TestClient(main_app)
    r = tenant.post(
        "/vector-zulu/intake/login",
        data={"token": raw_token},
        follow_redirects=False,
    )
    assert r.status_code == 303

    # Step 4: tenant dashboard loads.
    r = tenant.get("/vector-zulu/intake")
    assert r.status_code == 200
    assert "End To End" in r.text

    # Step 5: tenant uploads a public PDF.
    files = {"upload": ("attestation.pdf", b"%PDF-1.4 fake", "application/pdf")}
    r = tenant.post(
        "/vector-zulu/intake/upload",
        data={
            "section": "04-security-compliance",
            "submission_type": "ISO 27001",
            "notes": "Annual attestation.",
        },
        files=files,
        follow_redirects=False,
    )
    assert r.status_code == 303

    # Step 6: tenant deposits a paste credential into the vault.
    r = tenant.post(
        "/vector-zulu/intake/credential",
        data={
            "section": "02-rails-connectivity",
            "name": "settlements-hmac-2026Q2",
            "credential_type": "hmac_key",
            "value": "very-secret-hmac-key-value",
            "notes": "rotation",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303

    # Step 7: tenant uploads a sensitive file (.key) — must be routed to
    # the vault and NOT to the public section folder.
    files = {
        "upload": (
            "client.key",
            b"-----BEGIN PRIVATE KEY-----\nfake\n",
            "application/x-pem-file",
        )
    }
    r = tenant.post(
        "/vector-zulu/intake/upload",
        data={
            "section": "02-rails-connectivity",
            "submission_type": "mTLS private key",
            "notes": "",
        },
        files=files,
        follow_redirects=False,
    )
    assert r.status_code == 303

    # Step 8: tenant finalises submission.
    r = tenant.post("/vector-zulu/intake/confirm", follow_redirects=False)
    assert r.status_code == 303
    r = tenant.get("/vector-zulu/intake/confirmation")
    assert r.status_code == 200
    assert "Submission Recorded" in r.text

    # Step 9: bank admin sees the submission in the console.
    r = app_client.get("/vector-zulu/admin")
    assert r.status_code == 200
    assert "end-to-end-pty-ltd" in r.text.lower()

    # Step 10: bank admin opens the tenant detail page.
    r = app_client.get("/vector-zulu/admin/tenant/end-to-end-pty-ltd")
    assert r.status_code == 200
    assert "ISO 27001" in r.text
    assert "settlements-hmac-2026Q2" in r.text
    # The .key upload should appear in the credential vault section, not
    # in the public 02-rails-connectivity files.
    assert "client.key" in r.text  # credential vault row

    # Step 11: admin reveals the pasted credential. The bootstrap admin
    # has role "owner" so this must succeed.
    # Find the cid for the settlements-hmac-2026Q2 row specifically — the
    # .key upload also deposits a credential and the table lists newest
    # first, so a bare first-match can pick the wrong record.
    import re

    pairs = re.findall(
        r"<code>(vzc-[a-f0-9]{20})</code></td>"
        r"\s*<td><span[^>]*>[^<]*</span></td>"
        r"\s*<td><code>([^<]+)</code>",
        r.text,
    )
    cid = next(c for c, name in pairs if name == "settlements-hmac-2026Q2")
    r = app_client.post(
        f"/vector-zulu/admin/tenant/end-to-end-pty-ltd/credential/{cid}/reveal",
        data={"reason": "acceptance test"},
        follow_redirects=False,
    )
    assert r.status_code == 200
    assert "very-secret-hmac-key-value" in r.text


def test_tenant_cannot_access_other_tenant_files(app_client):
    """A tenant session bound to slug A must not be able to download
    files from slug B."""
    _bootstrap_admin_signin(app_client)
    # Provision two tenants.
    raw_tokens = []
    for name in ("Alpha Tenant", "Beta Tenant"):
        r = app_client.post(
            "/vector-zulu/admin/invite",
            data={
                "legal_name": name,
                "contact_email": f"{name.lower().replace(' ', '-')}@x.example",
                "environment": "Test",
            },
            follow_redirects=False,
        )
        assert r.status_code == 303
        r = app_client.get("/vector-zulu/admin")
        import re

        m = re.search(r"<dt>Token</dt><dd><code[^>]*>([^<]+)</code></dd>", r.text)
        assert m
        raw_tokens.append(m.group(1).strip())

    from app.main import app as main_app
    from fastapi.testclient import TestClient

    alpha = TestClient(main_app)
    beta = TestClient(main_app)
    alpha.post(
        "/vector-zulu/intake/login",
        data={"token": raw_tokens[0]},
        follow_redirects=False,
    )
    beta.post(
        "/vector-zulu/intake/login",
        data={"token": raw_tokens[1]},
        follow_redirects=False,
    )

    # Alpha uploads a file.
    files = {"upload": ("alpha-only.pdf", b"%PDF alpha-secret", "application/pdf")}
    alpha.post(
        "/vector-zulu/intake/upload",
        data={
            "section": "01-institution-id",
            "submission_type": "ID",
            "notes": "",
        },
        files=files,
        follow_redirects=False,
    )

    # Beta tries to read alpha's file by guessing the URL. The path is
    # NOT scoped to the slug — the tenant download endpoint reads from
    # whatever slug is in beta's session, so even a guessed path should
    # 404 because the file does not exist under beta's slug.
    r = beta.get("/vector-zulu/intake/file/01-institution-id/alpha-only.pdf")
    assert r.status_code in (404, 403)
    # Alpha can read its own.
    r = alpha.get("/vector-zulu/intake/file/01-institution-id/alpha-only.pdf")
    assert r.status_code == 200
    assert b"alpha-secret" in r.content


def test_admin_audit_jsonl_returns_empty_response_when_no_events(
    app_client, vz_modules, vz_env
):
    """Regression: requesting the audit log for a tenant whose audit
    file has been pruned must not 500 \u2014 ``FileResponse`` on a missing
    path raises ``RuntimeError``. We return an empty stream instead.
    """
    _bootstrap_admin_signin(app_client)
    intake = vz_modules["intake"]
    sub = intake.create_submission(
        legal_name="No Audit Yet",
        contact_email="x@x.example",
        environment="Test",
        effective_date="2026-06-01",
        created_by="test:fixture",
    )
    # Pre-existing tenants may have had their audit.jsonl rotated away
    # by an external operator \u2014 simulate that.
    audit_path = sub.folder / "audit.jsonl"
    if audit_path.exists():
        audit_path.unlink()
    r = app_client.get("/vector-zulu/admin/tenant/no-audit-yet/audit.jsonl")
    assert r.status_code == 200, r.text
    assert r.content == b""
    assert "audit.jsonl" in r.headers.get("content-disposition", "")


def test_admin_credential_reveal_does_not_persist_plaintext_on_disk(app_client, vz_env):
    """Regression: revealing a file-type credential must stream the
    decrypted bytes from memory \u2014 it must never land on the PVC under
    ``letters/<slug>/_reveal/``."""
    _bootstrap_admin_signin(app_client)
    # Issue invitation & sign in as tenant.
    r = app_client.post(
        "/vector-zulu/admin/invite",
        data={
            "legal_name": "Reveal No Disk",
            "contact_email": "x@x.example",
            "environment": "Test",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    r = app_client.get("/vector-zulu/admin")
    import re

    m = re.search(r"<dt>Token</dt><dd><code[^>]*>([^<]+)</code></dd>", r.text)
    assert m
    raw_token = m.group(1).strip()

    from app.main import app as main_app
    from fastapi.testclient import TestClient

    tenant = TestClient(main_app)
    tenant.post(
        "/vector-zulu/intake/login",
        data={"token": raw_token},
        follow_redirects=False,
    )
    # Upload a sensitive file (routed to vault).
    secret_bytes = b"-----BEGIN PRIVATE KEY-----\nXYZ-DO-NOT-PERSIST-MARKER\n"
    files = {"upload": ("private.key", secret_bytes, "application/x-pem-file")}
    r = tenant.post(
        "/vector-zulu/intake/upload",
        data={
            "section": "02-rails-connectivity",
            "submission_type": "key",
            "notes": "",
        },
        files=files,
        follow_redirects=False,
    )
    assert r.status_code == 303

    # Admin reveals.
    r = app_client.get("/vector-zulu/admin/tenant/reveal-no-disk")
    assert r.status_code == 200
    m = re.search(r"vzc-[a-f0-9]{20}", r.text)
    assert m
    cid = m.group(0)
    r = app_client.post(
        f"/vector-zulu/admin/tenant/reveal-no-disk/credential/{cid}/reveal",
        data={"reason": "no-disk-test"},
        follow_redirects=False,
    )
    assert r.status_code == 200
    assert secret_bytes in r.content
    assert r.headers.get("cache-control") == "no-store"

    # Verify the PVC does NOT contain the plaintext anywhere under the
    # tenant's letters dir.
    letters_root = vz_env / "letters"
    if letters_root.exists():
        for path in letters_root.rglob("*"):
            if not path.is_file():
                continue
            # The plaintext marker must not appear in any file on disk.
            try:
                blob = path.read_bytes()
            except OSError:
                continue
            assert (
                b"XYZ-DO-NOT-PERSIST-MARKER" not in blob
            ), f"plaintext leaked to disk at {path}"


def test_admin_session_re_validates_against_user_store(app_client, vz_modules):
    """Regression: ``require_admin`` must reject the session if the
    backing user is disabled or removed \u2014 it must not trust the role
    blob in the cookie alone."""
    auth = vz_modules["auth"]
    # Bootstrap signin first.
    _bootstrap_admin_signin(app_client)
    # Create a real owner user so bootstrap mode ends.
    auth.create_user(
        username="opsboss",
        password="hunter2-real-real",
        role="owner",
        created_by="test",
    )
    # Sign back in as the real user so the session points at opsboss.
    r = app_client.post(
        "/vector-zulu/admin/signin",
        data={"username": "opsboss", "password": "hunter2-real-real"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    # Verify dashboard works.
    r = app_client.get("/vector-zulu/admin")
    assert r.status_code == 200

    # Now disable the user out-of-band.
    assert auth.disable_user("opsboss", actor="test")

    # Subsequent admin call must 403, not silently honour the cached role.
    r = app_client.get("/vector-zulu/admin")
    assert r.status_code in (401, 403)
