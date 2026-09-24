# Runbook: Execute a gated approval

**Gated.** Privileged state changes go through `ApprovalWorkflowEngine`:
an exact confirmation phrase PLUS the required separation-of-duties sign-offs.

## Flow

1. A request produces a proposal with an `approvalId` and a required phrase:
   ```
   CONFIRM RUNBOOK EXECUTION: <runbookId>
   ```
   (emitted as `approval.requested`).
2. Each authorised approver resolves it with the EXACT phrase. The approving
   role comes from the caller's verified JWT (`ctx.actorRole`), not headers.
3. Approval completes only when the SoD sign-offs are satisfied:
   - **treasury-sensitive** actions (`release`, `payment.execute`,
     `settlement.execute`, `liquidity.move`) require a **treasurer** sign-off.
   - **release-class** actions (`release`, `emergency.override`, `mandate.approve`)
     additionally require the **commander**.
4. Resolution emits `approval.resolved` (`approved: true/false`).

## Fail-closed rules

- A wrong phrase → `CONFIRMATION_PHRASE_MISMATCH`, approval denied.
- Missing a required sign-off → stays pending (`approved: false`, `missing: [...]`).
- Mandate-gated actions require an active mandate (`commanderContext.mandateActive`).

## Do NOT

- Never self-issue a confirmation on behalf of a human (MACHINE LAW).
- Never approve treasury-sensitive actions without the treasurer sign-off.
