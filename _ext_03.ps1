$f = "C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\architect\03-lab-runbook.md"
$add = @"

---

## Module 8 — Gossip Storm Incident Response (Advanced)

### Lab L-11: Detecting and Isolating a Gossip Storm

**Objective.** Simulate and resolve a gossip storm in the sandbox corridor by identifying amplification sources, applying `IngressThrottle` adjustments, and producing a post-incident evidence bundle.

**Prerequisites.** Successful completion of L-07 (DDoS posture review) and L-08 (telemetry baseline). Candidate must hold the current LICK key for the sandbox corridor.

**Step 1: Establish baseline gossip statistics before the storm.**

```bash
korenet mesh gossip stats --corridor dev-corridor-01 --format json > gossip_pre_storm.json
korenet mesh peer graph snapshot --corridor dev-corridor-01 --output peer_graph_pre.json
```

Capture `peer_count`, `fanout_actual`, `messages_per_second`, and `propagation_depth_max` from the JSON output. Record the baseline `evidence_id` for each command.

**Step 2: Trigger the simulated storm.**

```bash
korenet lab inject gossip-storm --corridor dev-corridor-01 \
  --intensity high --duration 120 --source-count 4
```

Wait 30 seconds, then poll gossip statistics every 10 seconds for 90 seconds:

```bash
for i in 1 2 3 4 5 6 7 8 9; do
  sleep 10
  korenet mesh gossip stats --corridor dev-corridor-01 --format json \
    >> gossip_storm_series.json
done
```

**Step 3: Identify amplification sources.**

```bash
korenet mesh peer list --corridor dev-corridor-01 \
  --sort amplification_rate --descending --limit 10 --format json \
  > amplification_sources.json
```

Identify peers with an `amplification_rate` above 3.0. These are the primary storm contributors. Record their `peer_id` values.

**Step 4: Apply selective IngressThrottle.**

For each identified amplification source, apply throttle level 3:

```bash
korenet mesh ingress throttle --corridor dev-corridor-01 \
  --peer-id <peer_id_1> --level 3 --reason "gossip_storm_mitigation"
```

Record the `throttle_action_id` for each applied throttle. Confirm throttle application:

```bash
korenet mesh ingress list --corridor dev-corridor-01 --throttled-only --format json
```

**Step 5: Verify storm attenuation.**

Wait 60 seconds after throttle application, then capture post-mitigation gossip statistics:

```bash
korenet mesh gossip stats --corridor dev-corridor-01 --format json > gossip_post_mitigation.json
```

Verify that `messages_per_second` has returned to within 20% of the pre-storm baseline. If attenuation is insufficient, increase throttle level to 4 for the top-3 amplification sources and wait a further 60 seconds.

**Step 6: Restore normal throttle levels.**

Once the storm is confirmed resolved, restore throttle levels:

```bash
korenet mesh ingress throttle --corridor dev-corridor-01 \
  --peer-id <peer_id_1> --level 0 --reason "gossip_storm_resolved"
```

Verify restoration for all previously throttled peers.

**Step 7: Produce the post-incident evidence bundle.**

```bash
korenet forensics bundle create \
  --corridor dev-corridor-01 \
  --start-time <storm_injection_timestamp> \
  --end-time <current_timestamp> \
  --include-telemetry \
  --include-peer-events \
  --include-throttle-events \
  --output gossip_storm_bundle.tar.gz
korenet forensics bundle verify --bundle gossip_storm_bundle.tar.gz
```

Confirm the bundle verification passes and record the bundle `anchor_tx_id`.

**Deliverables.** Submit: `gossip_pre_storm.json`, `gossip_storm_series.json`, `amplification_sources.json`, `gossip_post_mitigation.json`, all `throttle_action_id` values with their evidence records, `gossip_storm_bundle.tar.gz`, and the verified `anchor_tx_id`.

**Marking criteria.** Evidence records captured at each step: 20 pts. Amplification source identification methodology explained: 20 pts. Throttle application and restoration procedure completed correctly: 25 pts. Post-incident evidence bundle verified and anchor confirmed: 25 pts. Written analysis of storm mechanism and preventive recommendations: 10 pts.

---

## Module 9 — Trust Anchor Management and Certificate Rotation

### Lab L-12: Trust Anchor Rotation Ceremony

**Objective.** Execute the dual-anchor trust rotation ceremony in the sandbox environment and produce a signed evidence record for each ceremony step.

**Prerequisites.** Completion of L-03 (mTLS certificate inspection) and L-04 (session resumption). Valid LICK key. Access to the sandbox trust anchor management interface.

**Step 1: Inspect the current trust anchor configuration.**

```bash
korenet trust anchor list --corridor dev-corridor-01 --format json > trust_anchor_current.json
korenet trust anchor inspect --corridor dev-corridor-01 --anchor-alias kore-root-ca \
  --include-chain --format json > root_ca_chain.json
```

Record the `valid_not_after` timestamp for each certificate in the chain.

**Step 2: Generate the new intermediate CA certificate.**

```bash
korenet trust ceremony begin --corridor dev-corridor-01 \
  --ceremony-type intermediate-rotation --operator-id <your_id> \
  --sign-with-lick --output ceremony_begin.json
korenet trust ceremony generate-intermediate \
  --ceremony-id <ceremony_id_from_above> \
  --key-algorithm ec-p384 \
  --validity-days 730 \
  --output new_intermediate.json
```

Verify the new intermediate CA certificate details against the naming convention in Section 14 of the handbook.

**Step 3: Dual-anchor acceptance period.**

```bash
korenet trust ceremony activate-dual-anchor \
  --ceremony-id <ceremony_id> \
  --confirm \
  --sign-with-lick \
  --output dual_anchor_activated.json
```

During the dual-anchor period, both the old and new intermediate CAs are accepted. Verify this by inspecting the active trust anchors:

```bash
korenet trust anchor list --corridor dev-corridor-01 --active-only --format json
```

Confirm that two intermediate CA entries are listed.

**Step 4: Revoke the old intermediate CA and complete the ceremony.**

```bash
korenet trust ceremony complete \
  --ceremony-id <ceremony_id> \
  --revoke-old \
  --publish-crl \
  --sign-with-lick \
  --output ceremony_complete.json
```

Verify the updated CRL:

```bash
korenet trust crl inspect --corridor dev-corridor-01 --format json > crl_post_rotation.json
```

Confirm the old intermediate CA `serial_number` appears in the CRL.

**Deliverables.** Submit: `trust_anchor_current.json`, `new_intermediate.json`, `dual_anchor_activated.json`, `ceremony_complete.json`, `crl_post_rotation.json`, and a written explanation of the security rationale for the dual-anchor acceptance period.

---

*End of 03-lab-runbook.md extensions.*
"@
Add-Content -Path $f -Value $add -Encoding UTF8
$lines = (Get-Content $f).Count
Write-Host "03-lab-runbook.md: $lines lines"
