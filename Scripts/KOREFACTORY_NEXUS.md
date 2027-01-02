# KoreFactory Nexus: immutable evidence reconciliation (#9907)

The planning manifest remains the source of the ten stable mission IDs and
their dependency graph. The existing 100-family Omega catalogue remains the
taxonomy, and OmegaPrime's existing Azure SQL mission registry and continuity
kernel remain the durable execution foundation. This utility creates no
alternative runtime registry, work queue, service, or database.

## Run in a repository checkout

```bash
python Scripts/korefactory_nexus.py \
  --requested-by 'review-requester' --accountable-owner 'review-owner' \
  > factory-review.json
python -m unittest discover -s tests -p test_korefactory_nexus.py -v
```

Use an actual, authorized requester and accountable owner for a real review.
These CLI arguments record proposed metadata, not authenticated identities or
grants. Use `--commit <full-sha>` to pin a different immutable commit.
The utility reads regular tracked blobs from that commit, not mutable local
files. It rejects missing or drifted evidence, duplicate references, invalid
family and mission IDs, dependency cycles and unsupported runtime claims.
Source-pin matches are not deployment, certification or ownership evidence.

An independently obtained OmegaPrime registry export (the response shape of
GET /api/v1/missions) can be provided using `--registry-snapshot export.json`.
Existing mission IDs are not proposed again; inconsistent IDs are flagged as
conflicts with a nonzero exit. The tool does not authenticate an export or
establish its completeness. NOT_OBSERVED is not proof of absence.

## Review and integration boundaries

- The 32 capability-to-family mappings are **candidates** against the existing
  100-family taxonomy; they are not an assertion that 32 factories exist.
- The report records its source commit, source blob IDs, existing OmegaPrime
  implementation references and deterministic SHA-256 digest.
- Proposed registration bodies follow MissionRegisterRequest; dependency
  ordering follows the existing registry contract. No assignment, approval,
  state transition, enqueue or work item is generated.
- Before any governed registration, independently read the existing programme
  and mission records, check conflicts and dependency completeness, resolve
  owners, verify the actor and authorization, and use the established
  OmegaPrime interface. Do not replay prior dispatches. Never infer approval
  from a report or agent heartbeat.
- M03 runtime binding, M04 worker acceptance, recipient acknowledgement,
  authenticated integration, production rollout and independently observed
  persistence remain separate acceptance checks. No financial side effects.
