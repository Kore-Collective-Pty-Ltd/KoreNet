## Summary

Complete the NCD KoreNation logo/seal branding on top of the merged #7295 and #7297 work. Preserve the existing crest route, shared audit storage, evidence boundaries and build-only workflow.

- Package the original logo and seal; expose only their allow-listed filenames.
- Add a fixed-size logo in the wrapping header, seal in the footer, and crest favicon.
- Keep compliance explicitly unverified. Brand marks do not attest funding, registration, quantum capability or sovereign certification.

## Technical Verification

- 169 tests passed with no exclusions in a main-based isolated snapshot with outbound Python network calls blocked.
- Tests cover NCD save/mapping guards, route/auth behavior, audit/publication outcomes, JavaScript helpers, build-only workflow and shared control center.
- Logo/seal route tests verify exact image bytes, packaging and rejection of unknown/traversal filenames.
- Browser checks confirm crest/logo/seal decode and header bounds at desktop and narrow mobile sizes. This is a rendering-only preview, not an authenticated production workflow test.
- Three-file diff only. Shared checkout HEAD and index preserved during isolated publication.

## Certification And Deployment Boundaries

Technical test evidence is not a sovereign attestation. No current provider-backed funding/settlement certification, cryptographic/quantum capability certification, live Teams receipt or comprehensive all-connector verification is claimed. The existing NCD image-build workflow requires human build-only confirmation. Production rollout remains a separate exact-image, rollback-bound, signed runbook operation. No build, rollout, financial execution or signing performed by this PR.

CorrelationId: ncd-brand-release-adadda76