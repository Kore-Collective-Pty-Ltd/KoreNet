# OMEGA GAP MATRIX toolkit

Generates the brownfield gap assessment in [`docs/omega-gap-matrix/`](../../docs/omega-gap-matrix/).

## Run

```powershell
python Scripts/omega_gap_matrix/discover.py          # component scan
python Scripts/omega_gap_matrix/capability_probe.py  # family keyword probe
python Scripts/omega_gap_matrix/generate.py          # render the 30 artifacts
python Scripts/omega_gap_matrix/verify_outputs.py    # acceptance check, exit 0/1
```

`verify_outputs.py` is the gate. It fails on a missing artifact, a stub marker, an
unresolvable evidence path, an internally inconsistent count, or an implementation prompt
missing a section. Do not publish an artifact set that has not passed it.

## Files

| File | Role |
|---|---|
| `discover.py` | Read-only filesystem scan. Emits `discovery.json`: one record per component with its measured evidence (source files, tests, Dockerfile, Helm chart, k8s manifest, CI reference, README). Also holds the 100-family keyword model. |
| `capability_probe.py` | Reads every tracked source and documentation file once and records which families each mentions. Emits `capability_probe.json`. This is what distinguishes a family that is **absent** from one that is **un-owned but implemented elsewhere**. |
| `verify_p0_claims.py` | Re-checks the headline P0 claims directly against current source rather than trusting a prior recording. Cited as evidence in the catalogue. |
| `gap_catalog.py` | The curated, evidence-linked gaps and the external dependency register. This is the only hand-authored data file; everything else is derived. |
| `generate.py` | Scoring model and artifact rendering. |
| `md_sections.py` | Markdown renderers for the narrative artifacts. |
| `verify_outputs.py` | Acceptance check over the generated set. |

`discovery.json` and `capability_probe.json` are regenerated outputs, not sources.

## Rules the generators enforce

- A deployment artifact means a deployment artifact exists. It never means a service runs.
  Every component record carries `runtimeVerified: false`.
- `COMPLETE` is repository-evidence only and is stated as such wherever it appears.
- A gap is never downgraded to improve a score. Severity drives a **tier cap**, so one open
  P0 holds its families down regardless of how good the other dimensions look.
- Penalties do not accumulate to zero. The worst penalty applies in full plus a quarter of the
  rest, bounded — the cap is what enforces disqualification, the score only has to rank honestly.
- Closed gaps are retained with their verification rather than deleted.

## Adding a gap

Append to `GAPS` in `gap_catalog.py`. Every field in the contract at the top of that file is
required. Path-shaped evidence entries are checked against the filesystem by
`verify_outputs.py`, so a citation that does not resolve fails the build.
