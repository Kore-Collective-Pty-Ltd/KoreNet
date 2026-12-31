# KSSCP registry recovery

The control plane reads `usettl-ksscp-member-registry` in `korenet`. The Sovereign Gateway needs a separate Secret of that name in `korenet-copilot`. Both consumers use the `members.json` key. An image-only rollout cannot install the new volume or environment variable.

1. Identify the authenticated KSSCP Institution/Trust/Mandate Registry publisher. Verify its release receipt using the approved trust chain and obtain the SHA-256 of the exact exported bytes. Never derive the reference digest from the cluster under investigation. Stop if the publisher, freshness or release scope is uncertain.
2. Have the authorised publisher reconcile the same export in both namespaces through existing Secret management. Retain automated rotation within the export validity window. Never commit the payload, create rows from bank directories or replay an expired snapshot.
3. In the authorised runner with named-object get access, check both Secrets before applying the required mount. A pod cannot mount a missing required key. Use the approved cluster context and independently authenticated digest.

```sh
python3 Scripts/verify_ksscp_registry.py --context "$AKS_CONTEXT" --publisher-sha256 "$PUBLISHER_SHA256"
```

A nonzero exit blocks rollout. READ_FAILED covers missing access, object or connectivity. Check the runner's access with the cluster operator. For a mismatch, reconcile with the publisher, including any in-flight rotation. The script does not change the cluster or verify the publisher signature. MATCH only establishes byte equality and configuration validity at read time. Review the active count against the publisher inventory, including an unexpected empty export.

4. After review, passing CI and release approval, apply the Deployment binding through the approved manifest rollout. Retain the previous manifest and image digest. Re-run the same command with `--check-binding` to check the Deployment spec. Verify rollout status and the running image digest separately.
5. Re-read Node Desk status and member results after rollout and each rotation. Reconcile active pairing identities against the publisher inventory. Check member runtime, bank signatures and posting evidence independently. Membership alone grants no execution authority.
6. On pod or validation failure, stop the rollout and use the governed rollback for the prior reviewed manifest and digest. Keep stale, revoked or ambiguous memberships blocked.
