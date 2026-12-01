# Shared ingress verification access review

The [Role/RoleBinding](rbac-ingress-atomic-verification.yaml) is the source
manifest for the adapter's incremental access. The manifest is not proof of a
live grant or adapter activation; it is intentionally not included in a
Kustomization, Helm rollout, or executor image deployment. Its
`source-only-not-applied` annotation is descriptive metadata, not a runtime
security control.

Target identity: `system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa`.
All new rules apply only in `ingress-nginx`:

| Capability | Reason |
|---|---|
| List `apps/replicasets` | Verify the deployment → ReplicaSet → pod owner chain. |
| Get `pods/log` | Inspect each owned replica for parse/reload errors. |
| Get `pods/proxy` | Read each owned replica's port 10254 `/healthz` through the API. |

The existing deployment/pod permissions are not duplicated. No new deployment
write, secrets, exec, attach, port-forward, RBAC mutation, impersonation or
cluster-wide grant is proposed.

## Review the actual privilege, not only the intended use

Kubernetes RBAC cannot constrain `pods/proxy` to port 10254 or `/healthz`, nor can
it label-scope these rules. The grant therefore permits GET proxy access to
other pods/ports/paths in this namespace. A GET to an application's endpoint is
not necessarily free of side effects. Pod logs may contain sensitive data.
ReplicaSet/pod names also change during rollout, so fixed `resourceNames` would
not cover newly created replicas.

The adapter uses only controller-owned pods and the fixed health path, but
that application restriction does not narrow the identity's RBAC grant.
If this namespace-wide visibility/proxy capability is not acceptable, do not
apply this proposal. Use a separately reviewed, constrained verification service
instead; do not silently omit the health gate or substitute another identity.

## Governed application and verification

1. Review this scope and manifest hash, current role/binding names and their
   absence or exact ownership. The executor must not grant access to itself.
2. Have the authorized platform provisioning path apply the exact reviewed
   manifest under its required approval/signature gate. Do not execute `kubectl
   apply` directly from an agent or smuggle RBAC into an image rollout.
3. Confirm the resulting Role/RoleBinding references and effective access from
   the actual executor identity. An operator's own access is not proof.
4. The adapter's permission preflight uses `kubectl auth can-i` without `--as`
   before baseline inspection or writes. Failed/unknown access refuses rollout.
5. Only after registration/permission review prepare a separately signed
   controller rollout. Adapter enablement stays off in the published candidate.
6. Treat removal of this dedicated binding/role as a separate reviewed action.
   Preserve unrelated grants and do not imply that deletion revokes permissions
   granted through other bindings.

Current live application status must be established through resource evidence;
the `source-only-not-applied` annotation describes artifact intent, not a
runtime security control.

## Authorized execution transport

The public executor ingress requires a client certificate. HTTP 400 with
`No required SSL certificate was sent` is an authentication transport refusal,
not an approval-signature failure. Do not disable `auth-tls-verify-client` or
weaken TLS validation to make an operator helper work.

The reviewed session operator helper accepts explicit references to existing
authorized certificate, matching private-key, CA and bearer-token files. Its
environment contract is:

- `RUNBOOK_EXECUTOR_CLIENT_CERT_FILE`
- `RUNBOOK_EXECUTOR_CLIENT_KEY_FILE`
- `RUNBOOK_EXECUTOR_CA_FILE`
- `RUNBOOK_EXECUTOR_TOKEN_FILE`

These are file paths, not credential values. They must be provided by the
authorized operator/platform provisioning process; the agent must not retrieve
Key Vault secrets, export private keys, create replacement identities or
substitute another agent's credentials. The helper uses the same `undici` TLS
transport dependency as Bob, requires TLS 1.3 and server certificate validation,
checks certificate validity/key matching, rejects redirects and restricts requests
to the approved executor MCP endpoint. Missing/invalid references fail before
signing or submission. Synthetic transport tests do not establish live mutual
authentication; run an unsigned probe with the approved files first.
