# Artifact Policy — `estate/sql/estate_audit.db` and other strays

## `estate/sql/estate_audit.db` — recommend gitignore, do NOT commit

**Facts**

- Size: **44,109,824 bytes (~42 MiB)** SQLite (engine `sqlite 3.49.1`), untracked.
- It is a **generated, regenerable artifact**: built by
  `Scripts/build_estate_audit_sql.py` (per the header of `estate/sql/schema.sql`,
  which is the Postgres DDL twin). `estate/ESTATE_SQL_AUDIT_REPORT.md` names it
  as the audit database ("Database: `estate\sql\estate_audit.db`", generated
  2026-10-04, verdict PASS 57/67), and `estate/sql/audit_queries.sql` is written
  to "run verbatim on SQLite (estate/sql/estate_audit.db)". Inputs are the
  tracked `estate/*.json|*.csv` manifests — the db can be rebuilt at any time.
- **.gitignore coverage: none.** `git check-ignore estate/sql/estate_audit.db`
  → not ignored. Root `.gitignore` contains no `*.db`, `*.sqlite`, or
  `estate/sql/` pattern; there is no `estate/.gitignore` either.
- **.gitattributes:** marks images/archives `binary` but has no `*.db` rule;
  no Git LFS in use.
- Precedent exists **both ways**: three small `.db` files ARE tracked
  (`korenet_monitoring.db` 196 KiB, `korenet_security.db` 48 KiB,
  `symbolic/data/ledger.db` 4 KiB — fixture-sized), while `.gitignore` comments
  already encode the policy "generated evidence packs (regenerable from the
  database)" → excluded (`deliverables/unified-account-view/`).

**Recommendation**

Gitignore it. A 42 MiB binary that regenerates on every audit run gives git
nothing diffable, inflates every clone, and churns on each wave. The tracked
fixtures show small `.db` files can be intentional, so prefer a **narrow**
pattern over a blanket `*.db`:

```gitignore
# Estate SQL audit scratch database — regenerate via
# Scripts/build_estate_audit_sql.py; companion DDL/queries are tracked in
# estate/sql/. See estate/ESTATE_SQL_AUDIT_REPORT.md.
estate/sql/*.db
estate/sql/*.db-journal
estate/sql/*.db-wal
estate/sql/*.db-shm
```

If a repo-wide rule is desired later, `*.db` is safe for already-tracked files
(ignore rules don't untrack them) but would silently block future intentional
fixtures — the narrow pattern is the better fit here. Optionally also add
`*.db binary` to `.gitattributes` so any `.db` that is deliberately tracked
stops diffing as text.

## Other untracked strays observed (FYI, no action taken)

| Path | Note |
|---|---|
| `nul` (repo root, 100 B) | Accidental file created by a bash `> nul` redirect (contents: an `az upgrade` warning). Garbage; delete and/or ignore. |
| `estate/wave-001-worker-chunks.json` | Wave orchestration scratch file. |
| `docs/whitepapers/courses/kore-academy/capstone/` | Untracked content tree — needs an owner decision (commit or ignore), not a hygiene call. |
| `_publish/` trees | Contain build outputs (incl. `FleetToolsClient.xml` docs); already ignored via `**/publish/` only for `publish` dirs — `_publish/` itself is tracked content here, so left alone. |

No git mutations were made during this assessment.
