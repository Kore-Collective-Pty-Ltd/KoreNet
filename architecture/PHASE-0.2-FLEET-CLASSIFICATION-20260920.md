# Phase 0.2 — Fleet Classification

**Date:** 2026-09-20
**Scope:** §0.2 — "Determine which namespace is canonical. Produce a written record of
the decision and the evidence for it." / "DEMONSTRATE: the classified inventory."
**Cluster:** `akskoreneet`
**Method:** live `kubectl get deploy -A -o json`; classification derived from desired
and ready replica counts, container images, and pod-spec configuration fingerprints.
Read-only throughout.

---

> **§7 is the finding that matters most in this document, and it is not about
> duplication.** 53 named international banks have an "edge node" reporting
> `"status":"LIVE"`. Every one of them is an nginx reverse proxy pointing back at
> KoreNet's own API, with that status string hardcoded. Read §7 first.

---

## 1. The original §0.2 premise was wrong, and is now corrected

§0.2 described the same services running in `default` (unconfigured) and `korenet`
(configured), and instructed scaling down the non-canonical fleet. Measured reality:

- **`korenetprod` is a third overlapping namespace** — not mentioned.
- Of the seven named settlement services, **six exist only in `default`**, running,
  with no database configuration and **no configured counterpart anywhere**.
  Scaling down "the non-canonical fleet" would have removed the only instance.
- The seventh, `korenet-settlement-authority`, has a configured instance in
  `korenetprod` at **0/0** — scaled to zero.

The corrective was committed on 2026-09-20 (`82595f678b`). Those six services need
**configuring**, not deduplicating.

---

## 2. Scale of the overlap

| measure | value |
|---|---:|
| deployments in `default` / `korenet` / `korenetprod` | **1,341** |
| distinct names | 1,073 |
| names present in 2+ of the 3 namespaces | **229** |
| distinct container images | 866 |

Namespace pairing of the 229: `default`+`korenet` 130, `default`+`korenetprod` 52,
all three 39, `korenet`+`korenetprod` 8.

---

## 3. Classification of the 229

§0.2 asks for each overlapping name to be classified split-brain, per-tenant, or dead.

| class | count | meaning |
|---|---:|---|
| **SPLIT-BRAIN, DIVERGENT** | **124** | 2+ instances serving, running **different images** |
| **SPLIT-BRAIN** | **16** | 2+ instances serving, same image |
| RESOLVED | 79 | exactly one serving; the rest already at zero |
| DEAD | 10 | no instance has desired replicas |
| **PER-TENANT** | **0** | — see §4 |

**140 genuine split-brains, 124 of them running divergent code.** Attestation is
meaningless across these: the control plane attests whichever instance it happens to
query, and for 124 names that is a different binary each time.

---

## 4. The per-tenant hypothesis is refuted

A legitimate reason to run one name in several namespaces is per-tenant isolation.
That is not what is happening:

- `default`, `korenet` and `korenetprod` carry **no tenant, customer or environment
  label** of any kind.
- **0 of 124** divergent deployments carry a tenant or customer label.

There is no tenancy signal in the cluster. The overlap is drift, not design.

---

## 5. How the 124 diverge

| divergence | count | reading |
|---|---:|---|
| **Different repository entirely** | **57** | the two instances are not the same application |
| Same image name, different registry path | 50 | `acr/X` vs `acr/korenet/X` — two publishing paths |
| Same repository, different tag | 17 | ordinary version drift |

Only the 17 are version drift. The 57 are the serious ones — for example
`africa-dashboard` runs `africa-dashboard:7.7.7` in one namespace and
`korenet/african-ai-engine:2.0.3` in another. Those are different programs sharing a
name.

---

## 6. Image concentration — measured, with the caveat it deserves

**274 of 1,341 deployments (20%) run an image shared by four or more differently-named
services.** The largest groups:

| deployments | image |
|---:|---|
| 162 | `korenet-api:20260429-live1` |
| 59 | `nginx:1.27-alpine` |
| 22 | `korenet/african-ai-engine:2.0.3` |

**This is not by itself a defect.** A multi-purpose image configured per deployment is
a legitimate pattern, and the evidence says that is largely what this is: across the
162 deployments on `korenet-api:20260429-live1` there are **109 distinct environment
fingerprints** and several distinct container ports (80, 5020, 5022, 5023, 50051).

The defensible finding is narrower:

- **53 of those 162 are byte-identical in configuration to another deployment** —
  same image, same environment, same ports, differing only in name.
- The largest such group is **25 deployments** (`blockchainswiftbridge`, `bonds`,
  `certifications`, `crypto`, …). Twenty-five identically-configured copies of one
  image cannot be twenty-five distinct services.

Also worth noting: `korenet-api:20260429-live1` backs **191 deployments** in total.
That is the same five-month-old tag as the pre-genesis readiness engine stopped under
§0.3 — a single stale image underpinning a large fraction of the fleet.

### Tag hygiene

| tag | deployments |
|---|---:|
| `7.7.7` | 495 |
| `20260429-live1` | 191 |
| `77.7.7` | 120 |
| **no tag (resolves to `:latest`)** | **54** |

**54 deployments run an untagged image.** What code is running cannot be determined
from the manifest, and a registry push silently changes it on next pull. That is
incompatible with attestation and with the immutable-image requirement in the
deployment gate.

---

## 7. The bank edge fleet reports LIVE connectivity that does not exist

This was found while classifying the 59 `nginx:1.27-alpine` deployments. It is not a
duplication issue and it is more serious than anything else in this document.

**55 deployments named `edge-<bank>-<region>`** present as bank connectivity nodes —
`edge-absa-southafricanorth`, `edge-barclays-westeurope`, `edge-bank-of-america-eastus`,
`edge-bny-mellon-eastus`, `edge-citibank-ny-eastus`, `edge-abn-amro-westeurope`,
`edge-bank-of-china-chinaeast2`, `edge-anz-australiaeast`, and so on.

Each is individually configured — 55 distinct fingerprints, 7 environment variables, a
per-bank nginx config and a TLS CA secret. They are not empty placeholders.

**What they actually do,** measured across all 56 config entries in the six
`regional-edge-nginx-*` configmaps:

| measured | result |
|---|---|
| configs hardcoding `"status":"LIVE"` in `/health` | **56 of 56** |
| distinct banks named as LIVE | **53** |
| `proxy_pass` targets pointing at an external bank | **0** |
| `proxy_pass` targets pointing back into KoreNet | **56 of 56** |

Every target is one of `api.korenet.cloud`, `api-southafricanorth.korenet.cloud`,
`api-westeurope.korenet.cloud` or `api-uaenorth.korenet.cloud`.

A representative config, `absa.conf`:

```nginx
location /health {
  return 200 '{"edgeId":"edge-absa-southafricanorth","bank":"Absa Bank Limited",
               "bic":"ABSAZAJJ","bankSlug":"absa","status":"LIVE"}';
}
location / {
  proxy_pass https://api-southafricanorth.korenet.cloud;
  proxy_set_header X-KoreNet-Corridor-BIC ABSAZAJJ;
}
```

The `/health` endpoint does not check anything. It returns a constant. The proxy does
not reach Absa; it reaches KoreNet's own API and adds a header naming Absa's BIC.

### Why this is the most serious item in Phase 0

1. **Anything that polls these endpoints sees 53 live bank connections that do not
   exist.** The response is a string literal, so it reports LIVE whether or not the
   upstream is reachable — and the upstream is us regardless.
2. **It names real third-party institutions.** Absa, Barclays, Bank of America, BNY
   Mellon, Citibank, ABN AMRO, Bank of China, ANZ, Bank of Uganda and 44 others are
   each asserted LIVE by KoreNet infrastructure.
3. **It is the §0.1 defect at the connectivity layer.** §0.1 hardened readiness checks
   so a `Passed` cannot be emitted without evidence. This is the same disease in a
   different organ: a health endpoint asserting a state rather than evidencing it. If
   the attestation machinery (§17) consumes these, it will **certify** 53 bank
   connections into existence — the §0.12 failure with a signature attached.

**Recommendation:** treat this as a Phase 0 blocker in its own right. Either the
`/health` endpoints must evidence a real upstream check, or the edge fleet must stop
presenting as bank connectivity. Do not let §17 attest anything that reads them.

---

## 8. What §0.2 should now require

The original exit criteria assumed deduplication. The measured estate needs four
different things:

1. **Configure, do not delete** — the six settlement services in `default` that have
   no database configuration and no configured counterpart.
2. **Resolve 140 split-brains**, prioritising the 124 divergent ones. For the 57
   running entirely different repositories, decide which is the real service; the name
   collision is the bug.
3. **Pin the 54 untagged images.** An untagged image cannot be attested.
4. **Collapse the 53 duplicate-configuration deployments**, starting with the group of
   25 byte-identical copies.

And separately from §0.2, on the strength of §7: **stop the bank edge fleet asserting
LIVE.**

---

## 9. Evidence

Classification data: `.tmp/overlap-classes.json`. Every count in this document is from
a live cluster read on 2026-09-20 and is reproducible with
`kubectl get deploy -A -o json`. No cluster state was modified in producing it.
