using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Recon;

/// <summary>
/// Resolves an open break only with an APPROVED approval reference. A break resolved on the
/// caller's word alone is how mismatches get silently written off.
/// </summary>
public sealed class ReconciliationResolveFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "reconciliation-resolve";

    [Function("reconciliation-resolve")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/reconciliation-resolve")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var reconId = Require(body, "reconId");
            var approvalRef = Require(body, "approvalRef");
            var resolution = Require(body, "resolution");

            var record = await Store.GetAsync(ReconciliationMatchFunction.BreakKind, reconId, ct)
                ?? throw new CanonicalRefusalException("BREAK_NOT_FOUND");
            if (record["state"]!.GetValue<string>() != "OPEN")
            {
                return CanonicalOutcome.Refuse("BREAK_NOT_OPEN",
                    new { reconId, state = record["state"]!.GetValue<string>() });
            }

            var approval = await Store.GetAsync("approval", approvalRef, ct);
            if (approval is null || approval["state"]?.GetValue<string>() != "APPROVED")
            {
                return CanonicalOutcome.Refuse("APPROVAL_NOT_VERIFIED",
                    new { reconId, approvalRef, verified = false });
            }

            record["state"] = "RESOLVED";
            record["resolution"] = resolution;
            record["approvalRef"] = approvalRef;
            record["resolvedUtc"] = ctx.ReceivedUtc;
            await Store.PutAsync(ReconciliationMatchFunction.BreakKind, reconId, record, ct);
            return CanonicalOutcome.Ok("BREAK_RESOLVED",
                new { reconId, resolution, approvalRef, ledgerMutated = false });
        }, ct);
}
