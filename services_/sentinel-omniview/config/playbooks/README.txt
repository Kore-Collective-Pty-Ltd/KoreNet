Sentinel OmniView Playbook Config & UI Mapping
Generated: 2025-11-30T12:13:20.183007Z

FILES:

1) sentinel-omniview-playbooks.json
   - Canonical registry of OmniView KRPT playbooks.
   - Each entry includes:
     - playbook id
     - name / description / category
     - minimum role
     - confirmation requirements
     - KRPT payload template
     - UI hints (group, icon, style, hotkey)

2) sentinel-omniview-ui-actions.json
   - UI mapping for the Sentinel OmniView Visibility page:
     - sections (Daily, Casework, Vaults, Audit, Emergency)
     - buttons
     - which playbook each button triggers
     - confirmation modals (including GOD_MODE phrase requirements)

SUGGESTED WIREFLOW:

- Backend:
  - Load sentinel-omniview-playbooks.json on startup.
  - Expose an endpoint like:
      GET /api/omniview/playbooks
      GET /api/omniview/ui-actions
  - Implement POST /api/omniview/run-playbook/{playbookId} that:
      - checks the user's Sentinel role
      - checks any GOD_MODE confirmation phrase
      - builds a KRPT payload from the template (filling any dynamic fields)
      - publishes to the Service Bus topic `krpt.triggers` in namespace `korenet`.

- Frontend (Sentinel PWA/Blazor):
  - Load sentinel-omniview-ui-actions.json (via API).
  - Render sections and buttons dynamically.
  - When a button is clicked:
      - if confirm_modal is present, show confirmation (and phrase input if required).
      - call POST /api/omniview/run-playbook/{playbookId}.

Extend these configs as needed with:
  - environment tags (DEV / UAT / PROD)
  - bank filters
  - per-client or per-bank playbook overrides.