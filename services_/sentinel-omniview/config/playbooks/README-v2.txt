Sentinel OmniView Bank-Specific Playbooks – v2
Generated: 2025-11-30T12:17:08.976227Z

FILES:

1) sentinel-omniview-playbooks.v2.json
   - Extends the base playbook registry with bank-specific packs.
   - New playbooks (category: "Bank") for:
     - FNB
     - ABSA
     - Investec
     - Capitec
     - Bank of America
     - JPMorgan Chase
     - Wells Fargo
     - Barclays UK
     - HSBC Hong Kong
     - Bank of China HK
     - Emirates NBD
     - Emirates Islamic
     - Stanbic Uganda
     - Access Bank Botswana
     - Access Bank South Africa
   - Each uses:
     - last 7 days
     - enforce_visibility = true
     - bank_filter = [BANK_CODE]

2) sentinel-omniview-ui-actions.v2.json
   - Adds a "Bank Packs" section to the OmniView Visibility page:
     - One button per bank:
       - "Access Bank South Africa Visibility Sweep (7d)" wired to "OMNIVIEW_BANK_<BANK_CODE>_STANDARD"

USAGE:

- Backend:
  - Prefer loading v2 as the new default registry.
  - Keep v1 around if you need backward-compat, but route Sentinel to v2.
  - When a bank-specific playbook is triggered, the OmniView engine will receive a KRPT payload
    with options.bank_filter = [BANK_CODE], which it must interpret to focus on that bank's
    connectors, ledgers, and rails.

- Frontend:
  - Render the new "Bank Packs" section on /omniview.
  - Provide hover text / tooltips clarifying each bank's scope if needed.

You can extend this pattern to add:
  - more banks,
  - regulator-specific sweeps,
  - country- or region-specific visibility packs.