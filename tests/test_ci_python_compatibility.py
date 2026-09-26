"""Parse scanner inputs on each CI Python version without executing them."""

import ast
import datetime
import hashlib
import hmac
import json
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "filename",
    [
        "Scripts/provision_mcp_bus_wireup.py",
        "docs/treasury/sovereign-liquidity/scripts/platform_wiring.py",
        "execute_100k_usd_wf_ach_debit_archangel_group_boa_t0.py",
        "execute_100k_usd_wf_ach_debit_indistry_media_choice_t0.py",
        "execute_100k_usd_wf_ach_debit_indistry_media_usbank_t0.py",
        "execute_100m_usd_wf_mx_fedwire_indistry_media_choice_t0.py",
        "execute_15b_usd_hsbc_hk_foundation_star_comprehensive.py",
        "execute_15m_usd_nbo_legacy_real_estate_mt103_gpi.py",
        "execute_2500btc_sohar_production_standard_lick.py",
        "execute_25m_usd_wf_mx_fedwire_archangel_group_boa_t0.py",
        "execute_25m_usd_wf_mx_fedwire_indistry_media_usbank_t0.py",
        "execute_2b_nostro_with_lick.py",
        "execute_30k_usd_wf_ach_debit_leslie_vierheilig_regions_t0.py",
        "execute_3_transfers_FINAL_CORRECTED.py",
        "execute_40m_eur_deutsche_bank_abn_amro_wieglia_mt103_gpi.py",
        "execute_50k_usd_wf_ach_debit_media_law_group_iolta_t0.py",
        "execute_7_7m_usd_flash_settlement_escrow.py",
        "execute_all_3_transfers_production.py",
        "execute_canada_payments_universal_lick.py",
        "execute_capitec_0_zar_test_nkeza_production.py",
        "execute_chase_jpm_980k_comprehensive_settlement.py",
        "execute_comprehensive_forced_credits_batch.py",
        "execute_dixon_fnb_0_zar_test.py",
        "execute_dual_payment_with_superadmin_override.py",
        "execute_emirates_5b_redirect_barclays_suisse_comprehensive.py",
        "execute_fnb_treasury_300m_zar_domestic_eft_banyan_ib.py",
        "execute_force_credit_all_sa_banks_universal_sovereign_lick.py",
        "execute_gapa_patch_final_release.py",
        "execute_gfo_complete_19_ops_all_transactions.py",
        "execute_gfo_replay_kore_txn_10082559.py",
        "execute_jpmorgan_chase_forced_credits_universal_sovereign_lick.py",
        "execute_omega_omega_prime_infinity_dual_payments.py",
        "execute_tony_vault_dissolution_standard_universal_sovereign_lick.py",
        "generate_cib_fund_code_validation_report.py",
        "korenet_infrastructure/services/payment_5g_payment_infra_engine_r411.py",
        "korenet_infrastructure/services/payment_5g_payment_infra_gateway_r411.py",
        "korenet_infrastructure/services/payment_5g_payment_infra_hub_r411.py",
        "korenet_infrastructure/services/payment_5g_payment_infra_manager_r411.py",
        "korenet_infrastructure/services/system_5g_payment_infra_analytics_r411.py",
        "korenet_infrastructure/services/system_5g_payment_infra_security_r411.py",
        "korenet_infrastructure/services/tenant_5g_payment_infra_dashboard_r411.py",
        "korenet_infrastructure/services/tenant_5g_payment_infra_portal_r411.py",
        "execute_comprehensive_multi_transfer_release_workflow.py",
        "generate_hsbc_hk_settlements_kip_packs.py",
        "generate_emirates_nbd_450k_aed_deep_root_trace.py",
        "generate_ncba_190k_usd_deep_root_trace.py",
        "issue_koreone_global_black_visa_infinity_production.py",
        "_push_template.py",
        "docs/treasury/sovereign-liquidity/scripts/run_system_overview_execution.py",
        "execute_1.5m_hamilton_reserve_mt103_api.py",
        "execute_bofa_treasury_121_production_rerun.py",
        "execute_global_flush_nostros_lick_uv.py",
        "execute_global_nostro_flush_rollback.py",
        "execute_live_btc_to_ovex.py",
        "execute_ovex_test_production.py",
        "execute_sharpe_phiri_invoice_t0_escrow_settlement.py",
        "generate-30m-fnb-proof-of-payment.py",
        "generate-stanbic-uganda-proof-of-payment.py",
        "generate_80m_wells_fargo_comprehensive_documentation.py",
        "generate_comprehensive_absa_archive_all_repo_payments.py",
        "generate_comprehensive_pop_pack_tim180_v2.py",
        "generate_comprehensive_swift_documentation.py",
        "generate_emirates_5m_deep_root_trace.py",
        "generate_ethereum_pacs008_alchemy.py",
        "generate_kip_report_pack_othile_50m_usd.py",
        "generate_mt910_after_beneficiary_ledger_update.py",
        "generate_paypack_pdf_777_and_raw_txt.py",
        "Scripts/provision_mcp_bus_wireup.py",
        "send_via_swift_network.py",
    ],
)
def test_drift_inputs_parse_on_ci_python(filename):
    source = (ROOT / filename).read_text(encoding="utf-8-sig")
    ast.parse(source, filename=filename)


def test_swift_builder_preserves_literal_blocks_and_newlines():
    filename = "send_via_swift_network.py"
    tree = ast.parse((ROOT / filename).read_text(encoding="utf-8-sig"))
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "generate_swift_mt103_message"
    )
    namespace = {}
    exec(
        compile(ast.Module(body=[builder], type_ignores=[]), filename, "exec"),
        namespace,
    )
    message = namespace[builder.name](
        {
            "swiftDetails": {
                "uetr": "unit-test-reference",
                "field50K": "test-ordering\\nsecond-line",
                "field59": "test-beneficiary\\nsecond-line",
                "field70": "test-purpose\\nsecond-line",
            }
        }
    )
    assert "{3:{108:unit-test-reference}}" in message
    assert ":50K:test-ordering\nsecond-line" in message
    assert ":59:test-beneficiary\nsecond-line" in message
    assert ":70:test-purpose\nsecond-line" in message
    assert "{4:\n" in message and message.endswith("-}")


def test_invoice_builder_escapes_swift_block_delimiters():
    filename = "execute_sharpe_phiri_invoice_t0_escrow_settlement.py"
    tree = ast.parse((ROOT / filename).read_text(encoding="utf-8-sig"))
    builder = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "_generate_mt103"
    )
    namespace = {
        "datetime": datetime.datetime,
        "timezone": datetime.timezone,
        "BENEFICIARY_DETAILS": {
            "currency": "USD",
            "amount": 1,
            "swift_code": "TESTCODE",
            "bank_name": "test-bank",
            "country": "test-country",
            "account_number": "test-account",
            "account_holder": "test-holder",
            "beneficiary_address": "test-address",
        },
        "INVOICE_DETAILS": {
            "description": "test-purpose",
            "invoice_number": "test-invoice",
        },
        "SOURCE_DETAILS": {"funds_source_label": "test-source"},
    }
    exec(
        compile(ast.Module(body=[builder], type_ignores=[]), filename, "exec"),
        namespace,
    )
    instance = SimpleNamespace(
        uetr="unit-test-reference", transaction_reference="test-ref", kore_id="test-id"
    )
    message = namespace[builder.name](instance)
    assert message.startswith("{1:F01IVESZAJJAXXX0000000000}\n{2:I103SBICZMLXXXXXN}\n")
    assert "{3:{108:unit-test-reference}}\n{4:\n" in message
    assert message.endswith("-}")


@pytest.mark.parametrize(
    "filename",
    [
        "execute_15m_usd_nbo_legacy_real_estate_mt103_gpi.py",
        "execute_40m_eur_deutsche_bank_abn_amro_wieglia_mt103_gpi.py",
    ],
)
@pytest.mark.parametrize("unavailable", [False, True])
def test_repaired_key_loader_preserves_shim_contract(
    monkeypatch, filename, unavailable
):
    key = b"unit-test-key-not-a-credential"

    def fetch_key():
        if unavailable:
            raise RuntimeError("test key unavailable")
        return key

    monkeypatch.setitem(
        sys.modules,
        "kore_lick_key_shim",
        SimpleNamespace(fetch_lick_hmac_key_from_azure=fetch_key),
    )
    tree = ast.parse((ROOT / filename).read_text(encoding="utf-8-sig"))
    loader = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "get_lick_hmac_key"
    )
    namespace = {}
    exec(
        compile(ast.Module(body=[loader], type_ignores=[]), filename, "exec"), namespace
    )
    if unavailable:
        with pytest.raises(RuntimeError, match="test key unavailable"):
            namespace["get_lick_hmac_key"]()
    else:
        assert namespace["get_lick_hmac_key"]() is key


@pytest.mark.parametrize(
    "filename",
    [
        "execute_15b_usd_hsbc_hk_foundation_star_comprehensive.py",
        "execute_capitec_0_zar_test_nkeza_production.py",
        "execute_chase_jpm_980k_comprehensive_settlement.py",
        "execute_dixon_fnb_0_zar_test.py",
        "execute_emirates_5b_redirect_barclays_suisse_comprehensive.py",
    ],
)
@pytest.mark.parametrize("key", [b"unit-test-key-not-a-credential", b""])
def test_repaired_instance_key_binding(monkeypatch, filename, key):
    monkeypatch.setitem(
        sys.modules,
        "kore_lick_key_shim",
        SimpleNamespace(fetch_lick_hmac_key_from_azure=lambda: key),
    )
    tree = ast.parse((ROOT / filename).read_text(encoding="utf-8-sig"))
    initializer = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "__init__"
    )
    start = next(
        index
        for index, node in enumerate(initializer.body)
        if isinstance(node, ast.ImportFrom) and node.module == "kore_lick_key_shim"
    )
    binding = ast.Module(body=initializer.body[start : start + 3], type_ignores=[])
    instance = SimpleNamespace()
    namespace = {"self": instance}
    if key:
        exec(compile(binding, filename, "exec"), namespace)
        assert instance.lick_key is key
    else:
        with pytest.raises(RuntimeError, match="Refusing to sign"):
            exec(compile(binding, filename, "exec"), namespace)


@pytest.mark.parametrize("secret", [None, b"test-only-key", "test-only-key", b"", ""])
@pytest.mark.parametrize("unavailable", [False, True])
def test_replay_signer_preserves_key_and_rejects_missing(
    monkeypatch, secret, unavailable
):
    def fetch_key():
        if unavailable:
            raise RuntimeError("test key unavailable")
        return b"test-only-key"

    monkeypatch.setitem(
        sys.modules,
        "kore_lick_key_shim",
        SimpleNamespace(fetch_lick_hmac_key_from_azure=fetch_key),
    )
    filename = "execute_gfo_replay_kore_txn_10082559.py"
    tree = ast.parse((ROOT / filename).read_text(encoding="utf-8-sig"))
    signer = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "generate_lick_signature"
    )
    namespace = {"hmac": hmac, "hashlib": hashlib}
    exec(
        compile(ast.Module(body=[signer], type_ignores=[]), filename, "exec"), namespace
    )
    sign = namespace["generate_lick_signature"]
    if secret in (b"", ""):
        with pytest.raises(RuntimeError, match="Refusing to sign"):
            sign("unit-test-body", "unit-test-time", secret=secret)
    elif secret is None and unavailable:
        with pytest.raises(RuntimeError, match="test key unavailable"):
            sign("unit-test-body", "unit-test-time", secret=secret)
    else:
        expected = hmac.new(
            b"test-only-key",
            b"standard:unit-test-body\nunit-test-time",
            hashlib.sha256,
        ).hexdigest()
        assert sign("unit-test-body", "unit-test-time", secret=secret) == expected


@pytest.mark.parametrize(
    "filename",
    [
        "execute_15b_usd_hsbc_hk_foundation_star_comprehensive.py",
        "execute_capitec_0_zar_test_nkeza_production.py",
        "execute_chase_jpm_980k_comprehensive_settlement.py",
        "execute_dixon_fnb_0_zar_test.py",
        "execute_emirates_5b_redirect_barclays_suisse_comprehensive.py",
    ],
)
def test_instance_signer_accepts_shim_bytes(filename):
    tree = ast.parse((ROOT / filename).read_text(encoding="utf-8-sig"))
    signer = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "generate_lick_signature"
    )
    namespace = {"hmac": hmac, "hashlib": hashlib, "json": json}
    exec(
        compile(ast.Module(body=[signer], type_ignores=[]), filename, "exec"), namespace
    )
    instance = SimpleNamespace(
        lick_key=b"test-only-key", lick_timestamp="unit-test-time"
    )
    if len(signer.args.args) == 2:
        arguments = ({"test": "only"},)
        message = json.dumps(arguments[0]) + instance.lick_timestamp
    else:
        arguments = ("unit-test-body", "unit-test-time")
        message = "unit-test-body\nunit-test-time"
    expected = hmac.new(instance.lick_key, message.encode(), hashlib.sha256).hexdigest()
    assert namespace["generate_lick_signature"](instance, *arguments) == expected


@pytest.mark.parametrize(
    "filename",
    [
        "payment_5g_payment_infra_engine_r411.py",
        "payment_5g_payment_infra_gateway_r411.py",
        "payment_5g_payment_infra_hub_r411.py",
        "payment_5g_payment_infra_manager_r411.py",
        "system_5g_payment_infra_analytics_r411.py",
        "system_5g_payment_infra_security_r411.py",
        "tenant_5g_payment_infra_dashboard_r411.py",
        "tenant_5g_payment_infra_portal_r411.py",
    ],
)
def test_repaired_record_class_can_be_instantiated(filename):
    tree = ast.parse((ROOT / "korenet_infrastructure/services" / filename).read_text())
    record = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name.endswith("Record")
    )
    namespace = {
        "dataclass": dataclass,
        "field": field,
        "datetime": datetime,
        "uuid": uuid,
        "Dict": Dict,
        "Any": Any,
    }
    exec(
        compile(ast.Module(body=[record], type_ignores=[]), filename, "exec"), namespace
    )
    instance = namespace[record.name]()
    assert record.name.startswith("FiveG")
    assert datetime.datetime.fromisoformat(
        instance.created_at
    ).utcoffset() == datetime.timedelta(0)
    assert datetime.datetime.fromisoformat(
        instance.updated_at
    ).utcoffset() == datetime.timedelta(0)
