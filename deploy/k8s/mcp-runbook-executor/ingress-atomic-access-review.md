# Shared ingress verification access review

The [Role/RoleBinding](rbac-ingress-atomic-verification.yaml) is the source
manifest for the adapter's incremental access. It is intentionally not included
in a Kustomization, Helm rollout, or executor image deployment; only the
governed bootstrap step below applies it. Its `korenet.cloud/managed-by`
annotation marks ownership for that step's adoption guard. It is not a runtime
security control and does not prove a live grant.

Target identity: `system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa`.
All new rules apply only in `ingress-nginx`:

| Capability | Reason |
|---|---|
| Get/watch/patch `deployments/ingress-nginx-controller` (named only) | Baseline read, `rollout status`, and the image-only JSON patch with UID/resourceVersion/template tests. |
| List `apps/replicasets` | Verify the deployment → ReplicaSet → pod owner chain. |
| Get/list `pods` | Attest owned replicas' Ready state and running image digest. |
| Get `pods/log` | Inspect each owned replica for parse/reload errors. |
| Get `pods/proxy` | Read each owned replica's port 10254 `/healthz` through the API. |

The Role is self-contained: it repeats the `get`/`watch` the executor already
holds on the deployment so the adapter does not depend on an unrelated binding.
No deployment create/delete/update, other-deployment write, secrets, exec,
attach, port-forward, RBAC mutation, impersonation or cluster-wide grant is
proposed.

<<<<<<< HEAD
### Live access gap (observed 2026-12-01, `akskoreneet`)

Read-only SubjectAccessReviews for the executor identity in `ingress-nginx`
returned `get`/`watch deployments.apps/ingress-nginx-controller` = yes, but
`patch` that deployment, `list pods` and `get pods` = no. The owner directed
(2026-12-02) that these be added to this manifest so the preflight can pass
once it is provisioned. Until then the adapter refuses the rollout.
=======
### Provisioning record (`akskoreneet`)

- 2026-12-01: read-only SubjectAccessReviews showed only `get`/`watch` on the
  controller deployment; `patch`, `get pods` and `list pods` were missing. The
  owner directed (2026-12-02) that they be added to this manifest.
- 2026-12-02: owner-confirmed `RB-PHASE0-EXECUTOR-BRINGUP-001` run
  [46821161849](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/46821161849)
  (source `57bc9bbfab`, executor image unchanged) applied the Role/RoleBinding.
  Independent SubjectAccessReviews then returned `yes` for every adapter
  preflight right and `no` for patching other deployments, deleting the
  controller, pod exec and secret reads.

The grant does not enable the adapter: `RUNBOOK_ENABLE_INGRESS_NGINX_ATOMIC_ROLLOUT`
remains unset, and any controller rollout still needs its own confirmation.
Re-check live access before relying on this record.
>>>>>>> origin/main

The adapter preflight previously passed `pods/log` and `pods/proxy` to
`kubectl auth can-i`, which checks `get` on pods *named* `log`/`proxy`, not the
subresources. That reported access the executor did not have wherever it could
`get pods`. It now uses `--subresource=log|proxy`.

## Review the actual privilege, not only the intended use

Kubernetes RBAC cannot constrain `pods/proxy` to port 10254 or `/healthz`, nor can
it label-scope these rules. The grant therefore permits GET proxy access to
other pods/ports/paths in this namespace. A GET to an application's endpoint is
not necessarily free of side effects. Pod logs may contain sensitive data, and
`get pods` exposes every pod spec in the namespace, including any inline env
values. ReplicaSet/pod names also change during rollout, so fixed
`resourceNames` would not cover newly created replicas.

`patch` on the controller deployment can change any field, not only the image:
RBAC cannot restrict a patch's content. The adapter's image-only JSON patch and
its `test` operations are application controls, not an RBAC boundary. A
compromised executor identity could therefore alter or disrupt the shared,
customer-visible ingress controller.

The adapter uses only controller-owned pods and the fixed health path, but
that application restriction does not narrow the identity's RBAC grant.
If this namespace-wide visibility/proxy capability is not acceptable, do not
apply this proposal. Use a separately reviewed, constrained verification service
instead; do not silently omit the health gate or substitute another identity.

## Governed application and verification

1. Review this scope and manifest hash, current role/binding names and their
   absence or exact ownership. The executor must not grant access to itself.
2. Provision through the governed
   [bootstrap workflow](../../../.github/workflows/runbook-executor-bootstrap-rollout.yml)
   with `installReviewedIngressVerificationGrants: true`. It is opt-in (default
   false), runs under the Phase-0 confirmation phrase and OIDC, refuses to adopt
   a same-named Role/RoleBinding it does not own, server-side dry-runs, applies,
   then verifies every adapter preflight right is `yes`, that the patch grant
   does not reach other deployments, and that exec/attach/port-forward/secrets
   are `no`. Do not execute `kubectl apply` directly from an agent or embed this
   RBAC in a Helm/Kustomize image rollout.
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
the `korenet.cloud/managed-by` annotation records ownership, not a runtime
security control or proof of effective access.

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
