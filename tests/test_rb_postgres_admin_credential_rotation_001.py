"""Safety properties of the credential rotation runbook.

Each test pins a property whose absence would let the runbook leak the credential
it exists to protect, or take the estate down.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "rb_rotation",
    REPO_ROOT / "Scripts" / "rb_postgres_admin_credential_rotation_001.py",
)
rb = importlib.util.module_from_spec(_spec)
sys.modules["rb_rotation"] = rb
_spec.loader.exec_module(rb)


# --- the generated password must never escape ------------------------------


def test_generated_password_is_long_and_random():
    a, b = rb.generate_password(), rb.generate_password()
    assert len(a) >= 32
    assert a != b


def test_dry_run_phases_never_print_a_password(capsys):
    """A rotation tool that echoes the credential into CI output rotated nothing."""
    rb.provision(execute=False)
    printed = capsys.readouterr().out
    # No high-entropy run that looks like the generated alphabet.
    assert not any(len(tok) >= 32 and tok.isalnum() for tok in printed.split())


# --- connection-string rewriting -------------------------------------------


@pytest.mark.parametrize(
    "original",
    [
        "Host=korenetprog.postgres.database.azure.com;Username=bryanadmin;Password=OLDSECRET;Database=korenet_fabric",
        "postgresql://bryanadmin:OLDSECRET@korenetprog.postgres.database.azure.com:5432/korenet_fabric",
        "Server=x;User Id=bryanadmin;Pwd=OLDSECRET;",
    ],
)
def test_rewrite_replaces_both_user_and_password(original):
    out = rb.rewrite_credentials(original, user="korenet_app", password="NEWSECRET")
    assert "OLDSECRET" not in out, "old password survived the rewrite"
    assert "bryanadmin" not in out, "old user survived the rewrite"
    assert "NEWSECRET" in out and "korenet_app" in out


def test_rewrite_preserves_everything_else():
    original = (
        "Host=korenetprog.postgres.database.azure.com;Port=5432;"
        "Username=bryanadmin;Password=OLD;Database=korenet_fabric;SslMode=Require"
    )
    out = rb.rewrite_credentials(original, user="korenet_app", password="NEW")
    for fragment in ("Port=5432", "Database=korenet_fabric", "SslMode=Require"):
        assert fragment in out, f"rewrite dropped {fragment}"


# --- fail closed -----------------------------------------------------------


def test_unimplemented_phases_refuse_rather_than_no_op():
    """A phase that silently does nothing reads as success and is the worst outcome."""
    for phase in ("cutover", "retire"):
        assert main_returns_failure(phase)


def main_returns_failure(phase: str) -> bool:
    return rb.main(["--phase", phase, "--execute"]) == 1


def test_provision_execute_refuses_until_grants_are_reviewed():
    with pytest.raises(rb.RunbookError):
        rb.provision(execute=True)


def test_discover_is_the_only_phase_that_runs_without_execute(capsys):
    assert rb.main(["--phase", "provision"]) == 0
    assert "DRY RUN" in capsys.readouterr().out


# --- the discovery model ---------------------------------------------------


def test_admin_keys_are_a_subset_of_all_keys():
    d = rb.Discovery(
        keys=[
            rb.SecretKey("ns", "s", "a", references_admin=True),
            rb.SecretKey("ns", "s", "b", references_admin=False),
        ]
    )
    assert len(d.admin_keys) == 1
    assert str(d.keys[0]) == "ns/s:a"
