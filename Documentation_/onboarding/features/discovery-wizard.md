# Discovery Wizard (§14)

Metadata-driven onboarding discovery: a question schema drives answers,
the engine scores the template catalogue, and the service returns a fully
resolved recommendation — capabilities, ordered modules, MSSQL topology,
integrations, compliance, training, approval chain — in four modes.

## Spec → code map

| Concern | File |
|---|---|
| Question schema + scoring (pure) | `Engines/DiscoveryWizardEngine.cs` |
| Discover/Customise/Advanced/Minimal, compare, clone, import | `Services/DiscoveryWizardService.cs` (`IScopedService`) |
| REST surface `api/discovery/*` | `Controllers/DiscoveryWizardController.cs` |
| Tests | `UniversalOnboarding.Module.Tests/` (wizard suites) |

## Modes

| Endpoint | Mode |
|---|---|
| `GET api/discovery/questions` | Question schema, optionally scoped by kind |
| `POST api/discovery/accept` | Top recommendation + ranked alternatives |
| `POST api/discovery/customise` | Result + customisation hook surface |
| `POST api/discovery/advanced` | Full ranked field + hooks + questions |
| `POST api/discovery/minimal` | Fewest-capability matching concrete template |
| `POST api/discovery/compare` | Side-by-side columns + field diff flags |
| `POST api/discovery/clone` | CloneExisting — copy an application |
| `POST api/discovery/import` | ImportConfiguration — validated pre-configured onboarding |
| `GET api/discovery/hooks` | Customisation hook catalogue |

## Governance

- Only `CERTIFIED | PUBLISHED` templates score — uncertified templates are
  invisible, fail closed.
- Every run emits `DiscoveryWizardRun` to the audit fabric with mode,
  answers and the recommended template.
- Clone/import funnel through `OnboardingService.InitiateAsync` — the
  standard FSM and approval chain still apply.
