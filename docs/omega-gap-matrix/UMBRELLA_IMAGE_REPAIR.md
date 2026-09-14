# Umbrella Image Repair

The subsequent [read-backend implementation](UMBRELLA_READ_BACKEND.md) adds approval-queue and evidence-job adapters and a newer API image. This document retains the preceding five-image repair results.

## Scope and Data Examined

Rebuilt the five umbrella image recipes identified in the missing-image investigation: API, dashboard, evidence worker, PDF renderer and snapshotter. [Final build receipts](REPAIRED_IMAGE_BUILD_REVIEW_V2.json) record source hashes, local tags and exact image IDs. Earlier build reports remain historical snapshots, not current source hashes.

## Limitations

The underlying approval, evidence, dashboard-data, PDF queue/rendering and snapshot/signing implementations remain absent. This change repairs misleading runtime behavior and local orchestration; it does not replace those backends with simulations or claim they are complete. The 20 unmapped image references and 13 replacement mappings from the earlier fleet inventory are outside this five-image repair.

## Verified Fixes

- Removed fabricated empty approval/evidence queues and dashboard totals.
- Unsupported business endpoints and readiness return HTTP 503 with `NOT_IMPLEMENTED`, a correlation ID and `executionPerformed:false`.
- Process liveness remains separate and returns HTTP 200 when the HTTP application is running.
- Removed unused gRPC reflection and its package dependencies from the API recipe.
- Snapshotter no longer logs fictitious snapshots or LICK signatures. It emits one structured failure on stderr, marks execution/signing false, and exits 1 without writing artifacts.
- All five images run as non-root UID 1654.
- Four HTTP images have managed, fixed-target health probes with a five-second timeout and redirects/proxies disabled; curl is no longer required for their probes.
- Compose no longer gives the API a dependency on itself. API/dashboard port mappings now match port 8080; repaired services use that API port.
- Snapshotter has no nonexistent HTTP probe and no automatic restart loop in Compose. The ignored Compose version field was removed.

## Results

All five final images built successfully in parallel. All 11 [source and real-container tests](../../tests/test_umbrella_image_truth.py) passed. Docker Compose configuration validation passed. Image metadata and source hashes were checked, and test containers were removed afterward.

## Observed Behavior

Runtime tests exercise HTTP liveness, readiness and every former fabricated-success endpoint, plus rejected POST requests. Managed probes succeed against the running container and fail when no listener exists. The snapshotter exits nonzero with no signature claim. Containers run read-only with all capabilities dropped; filesystem-diff checks found no written artifacts.

## Inferences

A successful image build or liveness check does not establish service readiness. These images intentionally remain unready because the required backend functionality is missing.

## Remaining Requirements

Production release still requires real implementations or approved backend mappings, authentication/tenant controls, EventBus and Teams integration, and corresponding functional tests. No new runtime notification integration is claimed: snapshotter failure delivery is explicitly local stderr. Images have not been scanned or certified in this repair, and metadata branding does not prove packaged visual assets.

## Methodology

Each build used an isolated copy of its Dockerfile and a unique review tag, with the source checked unchanged afterward. Tests are opt-in via `UMBRELLA_IMAGE_TESTS=1` and bind HTTP test ports to loopback only. No credentials or production endpoints were supplied. JUnit results are retained locally in `.tmp/umbrella-repaired-final-tests.xml`.

## Conclusion

Five images rebuilt; false-success/readiness and identified Compose/probe issues are repaired. Nothing was pushed or deployed, and active `:prod` references were not populated. Missing backend functionality remains explicitly blocked rather than fabricated.