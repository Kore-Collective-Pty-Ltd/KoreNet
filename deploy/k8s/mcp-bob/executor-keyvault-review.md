# Existing Bob executor identity: Key Vault projection proposal

The owner requested Bob's existing identity from `koreconfigsa`, not the shared
superadmin identity. Metadata-only listing identified these enabled objects:

| Key Vault secret object | Runtime file | Purpose |
|---|---|---|
| `fleet-bob-the-builder-mtls-cert` | `tls.crt` | Existing client certificate. |
| `fleet-bob-the-builder-mtls-key` | `tls.key` | Existing matching private key. |
| `fleet-bob-the-builder-jwt-superadmin` | `token` | Candidate existing bearer credential; claims remain unverified. |

These are **secret objects**, not Key Vault Certificate/Key API objects.
Do not retrieve values into chat, logs, a repository or an operator export.
The proposal uses the existing Secrets Store CSI driver and service-account
Workload Identity. It does not issue certificates, grant Key Vault access,
change RBAC, sync the private material into another Kubernetes Secret or use
Bob's Teams bot password/LICK key.

## Proposed artifacts, not applied manifests

- [SecretProviderClass](executor-keyvault.proposal.yaml)
- [Strategic-merge deployment patch](executor-keyvault.deployment.proposal.yaml)

Neither is added to the existing Kustomization. Apply only through a separately
approved provisioning/rollout path, after binding the current UID/template and
these artifact hashes into the reviewed request. Preserve the live image,
replicas, service account and unrelated environment/volume settings. Do not
apply the older complete repository Deployment as a shortcut.

The observed existing `mcp-korenet-sa` client ID is
`fa3e9230-7400-47f2-8026-4588331f4689`; recheck its federated binding and
least-privilege object access before application. This shared identity is not a
new per-Bob grant, and the proposal must not silently broaden its privileges.
Verify the live pod's group/read permissions before mounting mode `0440` files.

## Trust and authority acceptance

The executor ingress currently references
`korenet-copilot/korenet-client-mtls` and requires client verification. Metadata
inspection confirmed a `ca.crt` key in that resource. The proposed read-only CA
mount references only that key, not another identity's private key.

An ingress client-issuer bundle is **not automatically the correct server trust
bundle**. Before activation, verify both directions:

1. Bob's certificate is valid, has client-auth usage and matches the mounted key.
2. The executor ingress accepts its actual issuer chain.
3. The client validates the executor's server certificate using the proposed CA
   bundle; if that bundle does not cover the server chain, use the existing
   approved server-trust bundle through reviewed configuration. Never disable
   verification or infer trust from object names.
4. The bearer is unexpired and meets the executor's real issuer/audience/role and
   tenant contract. An enabled Key Vault object does not establish token validity.
5. Bob's existing `bob_getOperationsReadiness` validates files and transport.
   That readiness is separate from approval, PNR and execution authorization.

Bob's current `bob_executeOperations` supports only its existing signed Argo
control and umbrella-promotion runbooks. Mounting its credentials does **not**
expand that tool to arbitrary executor registration or ingress rollouts, and
does not authorize another agent to impersonate Bob.

No live mount, secret read, execution, signing or identity substitution has been
performed by creating these proposals.

## Existing-deployment adapter

[`RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001`](../../../config/runbooks/RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001.yaml)
is implemented in source and reports `ACTIVE`/`READY`, not an inert placeholder.
The baseline runtime remains fail-closed unless its enable flag is literal `true`.
The explicitly enabled production candidate sets only that flag in its image;
this does not deploy, execute or bypass any shared gate. It binds both artifact hashes, the deployment UID/generation/full
spec hash and immutable current image. The fixed operation creates or verifies
only the intended SecretProviderClass, merges the credential mounts/settings,
and checks that replicas converge without changing image, replicas or service
account. It refuses conflicting providers/volumes and concurrent configuration
changes.

Version 1.0.1 binds the repository's LF artifact bytes: SecretProviderClass
`4da41cbff080f0c80a30430e8d24f2722db866a945494b34d27b261e074c213d`
and deployment patch
`2f20c55c44796e51f35fdee72c6f8b4ff717f9632bda94ff7b8199da6be8f507`.
These have the same content as the earlier CRLF proposals, but different byte
hashes. Byte checking remains exact; newline conversion is not accepted at
execution time. Refresh the separate mount parameters and approval after the
executor rollout; never reuse the earlier CRLF-bound request.

If verification fails, only this operation's captured deployment spec is restored
under CAS. A provider created by the operation is retained for reconciliation;
the adapter never deletes a vault, secret, key or certificate. `COMPLETED` applies
only to configuration/pod readiness. Independent `bob_getOperationsReadiness`
must still establish the hydrated certificate/key, mTLS trust and bearer
authorization. Source registration and packaged references do not grant access,
enable execution or satisfy the operator approval/signature gates.
