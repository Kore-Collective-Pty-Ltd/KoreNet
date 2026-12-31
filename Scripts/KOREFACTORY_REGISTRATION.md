# KoreFactory Nexus registration review

This compiler extends the immutable reconciliation in #9974. It prepares a
delta against the existing OmegaPrime registry, not a separate registry or a
production executor. No authentication, database writes, network calls,
approvals, assignments, dispatches, or deployment happen in this script.

Run from the repository root with an immutable full Git commit:

```sh
python Scripts/korefactory_registration.py \
  --commit FULL_COMMIT_SHA \
  --requested-by REVIEWED_REQUESTER \
  --accountable-owner REVIEWED_OWNER \
  --snapshot registry-review.json
```

The normalized operator export must include exactly these fields:

- `program`: exact OmegaPrime program record or null if observed absent.
- `missions`: map of all ten fixed campaign mission IDs to exact mission
  detail records (including dependencies) or null if observed absent.
- `programMissionIds`: full membership from the existing program's mission
  list. It must agree with exact-ID observations, including no unexpected
  membership. Never fabricate nulls from an incomplete or failed read.

The existing program and mission reads are available in the internal
OmegaPrime API. The operator must use an authorized read path; this compiler
does not authenticate exports. An existing mission's identity, owner and
acceptance criteria must agree; an existing program must match and be active.
Missing dependencies on a non-PROPOSED mission are conflicts, not automatic
repairs. A conflict returns exit 2 and no candidate bundle.

The output orders absent program and mission proposals before dependency
proposals, retains matching existing missions, and attaches reconciliation,
snapshot and bundle SHA-256 digests. The digest provides deterministic
integrity checking, not a digital signature or proof of authorization.
Candidate operation bodies use the existing ProgramRequest,
MissionRegisterRequest and DependencyRequest shapes. The program API is an
upsert; its use requires a separate concurrency-safe create-only boundary
to avoid replacing an existing record. Never submit this output blindly.

Before actual registration: independently authenticate and re-read the
registry, establish the requester and owner authority, externally approve
the exact reviewed delta, and use a governed existing execution interface.
Verify persisted program, all ten missions and the dependency graph after
any approved registration. Lifecycle transitions remain separate.
