# Connectivity Programme

| Field | Value |
|---|---|
| Title | AFRA Global - Connectivity Programme |
| Document ID | AFRA-16-CONNECTIVITY-PROGRAMME |
| Version | 1.0.0 |
| Status | DRAFT - proposed service design; no coverage or procurement commitment |
| Prepared | 2026-09-08 |
| Purpose | Establish site-specific connectivity, device access and safe service continuity. |
| Scope | Survey, service design, procurement requirements, acceptance and exit; excludes asserted geographic coverage. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5, 7, 8.2 and 9.3 |
| Accountable role | Chief Technology Officer with Operations site owner; assignments require evidence |
| Assurance | Security and Audit |
| Classification | INTERNAL source requirements; ASSUMPTION proposed methods |
| Review | Before site adoption; access, supplier, safety, power or service change |

## DEPENDENCIES

| Input | Required evidence | Unresolved response |
|---|---|---|
| Site and service scope | Lawful access/occupancy, local eligibility and permitted service | Hold site activation |
| Demand and barriers | Scoped user-journey assessment with collection basis | Do not infer demand from national connectivity figures |
| Supplier and resources | Contract, lawful service scope, lifecycle cost and funding review | No coverage promise or procurement commitment |
| Continuity | Tested assisted/offline workflow, support and safe power arrangements | Restrict reliance on untested connection |

## REFERENCES

- [Digital strategy](DIGITAL_STRATEGY.md): architecture, portability and acceptance.
- [Supplier management](../29_Operations/SUPPLIER_MANAGEMENT.md): sourcing and contract oversight.
- [Service levels](../29_Operations/SERVICE_LEVELS.md): adopted performance and support agreements.
- [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md): geographic measurement limits.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| Site design and accessibility | Operations site owner and inclusion lead | PENDING | Survey, options and access tests |
| Security and recovery | Security and Audit | PENDING | Independent test findings |
| Adoption | Programme Owner | PENDING | Scope/version decision |
| Procurement and site release | Applicable human authority | Not granted here | Separate delegated decision and accepted evidence |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed connectivity assessment, device lifecycle and verification |

## CROSS REFERENCES

- [Digital inclusion](DIGITAL_INCLUSION.md): equal assisted access.
- [Security standard](SECURITY_STANDARD.md): shared devices, sessions and incident controls.
- [Business continuity](../29_Operations/BUSINESS_CONTINUITY.md): restoration and handover.

## APPENDICES

### A. Survey to Acceptance Workflow

PROPOSED / ASSUMPTION: design each service site from recorded observations, not carrier marketing or national averages. This follows Charter Article 3 and the digital-access quality rule. No site condition, supplier capability, service hours or device inventory is asserted here.

1. Register site/service, local boundary reference, intended operating hours and necessary workflows. Obtain permission for a survey and minimise participant information.
2. Survey power, signal, throughput, latency, outages, physical access, device sharing and safe support. Record instrument/method, location precision justified by purpose, time/zone, conditions, attempts and failed observations. A successful spot test does not establish continuous coverage.
3. Compare feasible options using lawful local supplier evidence, total lifecycle cost, repair/support, portability, energy needs and accessibility. Separate quoted performance from observed results; do not assign numeric targets without the service-level approval process.
4. Map every critical journey to primary channel, alternative and safe hold. Document which steps can queue offline and which require online authoritative checks. Payment instructions and protected approvals must not be improvised on an offline device.
5. Seek Finance and delegated human procurement approval for actual obligations. Technical recommendation is not a purchase or a claim that funding exists.
6. Install only through the authorised operational process; test end-to-end service under normal, degraded and disconnected conditions. Independent acceptance verifies the actual journey, not merely link status.
7. Publish evidenced hours and access arrangements. Monitor service records, failures and assistance needs; review at monthly operations and after material interruption.

### B. Site Assessment and Option Form

| Field | Type/requirement | Check |
|---|---|---|
| assessment_id, site_ref, service_version | Unique assessment and scoped site/service identifiers | No invented geographic codes |
| authority_ref, safety_ref | Permitted survey/access and qualified safety assessment | Missing evidence holds affected fieldwork |
| observation | Method, instrument, timestamp/zone, duration, conditions, result/unit, failure reason | Failed attempts retained; unknown distinct from zero |
| demand_basis | Journey type, evidenced concurrent need, source and uncertainty | No participant counts inferred from national population |
| option | Supplier/service, evidence date, price currency/basis, lifecycle costs, restrictions | Quotes are not commitments or verified coverage |
| service_requirements | Critical journeys, approved thresholds, coverage windows and owner | UNSET threshold cannot produce a compliance verdict |
| fallback | Trigger, permitted steps, secure custody, contact route and reconciliation | Independently test loss and recovery |
| acceptance | Test plan, observed results, independent reviewer, defects and release decision | Unexecuted tests remain NOT TESTED |

### C. Device and Offline Record Lifecycle

Assign each programme-managed device a non-personal asset reference, custodian, access profile, supported configuration, maintenance plan and disposal method. Keep security secrets outside inventory exports. Shared devices must isolate sessions, clear temporary personal data, prevent one participant seeing another's work, and offer private assistance. Lending terms cannot charge for access to a benefit or create compulsory recruitment.

An approved offline case receipt contains local receipt ID, original received time/zone, service, minimal participant reference, collector authority, consent/basis reference and reconciliation state. Protect storage and custody according to the approved local security plan. On recovery, upload through authenticated access, match receipt IDs, preserve original times, identify duplicates and obtain source-system acknowledgement before marking synchronised. Retain or dispose of local copies under the approved retention schedule. An unknown sync result remains unresolved; do not blindly create a second case.

### D. Exceptions and Verification

| Scenario | Required outcome | Evidence |
|---|---|---|
| Power/network failure during intake | Safe receipt or explicit failure plus assisted route; no false completion | Journey trace and custody record |
| Primary and alternative share a dependency | Correlated failure disclosed; alternative not labelled independent | Dependency diagram and exercise result |
| Device lost or compromised | Restrict affected access, incident referral and safe participant support | Incident and recovery decisions |
| Reconnection replays a queue | Each case acknowledged once; original receipt times preserved | Queue/source-system comparison |
| Supplier exit | Lawful export, restored access and verified disposal/retention | Exit exercise and independent review |

Verification form records site/version, scenario, tester, expected and observed result, source logs, independent reviewer, defects, retest and human acceptance. Report observed service availability as successful approved journey probes / scheduled valid probes for the stated window, with missing probes separately; do not call missing observations outages or successes. Final metric adoption belongs to the dashboard dictionary and service owner. Local survey, actual prices, staffing, safe power and performance targets remain evidence inputs, not claims of presence or absence.# Connectivity Programme

| Field | Value |
|---|---|
| Title | AFRA Global - Connectivity and Device Access Programme |
| Document ID | AFRA-16-CONNECTIVITY-PROGRAMME |
| Version | 1.0.0 |
| Status | DRAFT - proposed design; coverage, suppliers and resources unverified here |
| Prepared | 2026-09-08 |
| Purpose | Design and accept location-specific connectivity with maintained assisted alternatives. |
| Scope | Site assessment, channels, device access, maintenance, resilience and supplier exit; excludes assumed national coverage and infrastructure deployment. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5, 7, 8.2 and 9.3 |
| Accountable role | Chief Technology Officer with Operations; proposed allocation |
| Assurance | Security and Audit with inclusion review |
| Classification | INTERNAL requirements; ASSUMPTION for proposed delivery process |
| Review trigger | Before adoption; site, supplier, service demand or coverage change |

## DEPENDENCIES

| Input | Evidence required | Unknown response |
|---|---|---|
| Eligible service location | CE/PE dossier, lawful site access and accountable local party | No service activation inferred from connectivity |
| Local needs and conditions | Dated site observations, lawful access-needs assessment, power and support evidence | Survey within approved scope; do not extrapolate national figures |
| Supply and lifecycle support | Lawful procurement, contract, costs, maintenance and exit evidence | No coverage/cost promise |
| Safe processing | Device/security standard, lawful residency and offline custody | Hold sensitive processing on unsafe channels |

## REFERENCES

- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): digital access cannot condition benefits.
- [DIGITAL_STRATEGY.md](DIGITAL_STRATEGY.md): service acceptance and portability.
- [Supplier management](../29_Operations/SUPPLIER_MANAGEMENT.md): supplier qualification and acceptance.
- [Business continuity](../29_Operations/BUSINESS_CONTINUITY.md): fallback and restoration process.
- [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md): local evidence and geographic limits.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| Site/channel design | Technical service owner and Operations | PENDING | Survey, options and lifecycle resource review |
| Security and equivalent access | Security and Audit, inclusion reviewer | PENDING | Tested controls and fallback |
| Adoption | Programme Owner | PENDING | Recorded version and limits |

These are responsibilities for review, not appointments, procurement decisions or proof of working connections.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed site assessment, channel acceptance and continuity instruments |

## CROSS REFERENCES

- [DIGITAL_INCLUSION.md](DIGITAL_INCLUSION.md): barriers and equivalent service journeys.
- [SECURITY_STANDARD.md](SECURITY_STANDARD.md): endpoint and network protections.
- [Operations manual](../29_Operations/OPERATIONS_MANUAL.md): staffed coverage and handover.

## APPENDICES

### A. Site Assessment Form

Use one record per site/service scope, not one national coverage assertion. The process is proposed; actual geography, performance, devices and resources remain unknown until evidenced.

| Field | Type/validation | Decision use |
|---|---|---|
| assessment_id, site_ref, service_ref | Stable identifiers with country/subdivision source and boundary version | Precisely delimit the service area; exact coordinates restricted where sensitive |
| observation_window | Start/end, source time zone, collection method and assessor | Do not generalise one successful probe to continuous availability |
| tasks_tested | Journey, payload class, endpoint, device/channel and expected response | Test the actual service, not just signal bars |
| connectivity_observations | Attempt time, outcome, latency if measured, error, supplier and evidence | Preserve failed and missing probes |
| power_support | Observed supply interruptions, restoration arrangements, maintenance contact evidence | No assumed backup duration |
| access_needs | Lawfully collected language, mobility, shared-device and affordability constraints | Aggregate safely; no inferred traits |
| options | Channel, evidence of reach, costs/currency, lawful basis, dependencies, exit and limitations | Compare using the same tasks and observation scope |
| agreement_refs | Supplier contract, site permission, licence where required, staffing and resource basis | Required before commitment |
| acceptance | Reviewer, decision, conditions, limits, review date and test references | UNKNOWN is not accepted coverage |

Bandwidth, latency, uptime targets, device quantities and costs are UNSET here. Each adopted value needs a source/basis, owner, approved service agreement and review date; no numerical promise follows from this template.

### B. Design and Delivery Workflow

1. Operations identifies the service tasks and eligible location. The inclusion lead records how people without connectivity can request and receive the same service.
2. Technical staff gather scoped observations with permission. Separate provider advertised coverage, measured site observations and participant reports by provenance and confidence.
3. Compare viable fixed, mobile, shared-access or other lawful channel options only where evidence supports them. Evaluate power dependency, recurring costs, privacy, repairability and exit alongside performance. Do not preselect a vendor from an unsupported coverage claim.
4. Finance reviews lifecycle resources; procurement follows the existing supplier procedure. Obtain terms for maintenance, data custody, export and termination without implying any contract exists.
5. Configure and test only through separately authorised operational processes. This document deploys nothing. Record real service-journey outcomes, including inaccessible and failed tasks.
6. The site owner accepts the channel and fallback scope with independent review. Communicate coverage hours and limitations exactly as evidenced. A connection does not establish PE-05 payment reach or sector readiness.
7. Monitor source-system service attempts, device faults, channel switching and unresolved access complaints. Review performance over comparable observed windows with missing telemetry disclosed.

### C. Device Access and Assisted Sites

Shared devices require isolated user sessions, no saved participant credentials, automatic session termination under the approved security configuration, encrypted authorised storage, accessible input/output and a tested reset between users. Staff may assist navigation but may not retain credentials or approve financial actions for a participant. Do not place personal records on a communal screen or audible speaker without a safe consented arrangement.

Device inventory contract: asset_ref; custodian; location scope; ownership/loan basis; approved configuration version; update/support lifecycle; last check; fault state; repair/return history; sanitisation evidence. Inventory is not a participant registry. Loss or theft routes to the security incident procedure, with affected sessions and stored data assessed before reuse.

An equipment loan or training session cannot become a fee or recruitment condition for membership. Technical assistance is distinct from a bank's verification or participant control of a destination.

### D. Outage and Restoration

| Failure | Response | Restart check |
|---|---|---|
| Connectivity lost | Inform staff, preserve request receipts and offer approved assisted/offline intake | Reconcile queued receipts into the source case system |
| Device unsafe or compromised | Remove affected device from sensitive service; offer safe alternative | Independent security clearance and functional test |
| Power or premises unsafe | Suspend affected site work, arrange verified safe referral | Site safety and support evidence |
| Provider unavailable | Assess tested alternate under contract; otherwise communicate bounded service interruption | End-to-end service test, not only network reachability |
| Offline queue conflicts | Retain originals and timestamps; human case review before merge | Canonical case links and no lost or duplicated requests |

Offline intake stores only authorised minimal information with custody and expiry controls. No offline payment instruction is automatically replayed on restoration. Finance must resolve uncertain outcomes under the separate human payment workflow. Loss of digital access never by itself changes eligibility.

### E. Acceptance and Monitoring Instrument

Test low bandwidth, disconnection during submission, shared-device reset, inaccessible input method, language switching, provider loss, repair replacement and complete supplier export. Record scenario, observation window, device/configuration, expected/observed outcome, evidence, limitation, tester, reviewer and retest.

Report successful valid service probes over all scheduled probes as an observed ratio, alongside missing probes and the agreed schedule. Unknown probes are not successful or known failures; the ratio is incomplete when observations are missing. A zero denominator is not calculable. Device uptime is not participant access, and national internet-use statistics are not site measurements. Actual service targets and operational results require accepted source records.