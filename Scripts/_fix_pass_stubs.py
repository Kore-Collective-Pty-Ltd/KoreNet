import pathlib, re
pat = re.compile(
    r"([ \t]*if\s+not\s+\w+\s*:\s*\n\s*)pass\s*#\s*KORE_LICK_HMAC_KEY not required[^\n]*\n"
)
REPLACEMENT = '    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")\n'
files = [
    "execute_4x1_7t_production_final.py",
    "execute_4x1_7t_production_fixed_lick.py",
    "execute_4x1_7t_with_devin_secrets.py",
    "execute_50btc_ovex_via_korenet_api.py",
    "execute_bny_mellon_1t_treasury_transfer_coreledger_dlt.py",
    "execute_bofa_1_3t_internal_treasury_transfer.py",
    "execute_emirates_multi_transfer_comprehensive_settlement.py",
    "execute_fnb_via_lick_api.py",
]
for fname in files:
    f = pathlib.Path(fname)
    if not f.exists():
        print(f"NOT FOUND: {fname}")
        continue
    t = f.read_text(encoding="utf-8")
    new = pat.sub(lambda m, r=REPLACEMENT: m.group(1) + r, t)
    if new != t:
        f.write_text(new, encoding="utf-8")
        print(f"FIXED: {fname}")
    else:
        print(f"SKIP: {fname} (pattern not matched)")
