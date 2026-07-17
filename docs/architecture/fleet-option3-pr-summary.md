# Fleet Option 3 + Hybrid Foundation — PR Summary

## Scope

This change set establishes the initial repository foundation for the selected fleet standardization mode:

- tenant scope: **multi-tenant platform and tenant provisioning**
- service strategy: **hybrid shared core + service-specific adapters**
- delivery target: **all fleet agents plus service apps**

## Key artifacts

- `config/fleet/service-inventory.option3.yaml`
  - canonical service inventory, aliases, domains, expected root/health posture
- `config/fleet/hybrid-shared-contract.option3.yaml`
  - shared cross-fleet contract, adapter families, rollout waves
- `config/fleet/service-adapter-profiles.option3.yaml`
  - concrete adapter probe and rollout behavior
- `docs/architecture/fleet-option3-hybrid-standard.md`
  - human-readable architecture baseline

## Policy integration

- `AGENTS.md` updated with **Fleet Standardization Baseline (Option 3)**.
- Canonical references now include:
  - inventory
  - hybrid shared contract
  - adapter profile registry

## Canonical mapping resolutions

Resolved previously ambiguous service mappings using observed live posture:

- `exchange` → `exchange.korenet.cloud` (`302` root / `200` health)
- `dex` → `dex.korenet.cloud` (`302` root / `200` health)
- `banks` → `banks.korenet.cloud` (`302` root / `200` health)

## Verification and CI guardrails

Added verifier automation:

- `Scripts/verify_fleet_option3_profiles.py`
  - static consistency checks by default
  - optional live probes (`--live`)
  - markdown summary output (`--github-summary`)
- `tests/test_fleet_option3_profiles.py`
  - guards canonical mappings and profile/contract consistency

CI integration:

- `.github/workflows/ci.yml`
  - new `fleet-option3-verify` job
  - appends markdown result to `$GITHUB_STEP_SUMMARY`
  - uploads JSON verifier output as artifact: `fleet-option3-verify`

## Validation done

- `pytest tests/test_fleet_option3_profiles.py -q` ✅
- `python Scripts/verify_fleet_option3_profiles.py --github-summary ...` ✅
- new/updated option-3 files pass diagnostics; remaining `ci.yml` warnings are pre-existing workflow-context checks.
