# KRPT implementation worker contract

User requests full canonical trigger implementations in 40 parallel assignments.
Read applicable repository instructions and shadow-mode-governance skill. Work only
on the exact domain IDs in your assignment; never use numeric domain offsets.
Read those entries in config/krpt/canonical-trigger-catalog.json and the nearby
existing implementation. Check KoreNet.Common/Krpt/README.md for known blockers.

Implement real read-only observation, deterministic supplied-evidence validation,
or proposal computation ONLY when the declared semantics and existing code establish
the operation, input contract, and discriminating test. No placeholders, no generic
success wrappers, no fabricated facts, no reduced scope disguised as full trigger
implementation. Event declarations do not automatically require action handlers.
Never add financial execution, bank submission, mint/burn/bridge/transfer, identity
issuance, permission changes, gate changes, or unapproved external integrations.
Do not modify existing policy/authentication/approval behavior. Do not deploy or
invoke live operational tools, read secrets, commit, push, or create branches.

Exclusive file ownership: create/edit only your assigned new domain files under
KoreNet.Common/Krpt/Wave40/<DOMAIN>/ and
KoreNet.Krpt.Tests/Wave40/<DOMAIN>/. Do not edit any existing handler outside these
directories, csproj, Program.cs, dispatcher, catalog, README, or API controller.
Before adding a handler check for an existing implementation; if present, return
the concrete repair proposal instead of duplicating it. Reuse established contracts
and audit interfaces when suitable. Required external audit dependencies must have
no no-op default. Return precise host registration requirements for central work.

Use apply_patch for edits. Before editing state one local hypothesis and cheap test;
immediately validate the first edit with the narrowest executable check available.
Never build in shared bin/obj or run the entire shared test suite concurrently.
Use an isolated temporary project/output path if validating C# code; otherwise
return exact test command and explicitly mark execution unverified. Do not install
packages or alter shared project files. Avoid test/code file churn for blocked work.

Final response must list each assigned domain and exact trigger IDs considered,
existing/implemented/blocked classification, changed paths, executed validation and
result, required central integration, and missing contracts for every blocker.
If no honest full implementation is possible, return that finding with local source
references and write no handler. A refusal-only implementation is NOT coverage.