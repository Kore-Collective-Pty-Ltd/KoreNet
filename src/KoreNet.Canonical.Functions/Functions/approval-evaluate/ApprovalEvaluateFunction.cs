using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Approval;

/// <summary>
/// Evaluates an approval decision. Maker-checker is enforced: the requester cannot approve, the
/// same identity cannot sign twice, and a rejection is terminal. Nothing executes on APPROVED -
/// the record is the gate's evidence, not the actuation.
/// </summary>
public sealed class ApprovalEvaluateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "approval-evaluate";

    [Function("approval-evaluate")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/approval-evaluate")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var approvalId = Require(body, "approvalId");
            var approver = Require(body, "approver");
            var decision = Require(body, "decision").ToLowerInvariant();
            if (decision is not ("approve" or "reject"))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_DECISION", new { decision });
            }

            var record = await Store.GetAsync(ApprovalCreateFunction.Kind, approvalId, ct)
                ?? throw new CanonicalRefusalException("APPROVAL_NOT_FOUND");
            if (record["state"]!.GetValue<string>() != "PENDING")
            {
                return CanonicalOutcome.Refuse("APPROVAL_NOT_PENDING",
                    new { approvalId, state = record["state"]!.GetValue<string>() });
            }

            if (string.Equals(record["requestedBy"]!.GetValue<string>(), approver, StringComparison.OrdinalIgnoreCase))
            {
                return CanonicalOutcome.Refuse("MAKER_CANNOT_APPROVE", new { approvalId, approver });
            }

            var approvers = (JsonArray)record["approvers"]!;
            var signed = approvers.Select(a => a?["identity"]?.GetValue<string>()).ToArray();
            if (signed.Contains(approver, StringComparer.OrdinalIgnoreCase))
            {
                return CanonicalOutcome.Refuse("DUPLICATE_SIGNATURE", new { approvalId, approver });
            }

            if (decision == "reject")
            {
                ((JsonArray)record["rejections"]!).Add(new JsonObject
                {
                    ["identity"] = approver, ["atUtc"] = ctx.ReceivedUtc,
                });
                record["state"] = "REJECTED";
            }
            else
            {
                approvers.Add(new JsonObject
                {
                    ["identity"] = approver, ["atUtc"] = ctx.ReceivedUtc,
                    ["correlationId"] = ctx.CorrelationId,
                });
                if (approvers.Count >= record["requiredApprovals"]!.GetValue<int>())
                {
                    record["state"] = "APPROVED";
                }
            }

            await Store.PutAsync(ApprovalCreateFunction.Kind, approvalId, record, ct);
            return CanonicalOutcome.Ok("APPROVAL_EVALUATED", new
            {
                approvalId,
                state = record["state"]!.GetValue<string>(),
                approvals = approvers.Count,
                executedByApproval = false,
            });
        }, ct);
}
