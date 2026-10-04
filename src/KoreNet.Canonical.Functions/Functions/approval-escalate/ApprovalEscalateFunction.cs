using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Approval;

/// <summary>
/// Escalates a pending approval: marks the record ESCALATED and emits the event that alerts the
/// route's owners. The approval itself is not decided here.
/// </summary>
public sealed class ApprovalEscalateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "approval-escalate";

    [Function("approval-escalate")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/approval-escalate")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var approvalId = Require(body, "approvalId");
            var reason = Require(body, "reason");
            var record = await Store.GetAsync(ApprovalCreateFunction.Kind, approvalId, ct)
                ?? throw new CanonicalRefusalException("APPROVAL_NOT_FOUND");
            if (record["state"]!.GetValue<string>() != "PENDING")
            {
                return CanonicalOutcome.Refuse("APPROVAL_NOT_PENDING",
                    new { approvalId, state = record["state"]!.GetValue<string>() });
            }

            record["state"] = "ESCALATED";
            record["escalationReason"] = reason;
            record["escalatedUtc"] = ctx.ReceivedUtc;
            await Store.PutAsync(ApprovalCreateFunction.Kind, approvalId, record, ct);
            return CanonicalOutcome.Ok("APPROVAL_ESCALATED", new { approvalId, reason });
        }, ct);
}
