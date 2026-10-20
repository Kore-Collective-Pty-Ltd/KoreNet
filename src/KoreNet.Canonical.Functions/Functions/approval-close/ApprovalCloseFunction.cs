using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Approval;

/// <summary>
/// Closes a terminal approval record (APPROVED/REJECTED/EXPIRED/ESCALATED). A PENDING record
/// cannot be closed - it must first be decided, expired or escalated.
/// </summary>
public sealed class ApprovalCloseFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "approval-close";

    private static readonly string[] Terminal = ["APPROVED", "REJECTED", "EXPIRED", "ESCALATED"];

    [Function("approval-close")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/approval-close")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var approvalId = Require(body, "approvalId");
            var record = await Store.GetAsync(ApprovalCreateFunction.Kind, approvalId, ct)
                ?? throw new CanonicalRefusalException("APPROVAL_NOT_FOUND");
            var state = record["state"]!.GetValue<string>();
            if (!Terminal.Contains(state))
            {
                return CanonicalOutcome.Refuse("APPROVAL_NOT_TERMINAL", new { approvalId, state });
            }

            record["state"] = "CLOSED";
            record["closedFromState"] = state;
            record["closedUtc"] = ctx.ReceivedUtc;
            await Store.PutAsync(ApprovalCreateFunction.Kind, approvalId, record, ct);
            return CanonicalOutcome.Ok("APPROVAL_CLOSED", new { approvalId, priorState = state });
        }, ct);
}
