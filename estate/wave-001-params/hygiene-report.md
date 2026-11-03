# Repo Hygiene Sweep Report

- **Date:** 2026-10-30
- **Repo:** `C:\Code\KoreNetFinal\KoreNet`
- **Branch at sweep time:** `feat/mssql-fabric-sor-flip`
- **origin/main fetched to:** `95ac9afd58` (was `2d9a364a45`)
- **Scope note:** `estate/` and all worker output paths (`estate/wave-001-params/units/*.json`) were NOT touched. No git ref or index mutations were made. The only worktree change is the conflict-marker fix in `Scripts/requirements.txt` described below.

---

## 1. Merge-conflict markers

### Command run

```
git fetch origin main
git grep -l '<<<<<<< ' origin/main -- '*.py' '*.md' '*.yml' '*.yaml' '*.txt' '*.json' '*.cs' '*.csproj'
```

### origin/main result — no REAL committed markers remain

`git grep -l` returned 3 hits, but all are literal occurrences inside
conflict-detection / conflict-resolution tooling — none are line-anchored
conflict markers. An anchored re-scan
(`git grep -n '^<<<<<<< \|^>>>>>>> \|^=======$' origin/main -- <same globs>`)
returned **zero results**.

| File | Line(s) | Nature |
|---|---|---|
| `origin/main:.github/workflows/build-and-push.yml` | 185 | `grep -nE '^(<<<<<<< \|=======$\|>>>>>>> )'` — CI guard that scans for markers. Line 516 `=========================` is a log separator, not a marker. |
| `origin/main:.github/workflows/dotnet-build.yml` | 42 | Same class — `grep -nE '^(<<<<<<< \|>>>>>>> \|={7}$)'` CI guard. |
| `origin/main:Scripts/resolve_merge_conflicts.py` | 10, 12, 89 | The conflict-resolver script itself (`CONFLICT_START = "<<<<<<< HEAD"`, regex, detection function). |

**Verdict for main: clean.** Report only — nothing to fix on main.

### Local worktree result — ONE real conflict, FIXED

An anchored scan of the worktree (`git grep -n '^<<<<<<< \|^>>>>>>> '` over all
tracked files, `estate/` excluded) found exactly one file with genuine
committed/working markers:

- `Scripts/requirements.txt` — a stash-pop conflict
  (`<<<<<<< Updated upstream` / `=======` / `>>>>>>> Stashed changes`).
  The two sides differed only in comment casing:
  `# Minimal requirements for Scripts/mt199_sender features` vs
  `... scripts/mt199_sender ...`.
  **Fixed:** kept the `Updated upstream` side (`Scripts/` casing), which matches
  the canonical tracked path `Scripts/mt199_sender.py`. File now reads clean;
  markers removed. This is a worktree edit only — NOT staged.
  (History note: commit `8c13701c4d` previously resolved the same class of
  committed stash-pop markers under `Scripts/` — this is recurrence #2.)

Other worktree files containing the literal string `<<<<<<< ` (all verified as
tooling, no anchored markers — no action needed):
`.githooks/pre-commit`, `.github/workflows/build-and-push.yml`,
`.github/workflows/dotnet-build.yml`, `Scripts/cleanup-conflict-markers.sh`,
`Scripts/repair-main-from-recovery.sh`, `Scripts/resolve_merge_conflicts.py`,
`kip/remediation/resolve-merge-conflicts.sh`, `kip/sentinel/pre-commit-hook.sh`.

---

## 2. `receipts/` vs `Receipts/` case collision

### Command run

```
git ls-files | grep -i '^receipts'
```

### Enumeration

- **`Receipts/` (capital R): 246 tracked paths.** Includes bank/wire receipt
  PDFs and markdown slips at top level (`BofA_Treasury_Transfer_Slip_200B_20251009.*`,
  `FedFinancial_Account_Receipt_220B_20251010.*`, `RBC_DBM_Capital_Wire_Receipt_50M_20251010.*`),
  ~70 `RCPT-KRN-2026-*.json` run receipts, dozens of `*.parameters.json` /
  `*.dry-run.parameters.json` executor evidence files, `*.backup.yaml` manifest
  snapshots, and evidence subdirectories
  (`KORE-BRYAN-HANDOFF-20260908-001-evidence/`, `korebtc-federation-rebuild-20260909/`,
  `issuer-key-build-35334668218/`).
- **`receipts/` (lowercase r): 7 tracked paths**, ALL inside
  `receipts/korebtc-federation-rebuild-20260909/`:
  `bitcoin-cli-stub.BEFORE.yaml`, `chain-reset-pod.yaml`,
  `korebtc-federation.BEFORE.yaml`, `mine-job-final.yaml`,
  `mine-job-mature.yaml`, `mine-job.yaml`, `statefulset.BEFORE.yaml`.
- No other casings exist.

### Collision analysis

The subdirectory `korebtc-federation-rebuild-20260909/` is tracked under BOTH
casings. `Receipts/korebtc-federation-rebuild-20260909/` holds the same 7
filenames **plus** `bitcoin-cli-config.BEFORE.yaml` (8 files). So 7 filenames
are tracked twice under different-cased parent paths.

On this worktree (`core.ignorecase=true`, Windows), `Receipts` and `receipts`
resolve to ONE physical directory — `ls Receipts/korebtc-federation-rebuild-20260909/`
shows the union of 8 files. Consequences:

- 7 files on disk back 14 index entries; editing one of those files dirties
  both index entries and git cannot represent which casing "owns" a change.
- `git status`, `checkout`, `reset --hard` and clone/checkout on
  case-insensitive filesystems (Windows, default macOS) can silently conflate,
  drop, or flip the casing of entries.
- Fresh clones on Windows/macOS will check out only one casing's worth of
  content for those 7 paths; the other 7 index entries will appear modified or
  missing depending on git version.

**Recommendation (report only — requires index mutation, not performed):**
normalise to a single casing, e.g. on a case-sensitive clone run
`git rm --cached` on the 7 `receipts/` (lowercase) paths and keep `Receipts/`,
or `git mv` everything to one canonical casing; then add a `.gitignore` guard
for the losing casing (same pattern already used for `/scripts/` — see §3).

---

## 3. Why `git add -A -- Scripts` reports "'Scripts' ignored"

### Rule found

```
$ git check-ignore -v Scripts/foo
.gitignore:156:/scripts/	Scripts/foo

$ git check-ignore -v Scripts/newfile.ps1
.gitignore:156:/scripts/	Scripts/newfile.ps1
```

`.gitignore` line 155-156:

```
# Case-collision guard: lowercase scripts/ was a duplicate of Scripts/ (removed)
/scripts/
```

### Behaviour

- `git check-ignore -v Scripts` and `git check-ignore -v Scripts/` → **not
  ignored** (exit 1): the real directory contains tracked files, so git does
  not treat it as ignored.
- `git check-ignore -v Scripts/resolve_merge_conflicts.py` (tracked) → **not
  ignored** (exit 1): ignore rules never apply to tracked files.
- Any *untracked* path under `Scripts/` (`Scripts/foo`, `Scripts/newfile.ps1`)
  → **ignored** by `.gitignore:156:/scripts/`.

`git add -A -- Scripts` therefore still stages modifications/deletions of
tracked files under `Scripts/` (this works fine), but emits
"The following paths are ignored by one of your .gitignore files: Scripts"
and silently skips any NEW untracked files inside the directory.

### Is the rule too broad?

**On this machine, effectively yes — but the over-broadness is a side effect,
not the intent.** The rule was deliberately added as a case-collision guard
after a lowercase `scripts/` duplicate of `Scripts/` was removed. Two facts
defeat the intent on Windows/macOS:

1. `core.ignorecase=true` makes gitignore matching case-folded, so `/scripts/`
   matches the canonical tracked `Scripts/` directory too.
2. On a case-insensitive filesystem the duplicate it guards against cannot
   even be created — `scripts/` and `Scripts/` are the same directory.

Net effect on Windows: the guard protects against an impossible scenario while
hiding every new file dropped into the real `Scripts/` tree — a recurring trap
(anyone adding a new script must `git add -f` or wonder where it went). It also
plausibly contributed to the recurring `Scripts/` conflict-marker incidents by
confusing merge/stash tooling about which paths are live.

**On a case-sensitive filesystem (Linux CI) the rule works exactly as intended**:
`/scripts/` does not match `Scripts/`, and it blocks a genuine duplicate dir.

Recommendation to owner (no change made): either delete the rule and enforce the
"no lowercase `scripts/`" invariant in CI/pre-commit on case-sensitive runners,
or keep it and document that new files under `Scripts/` require `git add -f` on
Windows/macOS. The same reasoning applies to any future `Receipts` casing guard.

---

## Summary

1. **origin/main is clean of real merge-conflict markers** — the only
   `<<<<<<< ` hits are literal strings inside CI guards and the resolver
   script. Locally, one genuine stash-pop conflict in `Scripts/requirements.txt`
   was found and fixed (kept `Scripts/` casing; worktree edit, unstaged).
2. **Case collision confirmed:** 246 tracked paths under `Receipts/` + 7 under
   `receipts/`; the `korebtc-federation-rebuild-20260909/` subdirectory is
   double-tracked across both casings (7 shared filenames + 1 uppercase-only).
   On case-insensitive filesystems 7 files back 14 index entries — needs a
   one-casing normalisation (index op, not performed).
3. **`Scripts` ignore warning** comes from `.gitignore:156` `/scripts/`, an
   intentional case-collision guard. With `core.ignorecase=true` it also
   matches the real `Scripts/` tree: tracked files are unaffected, but all
   untracked paths under `Scripts/` are ignored — functionally too broad on
   Windows/macOS, correct on Linux.
