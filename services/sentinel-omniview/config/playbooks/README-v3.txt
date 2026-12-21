Sentinel OmniView – Regulator & Deal-Specific Packs (v3)
Generated: 2025-11-30T13:17:20.237101Z

FILES:

1) sentinel-omniview-playbooks.v3.json
   - Adds REGULATOR and DEALS categories on top of the existing schema.
   - Regulator playbooks:
     - OMNIVIEW_REG_SARB
     - OMNIVIEW_REG_BOA_REG
     - OMNIVIEW_REG_AFRA
     - OMNIVIEW_REG_ACB
     - OMNIVIEW_REG_BOU
   - Each runs:
     - last 30 days
     - enforce_visibility = true
     - options.regulator_filter = [CODE]
     - options.reporting_mode = "REGULATOR_PACK"

   - Deal-specific templates:
     - OMNIVIEW_DEAL_TEMPLATE_GENERIC
     - OMNIVIEW_DEAL_VAULT_TEMPLATE
   - Both:
     - mode = FILTERED
     - accounts / deal_filter / counterparty_filter contain placeholders to be filled
       by the UI or a case handler:
       - DEAL_CODE:REPLACE-ME
       - PROJECT_CODE:REPLACE-ME
       - COUNTERPARTY:REPLACE-ME
       - VAULT:REPLACE-ME

2) sentinel-omniview-ui-actions.v3.json
   - Defines a dedicated page:
       /omniview/reg-deals
     with sections:
       - 'Regulator Packs'  -> one button per regulator
       - 'Deals & Projects' -> two generic templates

USAGE PATTERN:

- Backend:
  - Load v3 configs alongside v2 (bank packs).
  - Expose the reg/deals page through Sentinel as either:
      - a separate tab, or
      - an advanced mode within OmniView.
  - When a regulator playbook is triggered:
      - Optionally enforce additional checks (e.g. require a case-id or regulator ref).
      - OmniView should treat options.regulator_filter as a constraint on:
          - geography, bank list, and reporting style.

  - When a deal template is used:
      - The POST body must include:
          - concrete deal_code / project_code
          - vault_ids, account_ids, and counterparties
      - Backend merges these into the KRPT payload before publishing.

- Frontend:
  - For 'Deals & Projects':
      - After clicking a template button, show a small form to capture:
          - Deal / Project code
          - Vault ids
          - Key counterparties
          - Date range override (if needed)
      - Then call POST /api/omniview/run-playbook/{playbookId} with these values.

EXTENSIBILITY:

- Add more regulators (e.g. HKMA, ECB, Fed) by copying the same pattern.
- Add concrete, named deal packs later by instantiating the template playbooks
  with specific DEAL_CODE / VAULT ids and shipping them as additional playbooks.