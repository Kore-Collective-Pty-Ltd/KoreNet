# Fleet orchestration dispatch convergence

This change addresses the legacy false-live classification reproduced by the authenticated gateway. It builds on the recipient signature verifier (#9915) and Benjii recipient-owned commit candidate (#9918).

1. Require existing signed QUEST configuration and persistent stores before dispatch. Confirm the exact message and recipient using the existing gate.
2. Reserve the explicit dispatch UUID independently of message hash on the existing durable volume. Journal intent before the remote mailbox write. A prior or ambiguous intent requires reconciliation; never silently redispatch.
3. Only after mailbox feed acceptance and local evidence persistence request the plan with the original correlation UUID and messageId.
4. Exact dispatch-only steps are routing metadata, not eligible worker payloads. Plan references are unique and bound to the immutable intent; a returned plan does not prove a worker was scheduled.
5. Reject a stale shadow/auto-executable response or correlation/recipient mismatch. Expose per-leg evidence and executionVerified=false. Keep commit/arm approval and PNR gates intact.

Production convergence requires independent review, exact-head CI, rollout of the compatible gateway and Benjii images, the #9918 signer/volume prerequisites, and independent signed receipt plus actual worker checkpoint. This patch neither activates production nor fabricates the old receipts. No arbitrary free-text dispatch is converted into a runtime command. Existing worker command classes and their policy/approval checks remain unchanged.

The existing dispatch acknowledgement protocol measures recipient commit, not worker execution. Autonomous scheduling and actual execution of broad engineering requests still require an authenticated recipient worker and supported task interface; do not count a healthy service or Fabric plan-mirror MERGE as worker progress.
