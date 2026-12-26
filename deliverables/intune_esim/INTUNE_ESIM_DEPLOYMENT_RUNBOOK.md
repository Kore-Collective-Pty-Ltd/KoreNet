# KoreNet eSIM — Intune Deployment Runbook

**Version:** 1.0.0
**Purpose:** Deploy carrier/aggregator eSIM connectivity to Intune-enrolled Windows devices using the SM-DP+ download server path, with the KoreNet eSIM service as lifecycle control plane.
**Repo anchors:** `KoreNet.API/Services/eSIMService.cs` (SM-DP+ client, LICK-signed), `Infrastructure/kubernetes/esim/esim-api-service-ingress.yaml` (`esim.korenet.cloud`), `docs/KORENET_ESIM_SCOPE_OF_WORK.md` (v2.0.0 spec).

---

## 1. Which path — decision

| Path | Platform | When |
|---|---|---|
| **A. SM-DP+ download server (Settings Catalog)** | Windows 11 — RECOMMENDED | Default. No per-device codes; device authenticates to SM-DP+ by EID. |
| **B. Activation-code CSV import (eSIM profile)** | Windows 10, or Win11 fallback | Only if carrier cannot do EID-based server provisioning. One-time-use codes, pooled/non-deterministic assignment. |

Use **Path A** unless the carrier/aggregator tells you otherwise.

---

## 2. Prerequisites (blocking — resolve before Intune config)

1. **Carrier/aggregator contract** — the operator behind `ESIM_SMDP_ENDPOINT` must provision eSIM profiles keyed to device EIDs on their SM-DP+. KoreNet's integration uses the aggregator-partnership model per the spec; KoreNet does not mint carrier profiles itself.
2. **SM-DP+ FQDN** — the same host configured in KoreNet `eSIM:SMDPEndpoint` / `ESIM_SMDP_ENDPOINT` (Key Vault). FQDN only — no scheme, no path. (Reference shape: Verizon publishes `2.vzw.otgeuicc.com`; your aggregator provides the equivalent.)
3. **Device EID manifest** — EIDs of every target PC must be supplied to the operator (from device packaging, or OEM/reseller bulk manifest). The operator stages one profile per EID on the SM-DP+.
4. **Devices** — eSIM-capable, Windows 11, enrolled/MDM-managed in Intune.
5. **Admin role** — Intune *Policy and Profile Manager* or equivalent.
6. **NOT sandbox** — `ESIM_SANDBOX_MODE` profiles (`8944…` ICCIDs) do not exist on any real SM-DP+. Intune-driven activation against sandbox data will fail.

---

## 3. Path A — Settings Catalog policy (step by step)

Intune admin center → **Devices → Windows → Configuration profiles → Create profile**:

- Platform: **Windows 10 and later**
- Profile type: **Settings catalog**
- Settings picker → category **eSIM** → add the download server setting
- Value: the SM-DP+ **FQDN** from §2.2 (bare hostname)
- Scope/assignment: device group of eSIM-capable Windows 11 devices
- Review + create

Resulting CSP effect on device: `./Device/Vendor/MSFT/eUICCs/{eUICC}/DownloadServers/{ServerName}` — node creation **triggers a discovery request** to the SM-DP+ immediately.

A Graph-ready payload template is in `intune-esim-download-server-settings-catalog.json` alongside this runbook.

### 3.1 Post-assignment device flow (no user action needed)

1. Policy lands → Windows eUICC CSP registers the download server and issues discovery.
2. PC contacts SM-DP+ over HTTPS; server authenticates the device **by EID**.
3. Matching staged profile is downloaded and installed; Windows enables per policy.
4. User sees the cellular plan in **Settings → Network & Internet → Cellular**.

### 3.2 Failure triage

| Symptom | Likely cause |
|---|---|
| Nothing downloads | EID not staged on SM-DP+ (manifest gap) — operator-side |
| Discovery error in eUICC CSP `ErrorDetail` | Wrong FQDN / TLS block — check egress filtering to the SM-DP+ host |
| Profile downloads but no connectivity | APN/data plan not active on carrier side |

Device-side diagnostics: `mdmdiagnosticstool` or Settings → Accounts → Access work or school → export management log; eUICC state visible under the eUICCs CSP.

---

## 4. Path B — CSV fallback (Windows 10 / non-server carriers)

Intune admin center → **Devices → eSIM** (or Configuration profiles → **eSIM cellular** profile type, preview):

1. Obtain batch activation codes from the carrier in GSMA format:
   `LPA:1$<SM-DP+_FQDN>$<Matching_ID>`
2. Populate `intune-esim-activation-codes-template.csv` (ICCID + activation code per row, one-time-use codes).
3. Import the CSV into the eSIM profile; assign to target device group.

**Caveats:**
- Codes are **one-time-use** — a consumed code cannot be reassigned.
- Assignment is **non-deterministic** — no control over which device receives which code. Treat as a pooled allocation; reconcile ICCID→device mapping afterwards via the KoreNet eSIM inventory.
- Feature is in public preview.

---

## 5. KoreNet control plane — post-activation lifecycle

Intune delivers activation only. All lifecycle operations go through the KoreNet eSIM service (`esim.korenet.cloud`, LICK-signed, Service Bus error routing):

| Operation | Endpoint |
|---|---|
| List device profiles | `GET /api/v1/esim/profiles/{eid}` |
| Enable profile | `POST /api/v1/esim/profiles/{eid}/{iccid}/enable` |
| Disable profile | `POST /api/v1/esim/profiles/{eid}/{iccid}/disable` (per service contract) |
| Connectivity status | `GET /api/v1/esim/connectivity/{eid}/status` |
| Usage metrics | `GET /api/v1/esim/connectivity/{eid}/usage` |

This keeps KoreID binding, certificate rotation, satellite-fallback routing, and audit evidence in one place regardless of how activation was delivered.

---

## 6. Non-Intune fleet

Payment terminals, IoT devices, and non-enrolled hardware do **not** go through Intune at all — they activate directly against the KoreNet eSIM service / carrier activation path per the spec. Intune coverage is limited to the enrolled Windows fleet (plus limited "Update cellular data plan" actions for corporate iOS/Android).

---

## 7. Evidence & audit notes

- Record the deployed policy ID, assigned group, SM-DP+ FQDN, and carrier contract reference in the change record.
- EID manifest exchange with the operator is personal-data-adjacent device inventory — handle per KoreNet compliance posture.
- Do not commit real activation codes or MatchingIDs to the repository; the CSV template is a shape-only artifact.
