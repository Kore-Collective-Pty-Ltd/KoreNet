# Trigger Event Matrix

This is the verified source path for the added controls, not an assertion that
every catalog entry has a producer. The per-declaration discovery map is generated
from [the canonical registry](../../config/krpt/canonical-trigger-catalog.json)
by [the existing scanner](../../Scripts/krpt_discovery.py).

| Ingest | Trigger | Condition | Audit output | Result |
| --- | --- | --- | --- | --- |
| POST /api/krpt/uetr/missing | KRPT.UETR.MISSING | Supplied value absent/blank | krpt.uetr.started; krpt.uetr.failed / UETR_MISSING | 200, assertion supported |
| POST /api/krpt/uetr/invalid | KRPT.UETR.INVALID | Present value fails existing format validation | krpt.uetr.started; krpt.uetr.failed / UETR_INVALID | 200, assertion supported |
| Either route | Requested trigger | Valid evidence contradicts assertion | krpt.uetr.refused | 422 |
| Either route | Requested trigger | Tenant absent, ambiguous or mismatched | krpt.uetr.failed / TENANT_BINDING_REJECTED | 403 |
| Either route | Requested trigger | Catalog contract changed | krpt.uetr.failed / CATALOG_CONTRACT_CHANGED | 503 |
| Handler | Requested trigger | Audit delivery failure | Existing audit failure path | Exception; no successful result |

The `.failed` suffix describes the observed UETR defect, not unsuccessful
evaluation. A supported alert is not successful payment or settlement.

The [existing sink](../../KoreNet.API/Services/Events/KrptUetrAuditSink.cs) routes
failed/refused observations to `korenet-payment-errors`, normal audit events to
`sentinel-events`, and delivery/configuration errors to infrastructure errors.
Teams uses the existing UETR channel configuration. No new topic, Event Grid,
Event Hub or Kafka infrastructure is introduced.

[The controller](../../KoreNet.API/Controllers/KrptUetrController.cs) sets trace
context server-side. [The handlers](../../KoreReconcile.Core/Validation/KrptUetrMissingHandler.cs)
check source, tenant, entity, reference and timestamp binding. Request correlation
is not proof that a supplied observation originated at a bank.