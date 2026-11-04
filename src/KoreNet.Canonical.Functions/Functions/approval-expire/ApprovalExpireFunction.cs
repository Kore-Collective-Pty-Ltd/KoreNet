using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Approval;

/// <summary>
/// Expires a pending approval past its deadline. A not-yet-expired record returns NOT_EXPIRED;
/// a decided record is never rewritten.
/// </summary>
public sealed class ApprovalExpireFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "approval-expire";

    [Function("approval-expire")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/approval-expire")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var approvalId = Require(body, "approvalId");
            var record = await Store.GetAsync(ApprovalCreateFunction.Kind, approvalId, ct)
                ?? throw new CanonicalRefusalException("APPROVAL_NOT_FOUND");
            var state = record["state"]!.GetValue<string>();
            if (state != "PENDING")
            {
                return CanonicalOutcome.Refuse("APPROVAL_NOT_PENDING", new { approvalId, state });
            }

            var expiresAt = record["expiresAtUtc"]!.GetValue<DateTimeOffset>();
            if (ctx.ReceivedUtc < expiresAt)
            {
                return CanonicalOutcome.Ok("NOT_EXPIRED", new { approvalId, expiresAtUtc = expiresAt });
            }

            record["state"] = "EXPIRED";
            record["expiredUtc"] = ctx.ReceivedUtc;
            await Store.PutAsync(ApprovalCreateFunction.Kind, approvalId, record, ct);
            return CanonicalOutcome.Ok("APPROVAL_EXPIRED", new { approvalId });
        }, ct);
}
