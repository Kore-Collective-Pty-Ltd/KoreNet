# Independent MQSGA release handoff

## Authority and boundaries

This workflow is an evidence intake and release-readiness gate, not an audit
engine or production acceptance service. It uses the canonical 77-capability
catalogue and 33-SuperNode matrix at the exact release commit proven to be an ancestor of protected main. It does
not write SQL, open or conclude engagements, mark evidence verified, deploy
workloads, or execute transactions. The existing MQSGA audit service remains
the authoritative durable record; its authenticated auditor, subject ownership,
permissions and provenance checks must be established separately before relying
on its records for certification.

## Configure before use

A repository administrator must create and protect the GitHub environments
`mqsga-independent-pre` and `mqsga-independent-post`. Restrict them to protected
main, require authorized reviewers independent of the initiating actor, prevent
self-review and disable administrator bypass where supported. Verify settings
out of band; source YAML cannot establish environment approval configuration.

In both environments provision the same normalized stable identity IDs as
variables `MQSGA_RELEASE_AUTHORITY_ID` and
`MQSGA_INDEPENDENT_AUDITOR_ID`, and independently enrolled public keys as
environment secrets `MQSGA_RELEASE_PUBLIC_KEY_PEM` and
`MQSGA_AUDITOR_PUBLIC_KEY_PEM`. Pin each key to its verified identity through
organizational enrollment. Keys must be distinct; private keys remain with
their respective signers in approved key custody, never in the repository,
workflow artifacts or chat. Rotate/revoke through governance. Restrict access
to the evidence artifact to authorized reviewers and redact secrets and personal
or financial information not needed for assurance.

## Package contract

Upload a GitHub Actions artifact from the approved evidence collection process
containing the following files at its root:

- scope.json and scope.sig — release authority's detached signature over the
  exact JSON bytes. Schema `korenet.mqsga-release-scope/v1`; fields
  `release_id`, `commit` (40 lowercase hex), `authority_id`,
  `issued_at`, `expires_at`, and `subjects`. Each subject has
  `subject_id`, `image_digest` (sha256: plus 64 hex), and
  `excluded_identities` (canonical normalized owner, implementer and every
  signer; authoritative release inventory, not a self-declaration). Exactly
  110 unique canonical IDs are required. If a subject has no verifiable digest,
  including external nodes, hold the release. Multi-image subjects require a
  separately governed inventory model; do not invent a representative digest.
- pre.json and pre.sig — auditor's detached signature over the exact pre-review
  JSON. Schema `korenet.mqsga-independent-review/v1`; fields `phase` (pre),
  `release_id`, `commit`, `scope_sha256`, `auditor_id`,
  `auditor_key_sha256` (SHA-256 of public-key DER), `issued_at`,
  `expires_at`, and `subjects`.
- post.json and post.sig — same schema with phase post, plus `pre_sha256`
  binding the unchanged pre.json bytes. Post review must be later than pre.
- The referenced evidence and audit receipt files themselves. Every reference
  contains `file` (relative path), `sha256` (exact file hash) and
  `source_ref` (authoritative HTTPS reference). The independent auditor must
  actually retrieve and inspect the underlying source evidence, verify origin,
  scope and digest, not merely copy an asserted hash.

Each review subject contains `subject_id`, `image_digest`,
`runtime_digest` (post only), `open_findings` (empty for readiness),
`gates` (exactly the 16 named canonical gates, each with `gate`,
`verdict`, `evidence`, `findings`), and `audit_record` with
`audit_id`, `persistence` (mssql:omega_mqsga), `seal_verified`,
`outcome`, and `receipt` (same evidence reference shape).

Pre review requires PASS evidence for 14 gates; DEPLOYMENT and POST_DEPLOYMENT
must be NOT_RUN, with empty evidence and no claims of actual rollout.
Its audit outcome is AuditIncomplete, never ControlsVerified. Post review
requires all 16 gates PASS, matching runtime digest, independent verification
of the actual durable audit seal, and ControlsVerified. Audit IDs may not be
reused across subjects/phases. All signed documents must be current (at most
seven-day validity); if the release changes or the package expires, repeat
the relevant review. A genuine audit may find failed controls; retain those
findings in the authoritative audit store and do not use this success gate
to suppress or misrepresent them.

Use detached RSA/ECDSA SHA-256 signatures compatible with OpenSSL:
`openssl dgst -sha256 -sign <signer-private-key> -out scope.sig scope.json`.
Sign pre/post with the auditor's key, never the release authority's key.
This example describes the signing format; never export a production private
key from HSM custody to run it.

## Execution sequence

1. Engineering produces immutable image, SBOM, scans, CI results, change
   approvals, and a signed release scope for the exact protected main SHA.
2. Independent auditor obtains verified evidence and records the pre audit
   through the approved authenticated MQSGA service. Produce the signed pre
   review and original source receipts. No actual deployment gate is passed.
3. Authorized operator dispatches MQSGA independent release handoff on main,
   phase pre, supplying the exact release commit, evidence run ID and artifact name. Protected
   environment review is separate from signature checks.
4. A valid handoff artifact reports SIGNED_HANDOFF_VALIDATED_NOT_CERTIFIED.
   Release governance separately decides PNR/KORS, security, rollback and
   deployment approval. This workflow grants no deployment authority.
5. Authorized deployment pipeline records actual runtime digests and receipts.
   Independent auditor verifies all 16 gates, durable seal and post audit,
   then signs post.json binding pre.json. Dispatch phase post with the complete
   signed package for the same release commit, even if protected main has advanced. Only inventory data is read from the historical release commit; verifier code comes from current protected main.
6. Production acceptance remains a distinct signed decision by the authorized
   release authority. Do not use this workflow artifact alone to mark the
   registry CERTIFIED or to open financial operations.

## Remaining production integration

The handoff verifier checks signatures, exact bytes, canonical coverage,
freshness, declared separation of duties, artifact hashes and digest binding.
It does not independently query the audit store, validate a remote institution,
or establish that a source reference is truthful. The auditor and protected
release authority remain responsible for those checks. Source-level assessment
found that some MQSGA entry points accept caller-supplied identity/permission
fields; before connecting a write-capable automation, enforce authenticated
principal-to-auditor binding, authoritative owner/signer lookup, independently
verified evidence receipts, and audit-store access at the server boundary.
Do not re-enable the retired automatic review path or trust HTTP/CI success
as certification. Preserve historical audit records; independently review any
records produced by the retired runner.

## Failure handling

Missing, duplicate, stale, unsigned, altered, mismatched or incomplete input
fails closed. No output receipt on a failed validation. Remediate at source,
obtain fresh independent signatures and rerun. Offline tests use disposable
keys and synthetic data only; no test fixture is a production receipt.
