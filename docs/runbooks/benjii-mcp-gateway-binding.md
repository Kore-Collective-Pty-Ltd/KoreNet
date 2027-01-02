# RB-BENJII-MCP-GATEWAY-BINDING-001 — governed operator release procedure

Status: source implementation; this document is not an executable registry entry or production evidence.

## Scope and boundaries

Use the existing single-authority Benjii Prime deployment (default namespace, Service `benjii-prime`, port 80, target 8080). The private `POST /mcp` route uses the existing runtime, operational gate, QUEST JWT/LICK/KoreID middleware and independently bound recipient inbox. Do not create a second authority, an ExternalName alias, or public ingress.

Five read-only tools expose health, canonical posture, policy, aggregate mesh counters and minimal exact-correlation mailbox counts. A count never establishes a verified recipient ACK or execution. The existing recipient receipt activation procedure remains the only commit/receipt path; no financial operation, mission replay, signing or approval is exposed by this adapter. Never grant a gateway principal the recipient's signer or mailbox aliases.

## Release gates

1. Review the source and merge only after exact-head CI, security review and independent production release approval. Reconcile with PR #9995's canonical registry changes. The canonical entry is intentionally `deployed:false` until live verification; direct-session discovery is labelled declaration-only.
2. Verify existing private service and endpoints in the actual cluster. Independently verify mesh-enforced mTLS (TLS 1.3, authenticated peer certificate, no plaintext bypass) for the gateway-to-Benjii path and existing DNS / policy. The ClusterIP HTTP URL assumes an authenticated encrypted service mesh. If that contract cannot be demonstrated, stop; do not enable on plaintext or public ingress.
3. Verify the approved, existing gateway JWT and LICK identity. Project the matching **dedicated** per-agent LICK key into `benjii-prime-secrets` as `LICK_KEY_MCP_SOVEREIGN_GATEWAY`, via approved Key Vault provisioning, never from Git. Validate its exact identity and independent approval. No signing key or recipient role is copied to the gateway. The existing QUEST issuer/audience and JWT configuration must match the gateway signer. Missing key or report-only QUEST fails closed.
4. Through the approved Benjii canary pipeline, deploy a pinned image with `config.BENJII_MCP_ENABLED=true`, `config.QUEST_ENFORCE=true` and network policy enabled. Preserve replicas=1 and Recreate. The chart allows only the existing gateway pod selector in the copilot namespace in addition to existing peers. Verify no ingress rule publishes /mcp. Record digest and rollout evidence; do not activate the mailbox commit feature as part of this change.
5. After backend verify, through the governed gateway release, set the existing `mcp-common-config` ConfigMap key `FLEET_MCP_BENJII_PRIME_URL` to `http://benjii-prime.default.svc.cluster.local/mcp` and deploy the reviewed gateway digest. This ConfigMap is already consumed via envFrom. Do not add generic fallback URLs. Gateway requires a verified delegated Entra session with KoreNet.Read and signs direct calls using its existing QUEST principal. A config declaration is not a live transport.
6. Validate actual `korenet.discover`, `korenet.mcp_tools(server=benjii-prime)`, and `korenet.mcp_call(server=benjii-prime, toolName=benjii_health)`. Require valid initialize server identity/protocol and tools/list, health from the actual delegate, a permitted correlation read or an explicit authorization denial, and rejection of absent/incorrect JWT, wrong subject, stale or replayed signature, missing dedicated LICK key, shared bearer, unexpected endpoint, unknown tool and any write. Confirm the deployed code matches exact-head CI. Never claim mission closure from a count.
7. Only after runtime evidence and approved registry promotion, set `deployed:true` if compatible with the converged direct-only registry contract; do not enable generic API invoke. Reconcile authenticated receipts and worker checkpoints separately using the existing [recipient activation procedure](agent-mail-recipient-receipt-activation.md).

## Rollback

Remove the gateway ConfigMap binding and roll out the previous accepted digest; set `BENJII_MCP_ENABLED=false` and roll back Benjii using the authorized release. Preserve the single authority, existing persistent data and every historical correlation. Neither the source changes nor rollback redispatch historical messages.
