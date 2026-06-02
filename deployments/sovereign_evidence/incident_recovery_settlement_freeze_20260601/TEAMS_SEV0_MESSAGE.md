# Teams Message — SEV-0 Recovery Request

```text
SEV-0 INCIDENT: Settlement freeze + emergency payroll disrupted
CorrelationId: SOV-INC-SETTLEMENT-FREEZE-20260601

Current end result:
- Settlement remains frozen
- Emergency payroll payments are now also failing

Immediate recovery actions required (in order):
1) Validate runbook state for:
   - RB-EMERGENCY-PAYROLL-NEW-RUN-T0
   - RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH
   Ensure disabledForExecution=false (currently blocking recovery if true).

2) PNR preflight must be:
   - state=Armed
   - killSwitchArmed=false

3) Set explicit execution intent:
   "Restore emergency payroll lane and clear settlement freeze without broad bypass"

4) Execute approved payroll recovery runbook with exact phrase:
   CONFIRM RUNBOOK EXECUTION: <runbookId>

5) Return evidence pack immediately:
   - execution manifest + correlationId
   - payment execution
   - credit posting
   - immediate usability
   - no-hold/no-restriction

Business impact is active and customer-facing. Need owner and ETA now.
```
