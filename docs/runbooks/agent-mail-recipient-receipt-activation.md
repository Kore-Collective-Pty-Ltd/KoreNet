# Agent mailbox recipient receipt release wiring (#9415)

This is opt-in deployment configuration, not an authorization or a production activation. It depends on the recipient-bound gateway and durable commit implementations (#9915, #9918); #9934 separately corrects dispatch status. Do not deploy an incompatible image. The operator must validate the actual deployed image digest, chart, namespace and effective policy before use.

## Provisioning contract

- Benjii Prime: provision the exact validated QUEST principal and recipient mapping in the existing Benjii secret under `AGENT_MAIL_RECIPIENT_BINDINGS`. Do not include wildcard aliases or mix the connector and recipient identities.
- The recipient signer is a separate, approved, Key Vault-managed secret mounted read-only only to the Benjii Prime pod, with the key file named `signing-key.pem`. Do not put the private key in Git, Helm values, a gateway environment, or a shared agent secret. Set `agentMailCommit.existingSigningSecret` to the verified existing recipient secret name and `agentMailCommit.signingKid` to the verified key ID.
- Provision a private `agent-mail-commits` directory under the existing persistent mount, accessible only to the recipient authority. Verify actual fsync, flock and atomic rename semantics before activation, including recovery after process restart. The chart does not create this directory or provision the key. If the backing filesystem fails the durability contract, keep the feature off.
- Gateway: provision the public-only ConfigMap `mcp-agent-mail-receipt-trust` in its actual namespace. Key `public-keys.json` is the independently verified array of recipient agent, key ID and SPKI Ed25519 public key bindings (see AGENT_RECEIPTS.md). Key `commit-enabled` must be the string `false` initially. This ConfigMap must never contain signing credentials. Absent configuration leaves commit route disabled and verification untrusted.
- The default in-cluster delegate service is used; no public ingress or network authorization is widened by these changes. Verify existing authorized service-to-service connectivity and NetworkPolicy against the actual estate before activating.

## Gated release order

1. Complete CI, verify the exact backend and gateway image digests and independent release approvals. Verify production preflight and actual operator execution entitlement through the approved release tools.
2. Keep the gateway commit switch off. Deploy compatible code and provision independently checked recipient bindings and public trust. Validate the authenticated recipient-bound inbox contract.
3. Validate the recipient's durable volume and key custody. With the approved release, render the Benjii chart with `agentMailCommit.enabled=true` and the verified signer references. The chart requires persistence, QUEST enforcement, a single replica and Recreate strategy. Verify the service is ready and the recipient route has no unsigned fallback.
4. With separate approval, set the gateway's `commit-enabled` to `true` and roll out the approved digest. Validate the exact effective config per replica.
5. With the explicit message dispatch confirmation, issue a new non-transactional test message; never replay historical dispatches. Check its exact correlation and message ID against a recipient-signed durable receipt. Exercise wrong principal, invalid signature, persistence failure and restart/retry in the controlled test environment. Confirm a worker checkpoint separately before claiming execution.
6. Preserve all historical records. On failure disable the gateway commit switch, reconcile uncertain in-flight outcomes without replay, and revert only through the approved rollback path. Prior terminal labels are not authenticated acknowledgements.

This configuration does not provision secrets, grant execution permission, enable production, certify payment activity, or assert an actual receipt.
