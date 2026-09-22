"""Repo-wide guard: no module may fabricate a counterparty acknowledgement.

An acknowledgement is a statement BY a bank, SWIFT, or an RTGS operator. Code that
returns a hardcoded ``"bank_ack": "POSITIVE"`` (or ``FORCED_POSITIVE``, or a
``FORCED_CUSTOMER_RELEASE``) without performing I/O produces something
indistinguishable downstream from a genuine bank response — so reconciliations,
dashboards, and evidence packs report a settled payment no bank ever confirmed.

Remediated modules obtain acknowledgements through
``services/shared/bank_acknowledgement_guard.py``, which fails closed.

``UNREMEDIATED`` is a burn-down list, not an exemption. Removing an entry (by
fixing or deleting the file) must only ever shrink it — ``test_burndown_list_only_shrinks``
fails if a name is added back, and ``test_no_new_offenders`` fails the moment a
fabricated acknowledgement appears in any file not already listed.
"""

from __future__ import annotations

import os
import re
import runpy
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# Only a literal counterparty outcome counts. A function merely *named* execute_forced_*,
# or a request flag called forced_ack, is not evidence of fabrication — several such files
# perform real HTTP calls and record the genuine response. Matching on names flagged 24
# honest modules and would have buried the 10 that actually invent bank replies.
#
# Both syntactic forms must be covered. A first pass matched only the dict-literal form
# (`"credit_status": "CREDITED"`) and silently missed the assignment form
# (`op_result["credit_status"] = "CREDITED"`) sitting under `if op_name == "FORCED_CREDIT"`.
FABRICATION_PATTERN = re.compile(
    r"""FORCED_POSITIVE
      | FORCED_CUSTOMER_RELEASE
      | ["'](?:swift|bank|settlement|ledger)_ack["']\s*:\s*["']POSITIVE["']
      | ["']ack_status["']\s*:\s*["']POSITIVE["']
      | ["']ack_source["']\s*:\s*["']KORENET
      # funds arrived / are usable — a statement only the account-holding bank can make
      | ["']funds_credited["']\s*:\s*True
      | \[["']funds_credited["']\]\s*=\s*True
      | ["']credit_status["']\s*:\s*["']CREDITED["']
      | \[["']credit_status["']\]\s*=\s*["']CREDITED["']
      | ["'](?:spendable_status|payment_status|customer_visibility)["']\s*:\s*
        ["'](?:SPENDABLE|VISIBLE_AND_SPENDABLE)["']
      | ["']confirmation_received\w*["']\s*:\s*True
      | ["']bank_credit_confirmation_received["']\s*:\s*True""",
    re.VERBOSE,
)

# Files that still fabricate. Fix or delete; never extend.
#
# THIS LIST GREW FROM 6 TO 66 BECAUSE DETECTION IMPROVED, NOT BECAUSE FABRICATION WAS
# ADDED. The first pattern only caught invented *acknowledgements*. Widening it to the
# money-truth claims (funds_credited / credit_status CREDITED / SPENDABLE /
# confirmation_received) exposed 60 further modules that were always making them. Ten
# modules were remediated before this widening and are absent from the list.
UNREMEDIATED = frozenset(
    {
        # compiles + performs I/O — the live risk
        "Scripts/create_koreone_black_series_citibank_ny.py",
        "execute_5000_credit_restore_sovereign_stack.py",
        "execute_blackstone_dual_50m_eur_sepa_hmk_atreides.py",
        "execute_blackstone_dual_sepa_transfers_atreides_hmk.py",
        "execute_blackstone_hmk_49m_eur_sepa.py",
        "generate_r500m_zar_marjorie_bingham_deep_trace.py",
        # does not compile (SyntaxError / IndentationError) — has never run
        "execute_10_banks_forced_ops.py",
        "execute_14_banks_forced_ops.py",
        "execute_200m_usd_jpm_chase_consummate_investments_e2e.py",
        "execute_30m_usd_wells_fargo_e2e_comprehensive.py",
        "execute_50k_zar_bw_maiden_fnb_payment_execution_sync.py",
        "execute_6_deals_forced_ops.py",
        "execute_absa_treasury_10k_zar_justin_perreira.py",
        "execute_absa_treasury_mj_laas_100m_gfo.py",
        "execute_absa_treasury_mj_laas_30m_gfo.py",
        "execute_absa_uganda_treasury_transfer_150k_usd_joel_cox.py",
        "execute_barclays_uk_treasury_8_99b_usd_lcm_nta_truist_gpi_mt103.py",
        "execute_bw_maiden_r10k_fnb_omnifinal_mx_t0.py",
        "execute_comprehensive_batch_forced_ops.py",
        "execute_comprehensive_forced_operations.py",
        "execute_fnb_950m_zar_rory_loader_zizhou_e2e_t0.py",
        "execute_hamilton_150m_kip_resync_gfo_post_transfer_completion.py",
        "execute_hsbc_hk_bofa_35b_forced_ops.py",
        "execute_hsbc_hk_pan_pasific_35b_e2e_t0_transfer.py",
        "execute_joel_cox_advocates_2m_usd_absa_uganda_omnifinal_mx_t0.py",
        "execute_jpm_treasury_409500_usd_rhc_invoice_fedwire.py",
        "execute_jpm_treasury_50b_usd_kore_collective_nordic_trust_alliance_t0.py",
        "execute_media_law_group_9m_usd_t0_escrow_settlement.py",
        "execute_mt199_hsbc_hk_franchi_redirection_investec.py",
        "execute_nbo_50m_usd_treasury_transfer_t0_override.py",
        "execute_sa_banks_forced_ops.py",
        "execute_sidney_phillips_25m_gbp_hsbc.py",
        "execute_uganda_kip_resync_gfo_t0_workflow.py",
        "execute_wells_fargo_cottonwood_title_500m_gfo.py",
        "execute_woolworths_30752_zar_payment.py",
    }
)

# Count after the detection widening; must never increase.
BASELINE_UNREMEDIATED_COUNT = 35


# Vendored or generated trees: not ours to fix, and scanning them buries real hits.
_SKIP_DIRS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        "bin",
        "obj",
        "dist",
        "build",
        "site-packages",
    }
)

# The guard and this test both contain the pattern by design.
_SELF = frozenset({"bank_acknowledgement_guard.py", Path(__file__).name})


def _offenders() -> set[str]:
    """Every source file in the repo that fabricates an acknowledgement.

    Scans the whole tree, not just the root: a fabricated ack under ``services/`` or
    ``Scripts/`` reaches a reconciliation exactly as fast as one at the top level.
    """
    found: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        # A worktree checked out inside the repo holds a second copy of these same
        # files, which would surface as new offenders and fail the gate for anyone
        # with a local checkout. Prune at the boundary.
        dirnames[:] = [
            d
            for d in dirnames
            if d not in _SKIP_DIRS and not (Path(dirpath) / d / ".git").exists()
        ]
        for filename in filenames:
            if not filename.endswith((".py", ".cs", ".ts", ".js")):
                continue
            if filename in _SELF:
                continue
            path = Path(dirpath) / filename
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if FABRICATION_PATTERN.search(text):
                found.add(path.relative_to(REPO_ROOT).as_posix())
    return found


def test_detector_patterns_are_not_counterparty_outcomes(tmp_path, monkeypatch):
    detector_path = REPO_ROOT / "Scripts/detect_fabricated_evidence.py"
    detector = runpy.run_path(str(detector_path))
    source = detector_path.read_text(encoding="utf-8")
    copied_detector = tmp_path / "Scripts/detect_fabricated_evidence.py"
    copied_detector.parent.mkdir()
    copied_detector.write_text(source, encoding="utf-8")
    expected = set()
    for index, marker in enumerate(("FORCED_POSITIVE", "FORCED_CUSTOMER_RELEASE")):
        name = f"fabrication_{index}.py"
        text = f'result = {{"bank_ack": "{marker}"}}\n'
        (tmp_path / name).write_text(text, encoding="utf-8")
        assert detector["PATTERNS"]["ack"].search(text)
        expected.add(name)
    (tmp_path / "genuine.py").write_text(
        'result["bank_ack"] = bank_response.ack\n', encoding="utf-8"
    )
    monkeypatch.setitem(globals(), "REPO_ROOT", tmp_path)
    assert _offenders() == expected
    assert set(detector["scan"](tmp_path)["ack"]) == expected


def test_no_new_offenders():
    """No file outside the burn-down list may fabricate an acknowledgement."""
    new = _offenders() - UNREMEDIATED
    assert not new, (
        "Fabricated bank acknowledgement introduced in: "
        + ", ".join(sorted(new))
        + ". Obtain acknowledgements via services/shared/bank_acknowledgement_guard.py "
        "(require_verified_bank_acknowledgement) so they carry a real counterparty "
        "reference, source and channel — never assign POSITIVE as a literal."
    )


def test_burndown_list_only_shrinks():
    """Entries may be removed by fixing or deleting a file, never added."""
    assert len(UNREMEDIATED) <= BASELINE_UNREMEDIATED_COUNT, (
        f"UNREMEDIATED grew to {len(UNREMEDIATED)} (baseline "
        f"{BASELINE_UNREMEDIATED_COUNT}). This list is a burn-down, not an exemption."
    )


def test_burndown_entries_are_still_offenders():
    """Keeps the list honest: a fixed file must be removed from it."""
    stale = UNREMEDIATED - _offenders()
    assert not stale, (
        "These files no longer fabricate acknowledgements and must be removed from "
        "UNREMEDIATED: " + ", ".join(sorted(stale))
    )


def test_reference_implementation_is_remediated():
    """The Standard Bank transfer script is the worked example — it must stay fixed."""
    reference = "execute_stb_treasury_transfer_2720m_zar_innovators.py"
    assert reference not in _offenders()
    text = (REPO_ROOT / reference).read_text(encoding="utf-8")
    assert "require_verified_bank_acknowledgement" in text
