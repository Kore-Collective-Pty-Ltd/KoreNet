# Umbrella Read Backend

## Scope

Continued the umbrella repair with two real read adapters in [ReadBackend.cs](../../umbrella-services/api/ReadBackend.cs). [Program.cs](../../umbrella-services/api/Program.cs) replaces Docker-generated source. The [V5 build receipt](UMBRELLA_READ_API_BUILD_V5.json) binds all five build inputs, including the failure audit sink and pinned chiseled runtime recipe, to a local image ID. Earlier receipts remain historical; V4 exposed a directory-ownership difference corrected in V5. No registry push or deployment occurred.

## Limitations

The implementation is tested with mocked responses and an actual container calling an isolated HTTPS fixture, not live production credentials. Evidence indexing, dashboard data, ingestion, PDF rendering and snapshot signing remain incomplete. Readiness stays HTTP 503. Service Bus transport is implemented but live delivery and Teams forwarding are not verified. The API image is scanned; visual branding verification and certification are not established. Metadata labels alone establish neither.

## Implemented Reads

| Umbrella route | Existing upstream contract |
|---|---|
| GET /api/approvals?limit=1..100 | [ApprovalsV1Controller](../../KoreNet.API/Controllers/ApprovalsV1Controller.cs): /api/v1/approvals/queue |
| GET /api/evidence/jobs/{jobId} | [EvidencePackOpsController](../../KoreNet.API/Controllers/EvidencePackOpsController.cs): /api/v1/ops/evidence/jobs/{jobId} |

`UMBRELLA_READ_API_URL` must explicitly identify a reviewed HTTPS origin without credentials, path prefix, query or fragment. It defaults to unset, including in Compose. Do not point it at the umbrella API itself. The owning upstream validates the caller's bearer token and authorization; the adapter's header-presence check does not validate tokens or grant roles. Upstream tenant enforcement must be verified before release.

Only the caller's bearer authorization, optional tenant ID/slug, generated correlation ID and JSON Accept header are forwarded. Cookies and internal service tokens are not forwarded. Redirects, cookies and proxies are disabled on the HTTP client. There is no write forwarding or request-controlled destination.

## Validation Results

- 38 .NET adapter/audit cases passed: exact routes, response preservation, header boundaries, invalid configuration, limit/job validation, auth failures, timeout/cancellation, invalid JSON, oversized responses, safe audit payloads and explicit delivery outcomes.
- 14 source and actual-container regressions passed across the final API and the existing four companion images, including trusted HTTPS reads, rejected synthetic credentials, untrusted-certificate rejection and application/package integrity. Certificate verification was not disabled.
- Docker Compose configuration validation passed.
- Nginx API/dashboard upstreams now match the containers' port 8080; a source regression covers those bindings. A full Nginx runtime integration test was not performed.

## Failure Audit

[FailureAudit.cs](../../umbrella-services/api/FailureAudit.cs) uses `DefaultAzureCredential` and the fixed `korenet-infrastructure-errors` topic. Configure `UMBRELLA_AUDIT_NAMESPACE` with a Service Bus namespace FQDN and `UMBRELLA_AUDIT_TENANT_ID` with the deployment tenant GUID. Provision the runtime identity and Data Sender permission separately; no connection string is accepted by this sink. The configured tenant is event metadata, not proof of authorization or credential tenant binding.

Caught backend transport, timeout and response-validation errors retain HTTP 502. Their `X-Audit-Delivery` header reports `DELIVERED`, `NOT_CONFIGURED` or `FAILED`. Delivery is awaited with its own five-second deadline and no SDK retries. An undelivered event is logged explicitly; there is no durable outbox or guaranteed eventual delivery. Input/auth/configuration rejections and forwarded 401/403/404/429 responses do not pass through this failure sink.

Events contain generated identifiers, correlation/causation, deployment tenant, timestamp and safe exception type. Bearer tokens, cookies, upstream bodies and caller-supplied tenant values are excluded. Unit tests mock the broker; local TLS tests leave audit configuration unset and publish no Service Bus messages.

## Response Behavior

Missing bearer authorization returns 401 without an upstream request. Missing or invalid trusted-origin configuration returns 503. Upstream 401/403/404/429 statuses remain failures; redirects, server errors, non-JSON responses and invalid top-level JSON shapes return 502. Successful JSON bytes are preserved without converting empty or missing data into generated results. Responses use `Cache-Control: no-store` and correlation headers. A 15-second deadline and 2 MiB response limit bound the read.

## Inferences

These adapters remove two implementation gaps, but passing mocked and isolated HTTPS reads do not establish connected production authorization, tenant isolation, data completeness or operational readiness.

## Runtime Hardening

The [hardening review](UMBRELLA_RUNTIME_HARDENING_REVIEW.json) records an offline comparison using the same pinned Trivy scanner and database updated at `2026-09-13T19:03:02.879390299Z`. V3 had 7 medium and 5 low package/CVE findings; V5 has 2 medium and 1 low. Set comparison on `(package, vulnerabilityId)` verifies 9 removed pairs and no new pairs. No high/critical or .NET-package vulnerabilities were reported by that scan; this is not proof of their absence beyond scanner coverage.

Remaining findings have no fixed version reported in that database:

| Package | Installed Version | Finding | Severity |
|---|---|---|---|
| libc6 | 2.39-0ubuntu8.9 | CVE-2026-18374 | MEDIUM |
| zlib1g | 1:1.3.dfsg-3.1ubuntu2.2 | CVE-2026-85091 | MEDIUM |
| libicu74 | 74.2-1ubuntu3.1 | CVE-2025-5222 | LOW |

The pinned chiseled-extra runtime retains ICU/globalization, certificate verification and managed probes. The newer baseline libc/zlib files and their real package records are retained. Tests verify the entire `/app` tree's bytes, modes, ownership and links against V3, non-duplicate package records, and absence of removed shell utilities. Runtime UID remains 1654. Build stages use root only to assemble the image. Confidence is high for this local measured comparison; production behavior and subsequent vulnerability disclosures remain outside this evidence.

## Remaining Requirements

Supply a reviewed upstream origin and complete production read integration verification. Confirm upstream tenant authorization, runtime identity and external error routing, including Teams forwarding. Establish a real evidence-index contract before enabling the index or readiness. The dashboard, worker, renderer and snapshotter still need their own real backend implementations; their earlier explicit failure behavior remains unchanged.

The five locally built umbrella services in Compose now use distinct `korenet-review/umbrella-<component>:local` names and `pull_policy: build`, rather than registry-qualified names that could select unrelated images. Service names, ports and production manifests are unchanged. The focused image/context/probe regression and `docker compose --file umbrella-services/docker-compose.yaml config --no-interpolate --quiet` passed. This is local build wiring, not a production release mapping. The optional build-tool rewrite was deferred; existing Docker builds remain usable.

The nearby [evidence operations controller](../../KoreNet.API/Controllers/EvidencePackOpsController.cs) provides individual jobs and pack status, not an index. The examined [forensic controller](../../KoreNet.API/Controllers/ForensicsController.cs) generates evidence claims in its read handler; it was not adopted as a recorded-evidence source. This is a bounded local contract check, not an exhaustive claim that no catalog exists elsewhere.

## Method

Built only the changed API from an isolated context containing its Dockerfile, project and three C# files. Tests target the exact recorded local image and clean up test containers and the HTTPS fixture. API ports bind to loopback; the temporary host fixture binds all interfaces to permit Docker access and serves only synthetic responses. A temporary test CA is mounted read-only for the trusted case; the untrusted case has no trust override. The other images continue to use the previously verified rebuild receipt. Nginx and Compose source changes do not mutate live routing.

Reproduce container tests with `UMBRELLA_IMAGE_TESTS=1` and `python -m pytest tests/test_umbrella_image_truth.py --noconftest -o addopts= -q`. The TLS test requires `cryptography`. Recorded outputs are `.tmp/umbrella-v5-container-tests.xml` and `.tmp/umbrella-audit-tests/umbrella-audit.trx`; these local test artifacts are not production attestations. The hardening review hashes the build receipts, raw scans, SBOM, database metadata and final container test output; raw artifacts remain local under `.tmp`.

## Conclusion

Two bounded, authenticated-upstream reads and a failure audit transport are implemented. The rebuilt API removes nine measured package/CVE findings while preserving local HTTPS behavior and application integrity. Three OS findings remain. The umbrella suite remains a local partial candidate, not a deployed, certified or fully implemented service fleet.