# Missing Image Build Review

Subsequent source fixes and rebuilt candidates are recorded in the [umbrella image repair](UMBRELLA_IMAGE_REPAIR.md). This report retains the earlier investigation and build snapshot.

## Scope and Data Examined

Read-only ACR repository inventory and Kubernetes pod, Deployment, StatefulSet, DaemonSet and CronJob image references were retrieved from `akskoreneet`, `akskoreneet-australiaeast`, `akskoreneet-canadacentral` and `akskoreneet-eastus2`. All four queries succeeded. See the [scope report](MISSING_IMAGE_SCOPE_REVIEW.json) and [build receipt](MISSING_IMAGE_BUILD_REVIEW.json).

## Data Limitations and Quality Issues

Repository existence does not prove every tag/digest exists. Live failing pull references were considered separately. Uninstalled charts and historical manifests are outside this inventory. Generated placeholder services must not be represented as working production implementations.

## Verified Findings

Five concurrent isolated Docker builds succeeded for the source-backed umbrella recipes: API, dashboard, evidence worker, PDF renderer and snapshotter. Each image ID matches its build output; entrypoints, source hashes and explicit review-only labels were checked. No source directories were modified. Local tags and exact image IDs are in the build receipt.

These recipes generate application source inline and return fixed empty counts or explanatory responses. The snapshotter prints snapshot/signature success without actually generating or signing artifacts. They were built for inspection only, not started, certified or promoted. OmegaFinal/omega_full metadata labels do not establish functional completeness or certification; no visual-asset verification was performed for these placeholder images.

## Calculated Results

- 38 absent repository names were referenced in the four-cluster pod/template inventory.
- 5 have completed local review builds; these are the five repositories seen in current image-pull failures.
- 13 have replacement mappings in the existing [remediation contract](../../config/releases/missing-image-remediation.v1.json); all 8 distinct replacement digests were independently confirmed present in ACR.
- 20 do not yet have an established source mapping in this assessment. Their exact names are listed in the scope report.

Counts are computed from the recorded inventory, not from text mentions in documentation. Confidence is high for this bounded snapshot; it is not a claim that all fleet image references are resolved.

## Patterns and Anomalies

The five missing `umbrella/*:prod` references appear in [hydrated chart values](../../charts/korenet-umbrella/values.hydrated.yaml), while [CI](../../.github/workflows/ci.yml) builds hyphenated `umbrella-*` repositories from the same placeholder recipes. Other dormant regional templates use older `korenet/*-service` names. Filling absent production tags could immediately activate waiting pods, so no such tags were published.

## Inferences

Some absent names may be stale repository aliases, but similarly named source directories are insufficient evidence of compatible entrypoints, ports, data contracts and controls. No replacements were inferred from names alone.

## Unknowns and Additional Data Required

Production use of the five umbrella candidates requires real service implementations or an explicitly reviewed replacement mapping. The remaining 20 names require authoritative Dockerfile/context and workload compatibility mappings. The existing 13 mappings still need current release/rollout review; registry presence is not service readiness.

## Methodology and Calculations

Compared normalized registry repository names with structured workload image fields, kept pull-failure observations separate, then cross-referenced exact current-image strings against the existing remediation contract. Build contexts contained only the corresponding existing Dockerfile because each recipe creates its own inline source. Five workers built unique `korenet-review/umbrella-*` tags and verified image identity and entrypoints. No bulk helper that restarts workloads was executed.

## Concise Conclusion

Five identified missing-image recipes are built locally and preserved as review-only candidates. The larger request remains incomplete: production-ready implementations/source mappings are missing or require review. No images were pushed, deployment pins changed, workloads restarted, or certification claims issued.