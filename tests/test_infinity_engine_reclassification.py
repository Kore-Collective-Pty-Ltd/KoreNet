"""Infinity per-bank engine classification discipline.

- r22x SA retail engines are REAL readiness wiring (bank-infinity-engine):
  they evaluate corridor/prefunding configuration plus caller-fed live
  signals, and must never report READY without a live rail signal AND a
  BANK_CONFIRMED prefunding attestation.
- r30x generated engines remain scaffold placeholders and must never
  verification-pass.
"""

import importlib.util
import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE_DIR = ROOT / "korenet_infrastructure" / "services"

R22X_REAL = {
    "payment_infinity_fnb_engine_r221.py": "FIRNZAJJ",
    "payment_infinity_standard_engine_r221.py": "SBZAZAJJ",
    "payment_infinity_absa_engine_r221.py": "ABSAZAJJ",
    "payment_infinity_ned_engine_r222.py": "NEDSZAJJ",
    "payment_infinity_investec_engine_r222.py": "IVESZAJJ",
    "payment_infinity_capitec_engine_r222.py": "CABLZAJJ",
    "payment_infinity_african_engine_r224.py": "AFRCZAJJ",
    "payment_infinity_tyme_engine_r223.py": "CBZAZAJJ",
    "payment_infinity_discovery_engine_r223.py": "DISCZAJJ",
    "payment_infinity_bidvest_engine_r224.py": "BIDVZAJJ",
}


def _load_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def _engine_class(module):
    candidates = [
        obj
        for name, obj in inspect.getmembers(module, inspect.isclass)
        if name.startswith("PaymentInfinity")
        and not (name.endswith("Item") or name.endswith("Record"))
    ]
    for obj in candidates:
        if obj.__module__ == module.__name__:
            return obj
    if candidates:
        return candidates[0]
    raise AssertionError(f"no engine class in {module.__name__}")


R30X_REAL = {
    "payment_infinity_grindrod_engine_r301.py": "GRIDZAJJ",
    "payment_infinity_sasfin_engine_r301.py": "SASFZAJJ",
    "payment_infinity_mercantile_engine_r301.py": "LISAZAJJ",
    "payment_infinity_ubank_engine_r301.py": "UBANZAJJ",
    "payment_infinity_eml_engine_r302.py": "EMLMZAJJ",
    "payment_infinity_ithala_engine_r302.py": "ITHLZAJJ",
    "payment_infinity_stanlib_engine_r302.py": "SLIBZAJJ",
    "payment_infinity_rmb_engine_r302.py": "FIRNZAJJ",
}

R30X_ALIASES = {
    "payment_infinity_nedbank_engine_r302.py": "PaymentInfinityNedbankEngineR222",
    "payment_infinity_tyme_engine_r302.py": "PaymentInfinityTymeBankEngineR223",
}


def test_r30x_infinity_engines_are_real_or_honest_aliases():
    files = sorted(SERVICE_DIR.glob("payment_infinity_*_engine_r3*.py"))
    assert len(files) == 10
    for path in files:
        module = _load_module(path)
        cls = _engine_class(module)
        assert cls.implementation_class == "bank-infinity-engine"
        if path.name in R30X_ALIASES:
            assert cls.alias_of == R30X_ALIASES[path.name]
        else:
            assert cls.profile.bic == R30X_REAL[path.name]
        engine = cls()
        readiness = engine.validate_readiness()
        # DECLARED prefund + no live rail must never pass
        assert readiness["status"] != "INFINITY_READY"
        assert readiness["verification_pass_eligible"] is False


def test_rmb_engine_resolves_rmb_corridor_not_fnb():
    module = _load_module(SERVICE_DIR / "payment_infinity_rmb_engine_r302.py")
    cls = _engine_class(module)
    engine = cls()
    r = engine.validate_readiness()
    corridor_check = next(
        c for c in r["checks"] if c["check_name"] == "corridor_readiness"
    )
    assert corridor_check["passed"] is True
    assert "RMB_ZAR_CORRIDOR" in corridor_check["detail"]


def test_r22x_infinity_engines_are_real_readiness_wiring():
    for fname, bic in R22X_REAL.items():
        path = SERVICE_DIR / fname
        assert path.is_file(), f"missing {fname}"
        module = _load_module(path)
        cls = _engine_class(module)
        assert cls.implementation_class == "bank-infinity-engine"
        assert cls.readiness_authority == "config-declared+live-verified"
        assert cls.profile.bic == bic
        engine = cls()
        readiness = engine.validate_readiness()
        assert "INFINITY_" in readiness["status"]
        assert readiness["classification"] == "bank-infinity-engine"


def test_r22x_engines_never_ready_without_live_rail_and_confirmed_prefund():
    for fname in R22X_REAL:
        module = _load_module(SERVICE_DIR / fname)
        cls = _engine_class(module)
        engine = cls()
        # no live signals at all -> rail and prefunding must block READY
        r = engine.validate_readiness()
        assert r["status"] != "INFINITY_READY"
        assert "rail_availability" in r["blocking"]
        assert "prefunding_status" in r["blocking"]
        # live rail but DECLARED prefund -> still not READY
        r2 = engine.validate_readiness({}, live_signals={"service_bus_connected": True})
        assert r2["status"] != "INFINITY_READY"
        assert "prefunding_status" in r2["blocking"]
        assert r2["verification_pass_eligible"] is False


def test_african_bank_stub_corridor_blocks_readiness():
    module = _load_module(SERVICE_DIR / "payment_infinity_african_engine_r224.py")
    cls = _engine_class(module)
    engine = cls()
    r = engine.validate_readiness({}, live_signals={"service_bus_connected": True})
    assert "corridor_readiness" in r["blocking"]


def test_disable_flag_bypasses_gate_honestly(monkeypatch):
    monkeypatch.setenv("INFINITY_CORRIDORS_DISABLED", "true")
    module = _load_module(SERVICE_DIR / "payment_infinity_fnb_engine_r221.py")
    cls = _engine_class(module)
    engine = cls()
    r = engine.validate_readiness({}, live_signals={"service_bus_connected": True})
    assert r["status"] == "INFINITY_BYPASSED"
    assert r["rails_operational"] is True
    assert r["ready"] is False
    assert r["verification_pass_eligible"] is False
    assert r["readiness_authority"] == "bypassed-by-owner-flag"
    # bypass applies to every bank engine
    for fname in list(R22X_REAL)[:3]:
        mod = _load_module(SERVICE_DIR / fname)
        eng = _engine_class(mod)()
        assert eng.validate_readiness()["status"] == "INFINITY_BYPASSED"


def test_gate_reengages_when_flag_cleared(monkeypatch):
    monkeypatch.delenv("INFINITY_CORRIDORS_DISABLED", raising=False)
    module = _load_module(SERVICE_DIR / "payment_infinity_fnb_engine_r221.py")
    cls = _engine_class(module)
    engine = cls()
    r = engine.validate_readiness()
    assert r["status"] != "INFINITY_BYPASSED"
    assert "prefunding_status" in r["blocking"]


def test_confirmed_prefund_with_live_rail_yields_ready(tmp_path):
    import yaml

    registry = {
        "entries": [
            {
                "prefund_id": "PREFUND-ZAR-FNB-001",
                "bank": "First National Bank",
                "bic": "FIRNZAJJ",
                "currency": "ZAR",
                "corridor_vault_id": "FIRNZAJJ_CORRIDOR",
                "ssi_ref": "KORE-FNB-TREASURY-ZAR-001",
                "nostro_ref": "NOSTRO-FNB-ZAR-001",
                "rail_subscription": "fnb-ledger-sync",
                "status": "BANK_CONFIRMED",
                "owner_declared": True,
                "bank_confirmed": True,
            }
        ]
    }
    reg_path = tmp_path / "prefund.yaml"
    reg_path.write_text(yaml.safe_dump(registry), encoding="utf-8")
    module = _load_module(SERVICE_DIR / "payment_infinity_fnb_engine_r221.py")
    cls = _engine_class(module)
    engine = cls(prefund_registry=reg_path)
    r = engine.validate_readiness(
        {"kore_id": "KORE-TEST-001"},
        live_signals={"service_bus_connected": True},
    )
    assert r["status"] == "INFINITY_READY"
    assert r["verification_pass_eligible"] is True
    assert r["ready"] is True
    for check in r["checks"]:
        assert check["passed"] is True
