# Template Certification & Upgrade (§11–§12)

Template lifecycle governance: only `CERTIFIED` or `PUBLISHED` templates are
selectable by onboarding and the discovery wizard. Certification runs a
structural audit — capability/module resolution, approval-chain integrity,
policy references, inheritance closure — and stamps the template version.
Upgrade previews diff a proposed template revision against the certified
baseline so operators see the blast radius before re-certifying.

## Spec → code map

| Concern | File |
|---|---|
| Certification + review entities | `Entities/TemplateCertificationEntities.cs` |
| Structural audit + upgrade diff (pure) | `Engines/TemplateCertificationEngine.cs` |
| Certification runs, upgrade preview, publish/revoke | `Services/TemplateCertificationService.cs` (`IScopedService`) |
| REST surface `api/*` | `Controllers/TemplateCertificationController.cs` |
| MSSQL schema | `sql/038_template_certification.sql` |
| Tests | `UniversalOnboarding.Module.Tests/` (template certification suite) |

## Flow

1. `certify` — run the structural audit; pass stamps `CERTIFIED` on the
   template and records the evidence row.
2. `preview-upgrade` — diff capability/module/policy deltas between the
   certified version and a candidate revision (ADD/REMOVE/CHANGE per
   field, e.g. `trainingDiff`).
3. `publish`/`revoke` — governed status transitions, all audit-logged with
   correlation IDs; uncertified templates are invisible to
   `SelectTemplateAsync` and the wizard — fail closed.
