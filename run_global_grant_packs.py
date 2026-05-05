"""Generate KoreNation-branded sovereign grant binder packs for every country
and kingdom globally, plus key global institutions.

Grouped by continent/region. Each country receives:
  - Cover letter (outside ZIP, branded)
  - Welcome pack ZIP with full sovereign institutional-grade onboarding pack

Grant defaults: 50B USD per country in local currency.
Overrides: USA 200B USD, Mozambique 100B USD, Namibia 100B USD,
           South Africa 100B EUR in ZAR.
"""

import json
import sys
import importlib.util
import os

sys.path.insert(0, ".")

# Import global_sovereign_binder directly (bypasses sovereign/__init__.py
# which pulls in fastapi-dependent modules not needed for PDF generation)
_spec = importlib.util.spec_from_file_location(
    "global_sovereign_binder",
    os.path.join("korenet_infrastructure", "sovereign", "global_sovereign_binder.py"),
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
GlobalSovereignBinderGenerator = _mod.GlobalSovereignBinderGenerator

print("=" * 72)
print("KORENATION GLOBAL SOVEREIGN BINDER GENERATOR")
print("Every country and kingdom globally + key institutions")
print("=" * 72)

binder = GlobalSovereignBinderGenerator(output_dir="global_sovereign_binder_output")

print("\nGenerating all sovereign binder packs...\n")
result = binder.generate_all()

print("\n" + "=" * 72)
print("GLOBAL GRANT PACK GENERATION COMPLETE")
print("=" * 72)
print(f"Countries Generated  : {result['generated_countries']}")
print(f"Institutions Generated: {result['generated_institutions']}")
print(f"Country Errors        : {result['country_errors']}")
print(f"Institution Errors    : {result['institution_errors']}")
print(f"Country Grant Total   : ${result['total_country_grant_usd']:,.2f}")
print(f"Institution Grant Total: ${result['total_institution_grant_usd']:,.2f}")
print(f"TOTAL GRANT (USD)     : ${result['total_grant_usd']:,.2f}")
print(f"Manifest              : {result['manifest']}")
print(f"Cover Letters + Binders ZIP: {result['consolidated_zip']}")
print(f"Output Directory      : {result['output_dir']}")
print(f"Timestamp             : {result['generated_at']}")

if result["error_details"]:
    print(f"\nErrors:")
    for e in result["error_details"]:
        print(f"  {e}")

print(f"\nDone.")
