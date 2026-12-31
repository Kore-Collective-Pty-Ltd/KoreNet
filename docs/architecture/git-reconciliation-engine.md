# Git reconciliation MCP analysis

The read-only Git reconciliation surface is implemented in the existing
`mcp-github-server`. It reuses that server's GitHub App installation identity,
Service Bus error publisher, health endpoints, and MCP registration rather than
adding another control plane.

## Read-only tools

| Tool | Evidence returned |
|---|---|
| `git.reconcile.plan` | Exact source/target pins, merge base, divergence, changed paths and conflict classification |
| `git.reconcile.preview` | Three-way merge analysis in a temporary worktree; never commits or pushes |
| `git.reconcile.conflicts` | Unresolved paths and whether security-owner review is required |
| `git.reconcile.dependencies` | Topological ordering from explicit `Depends-On:` / `Blocked-By:` PR body lines; cycles are surfaced |
| `git.reconcile.validate` | Pin freshness and conflict-free preview only; does not claim CI or merge approval |
| `git.reconcile.status` | Current default-branch SHA and open-PR divergence snapshot |
| `git.estate.inspect` | Repository metadata for configured, App-visible allowlisted repositories only |
| `git.pr.readiness` | Exact-head checks, visible branch-protection policy, current-head approvals and GitHub mergeability |

Every tool requires a UUID `correlationId`. Repository identity is restricted by
`GIT_RECONCILE_ALLOWED_REPOSITORIES`; the deployed setting currently contains
only `Kore-Collective-Pty-Ltd/KoreNet`. The GitHub App must independently be
installed on and authorized to read each configured repository.

## Reconciliation safety

The analyzer checks the current branch refs against the requested full commit
SHAs before fetching, verifies the fetched refs again, and checks both refs
again after merge analysis. A moved branch, unavailable ancestor, failed fetch,
or incomplete conflict inventory is an error, not a clean preview. Git receives
only server-constructed argument arrays through `execFile` with `shell: false`.
Its installation token is passed in process-local Git configuration and never
in command arguments or logs.

Merge analysis creates a detached worktree under a unique temporary directory,
uses Git's three-way merge engine, inventories all unresolved paths and removes
the worktree before returning. Conflicts are never automatically resolved.
Authorization and financial-control paths require security-owner review.
Resource consumption is bounded by the Git timeout, output-buffer limit,
Kubernetes ephemeral-storage limit, and `/tmp` volume size limit.

## Execution boundary and deployment status

This change registers read-only analysis only. It does **not** register
`git.reconcile.execute`, rollback, PR update/promote/merge, or estate write
operations; does not grant GitHub contents-write permissions; does not claim
durable execution receipts; and does not change Bob's signed runbook executor.
Those write capabilities remain unavailable until their runbook, approval
signature and replay store, executor workload identity, durable evidence
backend, exact-head CI gate, branch protection, and independent authorization
provisioning are reviewed and implemented. An analysis result is never an
execution receipt or approval.

The GitHub MCP image build remains build-only. AKS deployment, production
execution, and changes to existing pull requests are outside this read-only
implementation.
