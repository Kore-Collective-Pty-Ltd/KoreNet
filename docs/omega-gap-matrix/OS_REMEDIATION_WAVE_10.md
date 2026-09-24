# OS Remediation: Ten Parallel Reviews

## Scope and Data Examined

Ten read-only workers reviewed package usage, native dependencies, probes, official runtime variants, vendor advisories, scanner coverage and build isolation. Implementation and validation were performed centrally. The [measured comparison](OS_REMEDIATION_REVIEW.json) covers a local runtime-only candidate derived from the previously deployed OpenAPI image, not every image in the fleet.

## Data Limitations and Quality Issues

The candidate is **not pushed or deployed**. Full API startup, live TLS/mTLS, PDF rendering/fonts, and end-to-end ingress/egress integration have not been validated on the changed OS. Native PDF libraries load successfully; that is not a complete rendering test. Existing configurable Python subprocess paths are not established as functional in either parent or candidate.

## Verified Findings

[Dockerfile.runtime-hardening](../../KoreNet.API/Dockerfile.runtime-hardening) copies `/app` from the immutable parent image into Microsoft's digest-pinned Noble chiseled-extra runtime. ICU, time zones and CA certificates remain available. [The managed probe](../../KoreNet.API.HealthProbe/Program.cs) replaces the curl/shell healthcheck with a fixed localhost GET, no redirects or proxies, and a five-second timeout.

Inspection verified all 2,948 application-tree entries unchanged, including file hashes, modes, numeric ownership and link targets. Entrypoint, working directory, port, UID 10001 and branding labels are preserved. Curl/libcurl, tar, Perl, login/passwd, systemd and udev utilities/packages are absent. Required native libraries and explicit package records remain; records are deduplicated rather than stripped to conceal findings.

The initial chiseled candidate lacked PDF dependencies. The final recipe retains the required zlib/GnuTLS dependency closure and adds Ubuntu's JPEG library, which was also missing from the parent. The chiseled base's older glibc introduced fixable findings; the final recipe retains the parent's newer glibc and matching loader instead. No dependency or application functionality was deliberately disabled to lower the scan count.

## Calculated Results

| Image | Critical | High | Medium | Low |
|---|---:|---:|---:|---:|
| Parent, rescanned | 0 | 0 | 17 | 5 |
| Local candidate | 0 | 0 | 2 | 1 |

Nineteen package/CVE occurrences disappear, with zero new occurrences. Both images used the same pinned Trivy 0.69.3 scanner and cached database (updated `2026-09-13T19:03:02.879390299Z`), all severities and no vulnerability exclusions. Candidate OS detection remained Ubuntu 24.04 with 21 inventoried packages. Counts are image-manifest findings, not exploitability claims. Confidence: high for the recorded artifacts and comparison only.

## Patterns and Anomalies

Lower counts reflect removed packages, independently checked in the merged filesystem. They do not reflect ignored unfixed CVEs or removed metadata. Remaining libraries are deliberately visible to the scanner. A CycloneDX SBOM is retained locally at `.tmp/openapi-os-final-v2-sbom.json` alongside the raw scan.

## Inferences

Reduced runtime contents are expected to reduce exposed functionality, but these checks do not establish application-level exploitability or complete production compatibility. No certification claim is made.

## Unknowns and Additional Data Required

| Residual finding | Required library | Vendor evidence |
|---|---|---|
| CVE-2026-18374, Medium | libc6 2.39-0ubuntu8.9 | [Ubuntu: Noble fix deferred](https://ubuntu.com/security/CVE-2026-18374) |
| CVE-2026-85091, Medium | zlib1g 1:1.3.dfsg-3.1ubuntu2.2 | [Ubuntu: Noble fix deferred](https://ubuntu.com/security/CVE-2026-85091) |
| CVE-2025-5222, Low | libicu74 74.2-1ubuntu3.1 | [Ubuntu: Noble vulnerable, no fixed version established](https://ubuntu.com/security/CVE-2025-5222) |

Vendor status was checked directly. Ubuntu notes no upstream glibc fix as of September 3 and no verified zlib developer fix as of September 11. ICU concerns a command-line tool; absence of that tool is recorded but is not used to suppress the package finding. A vulnerability-free compatible Noble image cannot be established from the available fixes. Do not remove ICU, swap libc families, or apply unverified patches merely to clear the report.

## Methodology and Calculations

Same-database scan comparison uses `(VulnerabilityID, PkgName)` sets for removed/new occurrences and counts all reported severities. Raw scans and integrity evidence are hash-linked in the comparison report. Docker-export manifests verify the application tree without running the API. Network-disabled, read-only containers with all capabilities dropped executed 15 smoke checks for probe responses/errors, culture formatting, time-zone lookup, CA-store presence and both PDF native libraries. Ten persisted [probe regressions](../../KoreNet.API.Tests/ManagedHealthProbeTests.cs) and 39 [image-assurance tests](../../tests/test_omega_certification.py) passed.

## Concise Conclusion

The local candidate removes 19 of 22 residual findings; three required-library findings remain vendor-blocked. Production retains the already-working OpenAPI release. Before promoting this runtime change: complete API/PDF/TLS regression checks, inspect the final image and SBOM, publish a reviewed digest, re-attest rollback, and obtain a fresh governed approval for the changed image. The previous OpenAPI rollout confirmation is not reused for this candidate.