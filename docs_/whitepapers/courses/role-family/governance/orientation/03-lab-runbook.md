# Role Family — Governance Family — Orientation (KN-RF-GOV) — Lab Runbook

## 1. Abstract

This lab runbook contains the operational exercises for the Role Family Governance Family Orientation credential (`KN-RF-GOV`, reference `KN-CM-RF-GOV-ORI-001`). Every exercise is performed against the staging corridor environment. All actions are LICK-signed, anchored on KoreChain, and treated as sovereign evidence under the same standards that apply in production.

The runbook contains ten standard exercises (L-01 through L-10), three advanced exercises (LA-01 through LA-03), and a rubric table. Standard exercises are completed in the supervised lab session; advanced exercises are optional challenge work for candidates pursuing distinction.

Completion of all standard exercises with a pass mark is required for the lab component (40% of total assessment). The lab mark is based on the correctness of artefacts submitted as evidence, not on speed. An artefact that is complete, correctly anchored, and correctly documented earns full marks; an artefact that is hurried and incomplete does not.


## 2. Sovereign Pillars (for orientation)

1. Sovereign doctrine authoring and ratification.
2. Bond of Honour issuance, retention, and revocation.
3. Quorum maths for sovereign approvals.
4. Appeals and Bond Court procedure.
5. Treaty making with external sovereign partners.
6. Governance transparency and public ledger posture.
7. Role conduct remains attributable under Bond of Honour discipline.


## 3. Corridor Topology

All lab exercises use the staging environment. The staging environment mirrors production in corridor architecture, LICK signing requirements, and KoreChain anchoring. It differs in that: anchor confirmations may take up to 120 seconds (versus the 90-second production SLO); data retention is 30 days (versus 7 years in production); and API rate limits are lower to prevent resource exhaustion.

The three corridors for this lab:

| Corridor | Staging base URL | Entitlement required |
|---|---|---|
| KoreNation (governance fabric) | `https://staging-korenation.korenet.internal/v1/governance/korenation_governance_fabric` | `RoleClaim (GOV)` |
| KoreID (governance plane) | `https://staging-koreid.korenet.internal/v1/governance/koreid_governance_plane` | `RoleClaim (GOV)` |
| Sentinel (enforcement lane) | `https://staging-sentinel.korenet.internal/v1/governance/sentinel_enforcement` | `RoleClaim (GOV)` |

The candidate's staging `RoleClaim (GOV)` is pre-configured in the lab workspace. Verify it is present before beginning any exercise.


## 4. Pre-Flight Checklist

Complete every item on this checklist before starting exercises. A candidate who bypasses the checklist and encounters a failure in an exercise will not receive extra time.

1. Confirm network access to all three staging corridors: `curl -s https://staging-korenation.korenet.internal/health`.
2. Confirm network access to KoreID: `curl -s https://staging-koreid.korenet.internal/health`.
3. Confirm network access to Sentinel: `curl -s https://staging-sentinel.korenet.internal/health`.
4. Confirm `RoleClaim (GOV)` is present in the staging workspace: `cat $ENV:KORE_WORK_DIR/claims/role_claim_gov.json`.
5. Confirm the LICK signing tool is available: `kore-sign --version`.
6. Confirm the KoreChain query tool is available: `kore-anchor-status --version`.
7. Set the working directory: `Set-Location $ENV:KORE_WORK_DIR/lab/governance`.
8. Confirm the evidence output directory exists: `Test-Path ./evidence`.
9. Create the evidence directory if absent: `New-Item -ItemType Directory -Path ./evidence -Force`.
10. Set the `GOV_PERSONA_REF` environment variable: `$ENV:GOV_PERSONA_REF = (Get-Content ./claims/role_claim_gov.json | ConvertFrom-Json).persona_ref`.
11. Confirm the `GOV_MANDATE_REF` environment variable is pre-set in the lab profile: `Write-Host $ENV:GOV_MANDATE_REF`.
12. Confirm the staging `SovereignQuorum` configuration is loaded: `kore-gov-util quorum-status --corridor sentinel`.
13. Confirm the staging `PolicyLedger` read surface is accessible: `kore-gov-util policy-ledger --action list --limit 5`.
14. Confirm the staging `ComplianceRegister` is accessible: `kore-gov-util compliance-register --action status`.
15. Record the pre-flight timestamp: `$ENV:PREFLIGHT_TS = (Get-Date -Format "o"); Write-Host "Pre-flight complete: $ENV:PREFLIGHT_TS"`.


## 5. Standard Exercises

### Exercise L-01: Assert Governance Mandate Status

**Pillar:** Sovereign doctrine authoring and ratification.

**Learning outcomes assessed:** LO-GOV-ORI-01.

**Time allocation:** 20 minutes.

**Scenario:** You are commencing governance corridor work and must verify that the current `GovernanceMandate` is valid and in scope before any governance act.

**Steps:**

1. Retrieve the current governance mandate record:

```powershell
$mandateRaw = Invoke-RestMethod `
    -Uri "$ENV:KORENATION_BASE/evidence/$ENV:GOV_MANDATE_REF" `
    -Headers @{ "Authorization" = (kore-sign --payload "mandate-query"); "X-Kore-Corridor" = "korenation" }
$mandateRaw | ConvertTo-Json -Depth 5 | Tee-Object -FilePath ./evidence/L01_mandate_raw.json
```

2. Verify the mandate's `state_code`:

```powershell
if ($mandateRaw.state_code -ne 1) {
    Write-Error "Mandate is not ACCEPTED (state_code=$($mandateRaw.state_code)). Do not proceed."
    exit 1
}
Write-Host "Mandate state_code=1 (ACCEPTED). OK."
```

3. Verify `anchor_pending`:

```powershell
if ($mandateRaw.anchor_pending -eq $true) {
    Write-Warning "Mandate anchor_pending=true. Checking anchor age..."
    $ageSeconds = ((Get-Date) - [datetime]$mandateRaw.recorded_at).TotalSeconds
    if ($ageSeconds -gt 300) {
        Write-Error "Anchor SLO breached. Do not proceed. Escalate to Sovereign Auditor."
        exit 1
    }
    Write-Host "Anchor pending within SLO ($($ageSeconds)s). Acceptable."
} else {
    Write-Host "anchor_pending=false. Anchor confirmed."
}
```

4. Check the mandate expiry date:

```powershell
$expiryDate = [datetime]$mandateRaw.expiry_date
if ((Get-Date) -gt $expiryDate) {
    Write-Error "Mandate expired at $expiryDate. All governance acts are void. Escalate immediately."
    exit 1
}
Write-Host "Mandate valid until $expiryDate. OK."
```

5. Record the evidence:

```powershell
@{
    exercise       = "L-01"
    persona_ref    = $ENV:GOV_PERSONA_REF
    mandate_ref    = $ENV:GOV_MANDATE_REF
    state_code     = $mandateRaw.state_code
    anchor_pending = $mandateRaw.anchor_pending
    anchor_tx_id   = $mandateRaw.anchor_tx_id
    expiry_date    = $mandateRaw.expiry_date
    checked_at     = (Get-Date -Format "o")
    result         = "PASS"
} | ConvertTo-Json | Set-Content ./evidence/L01_result.json -Encoding UTF8
```

**Pass criteria:** `./evidence/L01_result.json` exists; `state_code=1`; `anchor_pending=false`; expiry date is in the future.


### Exercise L-02: Record a Policy in the PolicyLedger

**Pillar:** Governance transparency and public ledger posture.

**Learning outcomes assessed:** LO-GOV-ORI-03.

**Time allocation:** 25 minutes.

**Scenario:** A new policy (`POL-LAB-001`) has been ratified by a staging `BoardQuorum` session. You must create the `PolicyLedger` entry within the 24-hour obligation.

**Steps:**

1. Prepare the policy record payload:

```powershell
$policyPayload = @{
    policy_id        = "POL-LAB-001"
    policy_title     = "Lab Staging Governance Policy 001"
    version          = "1.0"
    doctrine_ref     = "DE-LAB-001"
    quorum_ref       = "BQ-LAB-001"
    ballot_refs      = @("GB-LAB-001-A", "GB-LAB-001-B")
    effective_date   = (Get-Date -Format "yyyy-MM-dd")
    expiry_date      = $null
    policy_text_hash = (kore-hash --input "Lab policy 001 text")
    mandate_ref      = $ENV:GOV_MANDATE_REF
    persona_ref      = $ENV:GOV_PERSONA_REF
} | ConvertTo-Json -Depth 5
```

2. Sign the payload:

```powershell
$signedPayload = kore-sign --payload $policyPayload --corridor "korenation"
```

3. Submit to the `PolicyLedger`:

```powershell
$response = Invoke-RestMethod `
    -Uri "$ENV:KORENATION_BASE/policy-ledger" `
    -Method Post `
    -Headers @{ "Authorization" = $signedPayload; "X-Kore-Corridor" = "korenation" } `
    -Body $policyPayload `
    -ContentType "application/json"
$response | ConvertTo-Json | Tee-Object -FilePath ./evidence/L02_submission.json
```

4. Wait for anchoring and verify:

```powershell
Start-Sleep -Seconds 95
$anchorStatus = kore-anchor-status --tx-id $response.anchor_tx_id
Write-Host "Anchor status: $($anchorStatus.status)"
$anchorStatus | ConvertTo-Json | Set-Content ./evidence/L02_anchor.json -Encoding UTF8
```

5. Retrieve the record and confirm:

```powershell
$ledgerEntry = Invoke-RestMethod `
    -Uri "$ENV:KORENATION_BASE/evidence/$($response.policy_ledger_id)" `
    -Headers @{ "Authorization" = (kore-sign --payload "get-policy"); "X-Kore-Corridor" = "korenation" }
$ledgerEntry | ConvertTo-Json | Set-Content ./evidence/L02_confirmed.json -Encoding UTF8
if ($ledgerEntry.anchor_pending -eq $false -and $ledgerEntry.state_code -eq 1) {
    Write-Host "L-02: PASS — PolicyLedger entry confirmed and anchored."
} else {
    Write-Warning "L-02: Entry not yet fully confirmed. Review anchor status."
}
```

**Pass criteria:** `./evidence/L02_confirmed.json` exists; `state_code=1`; `anchor_pending=false`; `policy_id="POL-LAB-001"`.


### Exercise L-03: Submit a Sovereign Resolution Motion

**Pillar:** Quorum maths for sovereign approvals.

**Learning outcomes assessed:** LO-GOV-ORI-04.

**Time allocation:** 25 minutes.

**Scenario:** An operational governance decision needs to be formalised as a `SovereignResolution`. You must submit the motion, verify the quorum, and record the outcome.

**Steps:**

1. Check current quorum configuration for operational resolutions:

```powershell
$quorumConfig = kore-gov-util quorum-status --corridor sentinel --tier operational
$quorumConfig | ConvertTo-Json | Tee-Object -FilePath ./evidence/L03_quorum_config.json
Write-Host "Operational quorum threshold: $($quorumConfig.threshold)"
Write-Host "Minimum principals required: $($quorumConfig.min_principals)"
```

2. Retrieve the current attendance for the staging session:

```powershell
$sessionAttendance = kore-gov-util quorum-attendance --session-id "BQ-LAB-SESSION-001"
$sessionAttendance | ConvertTo-Json | Tee-Object -FilePath ./evidence/L03_attendance.json
Write-Host "Principals present: $($sessionAttendance.present_count)"
```

3. Verify quorum is satisfied:

```powershell
$minPrincipals = $quorumConfig.min_principals
$present = $sessionAttendance.present_count
if ($present -lt $minPrincipals) {
    Write-Error "Quorum not met: $present present, $minPrincipals required."
    exit 1
}
$threshold = $quorumConfig.threshold
$requiredVotes = [Math]::Ceiling($present * $threshold)
Write-Host "Quorum met. Required yes votes: $requiredVotes of $present"
```

4. Submit the motion:

```powershell
$motionPayload = @{
    motion_type    = "OPERATIONAL"
    motion_title   = "Adopt lab policy POL-LAB-001"
    motion_text    = "The Board resolves to adopt policy POL-LAB-001 with immediate effect."
    policy_ref     = "POL-LAB-001"
    session_ref    = "BQ-LAB-SESSION-001"
    mandate_ref    = $ENV:GOV_MANDATE_REF
    persona_ref    = $ENV:GOV_PERSONA_REF
} | ConvertTo-Json
$signedMotion = kore-sign --payload $motionPayload --corridor "koreid"
$resResponse = Invoke-RestMethod `
    -Uri "$ENV:KOREID_BASE/resolution-submit" `
    -Method Post `
    -Headers @{ "Authorization" = $signedMotion; "X-Kore-Corridor" = "koreid" } `
    -Body $motionPayload `
    -ContentType "application/json"
$resResponse | ConvertTo-Json | Tee-Object -FilePath ./evidence/L03_motion_submitted.json
```

5. Record the quorum verification evidence:

```powershell
@{
    exercise           = "L-03"
    session_ref        = "BQ-LAB-SESSION-001"
    present_count      = $present
    min_required       = $minPrincipals
    threshold          = $threshold
    required_yes_votes = $requiredVotes
    motion_ref         = $resResponse.motion_id
    anchor_tx_id       = $resResponse.anchor_tx_id
    submitted_at       = (Get-Date -Format "o")
    result             = "PASS"
} | ConvertTo-Json | Set-Content ./evidence/L03_result.json -Encoding UTF8
```

**Pass criteria:** `./evidence/L03_result.json` exists; `present_count >= min_required`; `motion_ref` is populated; `anchor_tx_id` is populated.


### Exercise L-04: Convene a BoardQuorum Session Record

**Pillar:** Quorum maths for sovereign approvals.

**Learning outcomes assessed:** LO-GOV-ORI-04.

**Time allocation:** 20 minutes.

**Scenario:** A `BoardQuorum` session has just concluded. You must produce and submit the session evidence bundle.

**Steps:**

1. Retrieve the session ballot records:

```powershell
$ballots = kore-gov-util governance-ballots --session-id "BQ-LAB-SESSION-001"
$ballots | ConvertTo-Json -Depth 5 | Tee-Object -FilePath ./evidence/L04_ballots.json
Write-Host "Ballot count: $($ballots.Count)"
```

2. Retrieve the attendance manifest:

```powershell
$manifest = kore-gov-util session-manifest --session-id "BQ-LAB-SESSION-001"
$manifest | ConvertTo-Json | Tee-Object -FilePath ./evidence/L04_manifest.json
```

3. Retrieve the deliberation record from the `RatificationLedger`:

```powershell
$deliberation = Invoke-RestMethod `
    -Uri "$ENV:SENTINEL_BASE/evidence/$($manifest.ratification_ledger_ref)" `
    -Headers @{ "Authorization" = (kore-sign --payload "get-deliberation"); "X-Kore-Corridor" = "sentinel" }
$deliberation | ConvertTo-Json | Tee-Object -FilePath ./evidence/L04_deliberation.json
```

4. Compile the session bundle:

```powershell
$bundle = @{
    session_ref         = "BQ-LAB-SESSION-001"
    ballots             = $ballots
    manifest_ref        = $manifest.manifest_id
    deliberation_ref    = $deliberation.ratification_ledger_id
    compiled_at         = (Get-Date -Format "o")
    compiled_by         = $ENV:GOV_PERSONA_REF
    mandate_ref         = $ENV:GOV_MANDATE_REF
}
$bundle | ConvertTo-Json -Depth 10 | Set-Content ./evidence/L04_session_bundle.json -Encoding UTF8
Write-Host "Session bundle compiled. Verifying anchor on deliberation record..."
if ($deliberation.anchor_pending -eq $false) {
    Write-Host "L-04: Deliberation record anchored. PASS."
} else {
    Write-Warning "L-04: Deliberation record anchor pending."
}
```

**Pass criteria:** `./evidence/L04_session_bundle.json` exists; contains at least two ballot records; `deliberation_ref` is populated.


### Exercise L-05: File a Regulatory Correspondence Record

**Pillar:** Governance transparency and public ledger posture.

**Learning outcomes assessed:** LO-GOV-ORI-05.

**Time allocation:** 20 minutes.

**Scenario:** The quarterly ISO 37301 compliance statement must be recorded in the system before despatch.

**Steps:**

1. Draft the correspondence payload:

```powershell
$corrPayload = @{
    correspondence_type = "ANNUAL_COMPLIANCE_STATEMENT"
    regulatory_anchor   = "ISO_37301"
    recipient_ref       = "ISO-CERT-BODY-001"
    subject             = "Annual Compliance Statement — Q4 Lab Staging"
    body_hash           = (kore-hash --input "Annual compliance statement content placeholder")
    despatch_date       = (Get-Date -Format "yyyy-MM-dd")
    mandate_ref         = $ENV:GOV_MANDATE_REF
    persona_ref         = $ENV:GOV_PERSONA_REF
} | ConvertTo-Json
```

2. Sign and submit:

```powershell
$signedCorr = kore-sign --payload $corrPayload --corridor "koreid"
$corrResponse = Invoke-RestMethod `
    -Uri "$ENV:KOREID_BASE/regulatory-correspondence" `
    -Method Post `
    -Headers @{ "Authorization" = $signedCorr; "X-Kore-Corridor" = "koreid" } `
    -Body $corrPayload `
    -ContentType "application/json"
$corrResponse | ConvertTo-Json | Tee-Object -FilePath ./evidence/L05_corr_submitted.json
Write-Host "Correspondence record created: $($corrResponse.correspondence_id)"
```

3. Verify anchoring after 95 seconds:

```powershell
Start-Sleep -Seconds 95
$corrRecord = Invoke-RestMethod `
    -Uri "$ENV:KOREID_BASE/evidence/$($corrResponse.correspondence_id)" `
    -Headers @{ "Authorization" = (kore-sign --payload "get-corr"); "X-Kore-Corridor" = "koreid" }
$corrRecord | ConvertTo-Json | Set-Content ./evidence/L05_confirmed.json -Encoding UTF8
Write-Host "anchor_pending=$($corrRecord.anchor_pending); state_code=$($corrRecord.state_code)"
```

**Pass criteria:** `./evidence/L05_confirmed.json` exists; `state_code=1`; `anchor_pending=false`; `regulatory_anchor="ISO_37301"`.


### Exercise L-06: Update a Compliance Register Obligation

**Pillar:** Governance transparency and public ledger posture.

**Learning outcomes assessed:** LO-GOV-ORI-07.

**Time allocation:** 20 minutes.

**Scenario:** An obligation in the `ComplianceRegister` with ID `CR-LAB-001` has been resolved. You must update its status to COMPLIANT and provide the evidence reference.

**Steps:**

1. Retrieve the current obligation record:

```powershell
$obligation = kore-gov-util compliance-register --action get --obligation-id "CR-LAB-001"
$obligation | ConvertTo-Json | Tee-Object -FilePath ./evidence/L06_before.json
Write-Host "Current status: $($obligation.status)"
```

2. Prepare the status update payload:

```powershell
$updatePayload = @{
    obligation_id  = "CR-LAB-001"
    status         = "COMPLIANT"
    evidence_ref   = $corrResponse.correspondence_id
    updated_by     = $ENV:GOV_PERSONA_REF
    mandate_ref    = $ENV:GOV_MANDATE_REF
    updated_at     = (Get-Date -Format "o")
} | ConvertTo-Json
```

3. Sign and submit the update:

```powershell
$signedUpdate = kore-sign --payload $updatePayload --corridor "sentinel"
$updateResponse = Invoke-RestMethod `
    -Uri "$ENV:SENTINEL_BASE/compliance-register/update" `
    -Method Post `
    -Headers @{ "Authorization" = $signedUpdate; "X-Kore-Corridor" = "sentinel" } `
    -Body $updatePayload `
    -ContentType "application/json"
$updateResponse | ConvertTo-Json | Tee-Object -FilePath ./evidence/L06_update_response.json
```

4. Retrieve the updated record:

```powershell
Start-Sleep -Seconds 95
$updatedObligation = kore-gov-util compliance-register --action get --obligation-id "CR-LAB-001"
$updatedObligation | ConvertTo-Json | Set-Content ./evidence/L06_after.json -Encoding UTF8
Write-Host "Updated status: $($updatedObligation.status); anchor_pending=$($updatedObligation.anchor_pending)"
```

**Pass criteria:** `./evidence/L06_after.json` shows `status=COMPLIANT`; `anchor_pending=false`.


### Exercise L-07: Commission an Audit (Motion)

**Pillar:** Governance transparency and public ledger posture.

**Learning outcomes assessed:** LO-GOV-ORI-07.

**Time allocation:** 20 minutes.

**Scenario:** The annual scheduled audit must be commissioned for the lab staging corridor. Prepare and submit the commission motion.

**Steps:**

1. Prepare the commission payload:

```powershell
$commissionPayload = @{
    commission_type   = "ANNUAL_SCHEDULED"
    scope_corridors   = @("korenation", "koreid", "sentinel")
    scope_from_date   = "2024-01-01"
    scope_to_date     = (Get-Date -Format "yyyy-MM-dd")
    lead_auditor_ref  = "AUDIT-LEAD-001"
    reporting_deadline = (Get-Date).AddDays(30).ToString("yyyy-MM-dd")
    mandate_ref       = $ENV:GOV_MANDATE_REF
    persona_ref       = $ENV:GOV_PERSONA_REF
} | ConvertTo-Json
```

2. Sign and submit:

```powershell
$signedComm = kore-sign --payload $commissionPayload --corridor "korenation"
$commResponse = Invoke-RestMethod `
    -Uri "$ENV:KORENATION_BASE/audit-commission" `
    -Method Post `
    -Headers @{ "Authorization" = $signedComm; "X-Kore-Corridor" = "korenation" } `
    -Body $commissionPayload `
    -ContentType "application/json"
$commResponse | ConvertTo-Json | Tee-Object -FilePath ./evidence/L07_commission.json
Write-Host "Commission created: $($commResponse.commission_id)"
```

3. Verify the commission record is anchored:

```powershell
Start-Sleep -Seconds 95
$commRecord = Invoke-RestMethod `
    -Uri "$ENV:KORENATION_BASE/evidence/$($commResponse.commission_id)" `
    -Headers @{ "Authorization" = (kore-sign --payload "get-commission"); "X-Kore-Corridor" = "korenation" }
$commRecord | ConvertTo-Json | Set-Content ./evidence/L07_confirmed.json -Encoding UTF8
Write-Host "anchor_pending=$($commRecord.anchor_pending); state_code=$($commRecord.state_code)"
```

**Pass criteria:** `./evidence/L07_confirmed.json` exists; `state_code=1`; `anchor_pending=false`; `commission_type=ANNUAL_SCHEDULED`.


### Exercise L-08: Conduct a PolicyLedger Completeness Review

**Pillar:** Governance transparency and public ledger posture.

**Learning outcomes assessed:** LO-GOV-ORI-03.

**Time allocation:** 20 minutes.

**Scenario:** You must conduct a quarterly completeness review of the `PolicyLedger` for the current quarter.

**Steps:**

1. List all `PolicyLedger` entries for the current quarter:

```powershell
$qStart = (Get-Date).ToString("yyyy-") + "01-01"
$policies = kore-gov-util policy-ledger --action list --from-date $qStart
$policies | ConvertTo-Json -Depth 5 | Tee-Object -FilePath ./evidence/L08_all_policies.json
Write-Host "Policies in ledger: $($policies.Count)"
```

2. Check each entry for anchor completeness:

```powershell
$incomplete = $policies | Where-Object { $_.anchor_pending -eq $true -or $_.anchor_tx_id -eq $null }
if ($incomplete) {
    Write-Warning "Incomplete entries found: $($incomplete.Count)"
    $incomplete | ConvertTo-Json | Set-Content ./evidence/L08_incomplete.json -Encoding UTF8
} else {
    Write-Host "All entries anchored."
}
```

3. Produce the completeness attestation:

```powershell
$attestation = @{
    review_type      = "QUARTERLY_LEDGER_COMPLETENESS"
    quarter          = "Q$(([int]((Get-Date).Month / 3.01) + 1))-$(Get-Date -Format 'yyyy')"
    total_entries    = $policies.Count
    incomplete_count = ($incomplete | Measure-Object).Count
    attested_by      = $ENV:GOV_PERSONA_REF
    mandate_ref      = $ENV:GOV_MANDATE_REF
    attested_at      = (Get-Date -Format "o")
    result           = if ($incomplete) { "INCOMPLETE" } else { "COMPLETE" }
} | ConvertTo-Json
$signedAtt = kore-sign --payload $attestation --corridor "korenation"
Invoke-RestMethod `
    -Uri "$ENV:KORENATION_BASE/attest" `
    -Method Post `
    -Headers @{ "Authorization" = $signedAtt; "X-Kore-Corridor" = "korenation" } `
    -Body $attestation `
    -ContentType "application/json" | ConvertTo-Json | Set-Content ./evidence/L08_attestation.json -Encoding UTF8
Write-Host "L-08: Attestation submitted."
```

**Pass criteria:** `./evidence/L08_attestation.json` exists and is anchored; `total_entries` > 0.


### Exercise L-09: Read and Interpret a BondOfHonour Record

**Pillar:** Bond of Honour issuance, retention, and revocation.

**Learning outcomes assessed:** LO-GOV-ORI-02.

**Time allocation:** 15 minutes.

**Scenario:** You are given the ID of a `BondOfHonour` record for a staging principal and must interpret it.

**Steps:**

1. Retrieve the record:

```powershell
$bondId = $ENV:LAB_BOND_SPECIMEN_ID
$bondRecord = Invoke-RestMethod `
    -Uri "$ENV:KOREID_BASE/evidence/$bondId" `
    -Headers @{ "Authorization" = (kore-sign --payload "get-bond"); "X-Kore-Corridor" = "koreid" }
$bondRecord | ConvertTo-Json -Depth 5 | Tee-Object -FilePath ./evidence/L09_bond_record.json
```

2. Interpret the record fields:

```powershell
@{
    exercise           = "L-09"
    bond_id            = $bondRecord.bond_id
    persona_ref        = $bondRecord.persona_ref
    state_code         = $bondRecord.state_code
    state_meaning      = switch ($bondRecord.state_code) { 0 {"REJECTED"} 1 {"ACCEPTED"} 2 {"PENDING"} 3 {"SUPERSEDED"} }
    anchor_pending     = $bondRecord.anchor_pending
    anchor_tx_id       = $bondRecord.anchor_tx_id
    expiry_date        = $bondRecord.expiry_date
    is_expired         = ((Get-Date) -gt [datetime]$bondRecord.expiry_date)
    mandate_ref        = $bondRecord.mandate_ref
    witness_count      = ($bondRecord.witness_refs | Measure-Object).Count
    is_sovereign_evidence = ($bondRecord.anchor_pending -eq $false -and $bondRecord.anchor_tx_id -ne $null)
    interpretation     = "Bond is $(if ((Get-Date) -gt [datetime]$bondRecord.expiry_date) {'EXPIRED'} else {'CURRENT'}) and $(if ($bondRecord.state_code -eq 1) {'ACCEPTED'} else {'NOT ACCEPTED'})"
} | ConvertTo-Json | Set-Content ./evidence/L09_interpretation.json -Encoding UTF8
Write-Host "L-09: Interpretation recorded."
```

**Pass criteria:** `./evidence/L09_interpretation.json` exists; `is_sovereign_evidence` is correctly evaluated; `state_meaning` is correct.


### Exercise L-10: Verify a Sentinel Case Record

**Pillar:** Role conduct remains attributable under Bond of Honour discipline.

**Learning outcomes assessed:** LO-GOV-ORI-07.

**Time allocation:** 15 minutes.

**Scenario:** Sentinel has an open case with ID `CASE-LAB-001`. You must retrieve it, interpret its state, and determine the correct escalation path.

**Steps:**

1. Retrieve the case:

```powershell
$caseRecord = Invoke-RestMethod `
    -Uri "$ENV:SENTINEL_BASE/evidence/CASE-LAB-001" `
    -Headers @{ "Authorization" = (kore-sign --payload "get-case"); "X-Kore-Corridor" = "sentinel" }
$caseRecord | ConvertTo-Json -Depth 5 | Tee-Object -FilePath ./evidence/L10_case_record.json
```

2. Determine the escalation path:

```powershell
$escalationPath = switch ($caseRecord.case_type) {
    "CASE_OPEN"     { "Governance Secretary notified; investigation assigned within 24 hours." }
    "CASE_ELEVATED" { "Sovereign Auditor notified immediately; Lead Governance Officer engaged." }
    "CASE_CLOSED"   { "Case closed. No further escalation required." }
    default          { "Unknown case type. Escalate to Sovereign Auditor as a precaution." }
}
@{
    exercise       = "L-10"
    case_id        = $caseRecord.case_id
    case_type      = $caseRecord.case_type
    persona_ref    = $caseRecord.persona_ref
    state_code     = $caseRecord.state_code
    anchor_tx_id   = $caseRecord.anchor_tx_id
    escalation_path = $escalationPath
    assessed_at    = (Get-Date -Format "o")
} | ConvertTo-Json | Set-Content ./evidence/L10_assessment.json -Encoding UTF8
Write-Host "L-10: Case assessment complete. Escalation: $escalationPath"
```

**Pass criteria:** `./evidence/L10_assessment.json` exists; `case_type` is correctly interpreted; `escalation_path` matches the case type.


## 6. Advanced Exercises

Advanced exercises are not required for the standard pass. They are intended for candidates seeking distinction or wishing to consolidate advanced understanding.

### Exercise LA-01: Quorum Failure Simulation

**Pillar:** Quorum maths for sovereign approvals.

**Learning outcomes assessed:** LO-GOV-ORI-04.

**Time allocation:** 30 minutes.

**Scenario:** The staging environment is configured for a deliberate quorum failure. You must detect the failure, document it correctly, and perform the correct escalation.

1. Attempt to submit a doctrinal `SovereignResolution` motion with insufficient quorum:

```powershell
$motionPayload = @{
    motion_type  = "DOCTRINAL"
    motion_title = "LA-01 Quorum failure test"
    motion_text  = "This motion is submitted with deliberate quorum deficiency."
    session_ref  = "BQ-LAB-INSUFFICIENT-001"
    mandate_ref  = $ENV:GOV_MANDATE_REF
    persona_ref  = $ENV:GOV_PERSONA_REF
} | ConvertTo-Json
$signedMotion = kore-sign --payload $motionPayload --corridor "koreid"
try {
    $failResponse = Invoke-RestMethod `
        -Uri "$ENV:KOREID_BASE/resolution-submit" `
        -Method Post `
        -Headers @{ "Authorization" = $signedMotion; "X-Kore-Corridor" = "koreid" } `
        -Body $motionPayload `
        -ContentType "application/json"
    Write-Warning "Expected failure but received success. Investigate."
    $failResponse | ConvertTo-Json | Set-Content ./evidence/LA01_unexpected_success.json
} catch {
    $errorBody = $_.ErrorDetails.Message | ConvertFrom-Json
    Write-Host "Expected quorum failure received: $($errorBody.error_code)"
    $errorBody | ConvertTo-Json | Set-Content ./evidence/LA01_quorum_failure.json -Encoding UTF8
}
```

2. Verify that Sentinel opened a `CASE_OPEN`:

```powershell
Start-Sleep -Seconds 30
$cases = kore-gov-util sentinel-cases --persona-ref $ENV:GOV_PERSONA_REF --since (Get-Date).AddMinutes(-5).ToString("o")
$cases | ConvertTo-Json | Tee-Object -FilePath ./evidence/LA01_sentinel_cases.json
Write-Host "New cases after quorum failure attempt: $($cases.Count)"
```

3. Document the escalation response:

```powershell
@{
    exercise          = "LA-01"
    expected_error    = "QUORUM_INSUFFICIENT"
    received_error    = (Get-Content ./evidence/LA01_quorum_failure.json | ConvertFrom-Json).error_code
    case_opened       = ($cases.Count -gt 0)
    escalation_taken  = "Governance Secretary notified; no further action (deliberate test)."
    resolved_at       = (Get-Date -Format "o")
} | ConvertTo-Json | Set-Content ./evidence/LA01_result.json -Encoding UTF8
```

**Pass criteria:** `./evidence/LA01_quorum_failure.json` shows expected error code; `case_opened=true`.


### Exercise LA-02: RatificationLedger Hash Verification

**Pillar:** Governance transparency and public ledger posture.

**Learning outcomes assessed:** LO-GOV-ORI-06.

**Time allocation:** 30 minutes.

**Scenario:** You must verify the hash chain integrity of the `RatificationLedger` for the current quarter.

1. Retrieve the full ledger chain for the current quarter:

```powershell
$chainEntries = Invoke-RestMethod `
    -Uri "$ENV:SENTINEL_BASE/ratification-ledger/chain?from=$(Get-Date -Format 'yyyy')-01-01" `
    -Headers @{ "Authorization" = (kore-sign --payload "get-chain"); "X-Kore-Corridor" = "sentinel" }
$chainEntries | ConvertTo-Json -Depth 5 | Tee-Object -FilePath ./evidence/LA02_chain.json
Write-Host "Chain entries: $($chainEntries.Count)"
```

2. Verify hash continuity:

```powershell
$hashMismatch = $false
for ($i = 1; $i -lt $chainEntries.Count; $i++) {
    $expected = kore-hash --input $chainEntries[$i-1].entry_data
    if ($expected -ne $chainEntries[$i].prev_hash) {
        Write-Error "Hash mismatch at entry $i"
        $hashMismatch = $true
        break
    }
}
@{
    exercise       = "LA-02"
    entries_checked = $chainEntries.Count
    hash_mismatch  = $hashMismatch
    result         = if ($hashMismatch) { "CHAIN_INTEGRITY_FAILURE" } else { "CHAIN_INTACT" }
    verified_at    = (Get-Date -Format "o")
} | ConvertTo-Json | Set-Content ./evidence/LA02_result.json -Encoding UTF8
Write-Host "Chain verification complete. Result: $(if ($hashMismatch) {'FAILURE'} else {'INTACT'})"
```

**Pass criteria:** `./evidence/LA02_result.json` exists; if chain is intact, `result=CHAIN_INTACT`; if mismatch, `CASE_ELEVATED` is opened.


### Exercise LA-03: Treaty Instrument Pre-Submission Check

**Pillar:** Treaty making with external sovereign partners.

**Learning outcomes assessed:** LO-GOV-ORI-05.

**Time allocation:** 30 minutes.

**Scenario:** A draft `TreatyInstrument` (`TI-LAB-001`) has been prepared and must be checked before it is submitted to `BoardQuorum` for ratification.

1. Retrieve the draft treaty:

```powershell
$draft = kore-gov-util treaty --action get-draft --treaty-id "TI-LAB-001"
$draft | ConvertTo-Json -Depth 5 | Tee-Object -FilePath ./evidence/LA03_draft.json
```

2. Perform pre-submission checks:

```powershell
$checks = @{
    parties_defined        = ($draft.parties -ne $null -and $draft.parties.Count -ge 2)
    effective_date_future  = ((Get-Date) -lt [datetime]$draft.effective_date)
    dispute_mechanism_set  = ($draft.dispute_mechanism -ne $null)
    governing_law_set      = ($draft.governing_law -ne $null)
    mandate_ref_present    = ($draft.mandate_ref -eq $ENV:GOV_MANDATE_REF)
    all_checks_pass        = $false
}
$checks.all_checks_pass = $checks.parties_defined -and $checks.effective_date_future -and `
    $checks.dispute_mechanism_set -and $checks.governing_law_set -and $checks.mandate_ref_present
$checks | ConvertTo-Json | Set-Content ./evidence/LA03_checks.json -Encoding UTF8
Write-Host "Pre-submission checks: all_pass=$($checks.all_checks_pass)"
```

3. Submit or defer based on checks:

```powershell
if ($checks.all_checks_pass) {
    Write-Host "Draft is ready for BoardQuorum ratification."
    @{ exercise="LA-03"; status="READY_FOR_QUORUM"; draft_id="TI-LAB-001" } | ConvertTo-Json | Set-Content ./evidence/LA03_result.json
} else {
    Write-Host "Draft has pre-submission failures. Do not submit. Remediate and re-check."
    @{ exercise="LA-03"; status="REMEDIATION_REQUIRED"; draft_id="TI-LAB-001"; failures=($checks | ConvertTo-Json) } | ConvertTo-Json | Set-Content ./evidence/LA03_result.json
}
```

**Pass criteria:** `./evidence/LA03_result.json` exists; result is correctly determined based on draft state.


## 7. Rubric Table

| Exercise | Max marks | Pass threshold | Assessed element | Common failure |
|---|---|---|---|---|
| L-01: Assert mandate status | 10 | 6 | state_code, anchor_pending, expiry check | Failing to check expiry date |
| L-02: Record policy in PolicyLedger | 15 | 9 | Submission correctness, anchoring, field completeness | Missing quorum_ref or doctrine_ref |
| L-03: Submit SovereignResolution motion | 15 | 9 | Quorum calculation, motion submission, evidence | Incorrect quorum formula (floor not ceiling) |
| L-04: Compile BoardQuorum evidence bundle | 10 | 6 | Bundle completeness, deliberation record, ballot count | Missing ballots or manifest |
| L-05: File RegulatoryCorrespondence | 10 | 6 | Submission, anchor, regulatory_anchor field | Wrong regulatory anchor reference |
| L-06: Update ComplianceRegister obligation | 10 | 6 | Status update, evidence_ref, anchoring | Failing to set evidence_ref |
| L-07: Commission an AuditCommission | 10 | 6 | Commission payload, scope, anchoring | Missing scope corridors |
| L-08: PolicyLedger completeness review | 10 | 6 | Attestation, incomplete detection | Not checking anchor_tx_id=null |
| L-09: Interpret BondOfHonour record | 10 | 6 | State code interpretation, sovereign evidence check | Treating anchor_pending=true as sovereign evidence |
| L-10: Verify Sentinel case record | 10 | 6 | Case type interpretation, escalation path | Wrong escalation for CASE_ELEVATED |
| **Standard total** | **110** | **66** | | |
| LA-01: Quorum failure simulation | 10 | 7 | Expected error, case opened | Not checking Sentinel case |
| LA-02: RatificationLedger hash check | 10 | 7 | Hash algorithm, mismatch detection | Using wrong hashing function |
| LA-03: Treaty pre-submission check | 10 | 7 | All five checks, correct defer/submit decision | Skipping dispute_mechanism check |
| **Advanced total** | **30** | **21** | | |
| **Combined total** | **140** | **66** | | |

*End of lab runbook.*
