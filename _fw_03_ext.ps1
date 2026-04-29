$targetPath = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\architect\03-lab-runbook.md"
$extension = @'

---

## 14. Lab Environment Troubleshooting

### 14.1 Common command failures and remediation

| Error | Probable cause | Remediation |
|---|---|---|
| `ERR_LICK_SIGNATURE_INVALID` | Sandbox LICK key has expired or is malformed | Re-provision LICK key via programme administrator |
| `ERR_CORRIDOR_NOT_FOUND` | `$CORRIDOR_REF` is set to the wrong value | Verify with `korecli mesh-transport list-corridors --env sandbox` |
| `ERR_ANCHOR_TIMEOUT` | Sandbox KoreChain is under maintenance | Wait 5 minutes and retry; escalate to lab administrator after 15 minutes |
| `ERR_NODE_UNREACHABLE` | Sandbox node is temporarily offline | Retry with `--node` flag pointing to an alternate node |
| `ERR_EVIDENCE_NOT_FOUND` | `$EVIDENCE_ID` is incorrect or record not yet persisted | Wait 10 seconds and retry; verify ID from creation response |
| `ERR_ZONE_SIM_CONFLICT` | Another candidate is simulating a zone failure | Wait for the simulation to complete (check with `korecli mesh-transport sandbox status`) |

### 14.2 Validating environment setup before beginning exercises

Before beginning any exercise, validate the environment by running the following health check sequence. All checks must pass before proceeding.

```bash
# 1. Verify corridor connectivity
korecli mesh-transport status \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY

# 2. Verify LICK key validity
korecli auth verify-key \
  --key $SANDBOX_LICK_KEY \
  --env sandbox

# 3. Verify sandbox KoreChain anchor endpoint is healthy
korecli chain health \
  --env sandbox

# 4. Verify MeshForensicsKit is available
korecli mesh-transport korechain-validators forensics status \
  --corridor $CORRIDOR_REF \
  --env sandbox \
  --sign-with $SANDBOX_LICK_KEY
```

If any check fails, do not proceed with exercises. Record the failure and contact the lab administrator.

### 14.3 Evidence record hygiene

Candidates must not create evidence records with spurious content (for example, repeatedly triggering `TransportAttestation` sweeps without a legitimate exercise purpose). Each sandbox corridor has a rate limit of 20 manually triggered sweeps per candidate per day. Exceeding this limit results in the `ERR_ATTESTATION_RATE_LIMIT` error, and the corridor is locked for manual sweeps for 4 hours.

Design note evidence records (created using `korecli mesh-transport evidence create --type design_review`) do not count towards this limit but must contain a meaningful description. Records with descriptions shorter than 20 characters are rejected.

---

## 15. Faculty Notes for Exercise Facilitation

### 15.1 Recommended exercise sequencing

Exercises L-01 through L-10 are designed to build on each other. Faculty should encourage candidates to complete them in order. In particular, L-06 (evidence lifecycle) should be completed before A-01 (multi-zone design) because the timing data from L-06 informs the capacity model required for A-01. Similarly, L-04 (mTLS inspection) should be completed before A-02 (trust anchor rotation) to ensure the candidate has practical familiarity with the certificate chain.

### 15.2 Coaching during lab exercises

Faculty may coach candidates on exercise procedure but must not provide the answer to the written deliverable. In particular, faculty must not: calculate timing values or stage durations for candidates; write ADR fragments on behalf of candidates; or select the design-relevant event for L-10. If a candidate is stuck on a technical issue (for example, a command error), faculty may assist with troubleshooting but must require the candidate to document the troubleshooting process in their deliverable.

### 15.3 Evidence record verification by faculty

Faculty must verify, for each exercise submission, that the `anchor_tx_id` values cited in the deliverable are valid on the sandbox KoreChain. This verification must be performed using:

```bash
korecli chain verify-anchor \
  --anchor-tx-id $REPORTED_ANCHOR_TX_ID \
  --record-hash $REPORTED_RECORD_HASH \
  --env sandbox
```

A submission whose cited `anchor_tx_id` fails verification receives a score of 0 on the Evidence Record Integrity dimension, regardless of the quality of the written analysis.

---

*End of KoreChain-DLT Mesh & Transport Architect Lab Runbook — Extended (`KN-CM-DLT-MT-X-001`).*
'@

Add-Content -Path $targetPath -Value $extension -Encoding UTF8
$lines = (Get-Content $targetPath).Count
Write-Host "03-lab-runbook.md extended to: $lines lines"
