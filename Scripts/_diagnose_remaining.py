"""Diagnose exactly which pattern fires in each remaining file."""
import re, pathlib
root = pathlib.Path(".")
patterns = {
    "lick_jwt": re.compile(r"(?:lick|LICK).*=.*os\.(?:environ|getenv).*JWT_SECRET"),
    "jwt_lick": re.compile(r"os\.(?:environ|getenv).*JWT_SECRET.*(?:lick|LICK)"),
    "cross": re.compile(r"KORE_LICK_HMAC_KEY.*JWT_SECRET|JWT_SECRET.*KORE_LICK_HMAC_KEY"),
    "hardcoded": re.compile(r"kore-lick-hmac-default|kore-development-jwt-secret"),
}
remaining = [
    "enforce_all_devin_credits_15k_sovereign_stack.py",
    "execute_25m_usd_wells_fargo_e2e_comprehensive.py",
    "execute_5000_credit_restore_sovereign_stack.py",
    "execute_5b_dtc_jpmorgan_hamilton_reserve_comprehensive_release.py",
    "execute_force_lift_blanket_77k_gbp_imtiaz_munir.py",
    "execute_gfo_replay_visibility_patch_77k_gbp_imtiaz_munir.py",
    "execute_fnb_via_lick_api.py",
    "execute_comprehensive_settlement_demo.py",
]
for fname in remaining:
    f = root / fname
    if not f.exists(): continue
    text = f.read_text(encoding="utf-8")
    for name, p in patterns.items():
        m = p.search(text)
        if m:
            # Find the line
            line_no = text[:m.start()].count("\n") + 1
            line = text.split("\n")[line_no - 1]
            print(f"{fname}:{line_no} [{name}] {line[:120]}")
