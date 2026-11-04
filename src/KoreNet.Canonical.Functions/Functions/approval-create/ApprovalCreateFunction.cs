using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Approval;

/// <summary>
/// Creates an approval request record. Required approver count defaults to 1 and may be raised;
/// the maker is recorded so approval-evaluate can enforce maker-checker.
/// </summary>
public sealed class ApprovalCreateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "approval-create";

    internal const string Kind = "approval";

    private static readonly string[] RequestTypes =
        ["deploy", "access", "config-change", "evidence-seal", "reconciliation-resolve", "playbook-run", "other"];

    [Function("approval-create")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/approval-create")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var requestType = Require(body, "requestType").ToLowerInvariant();
            var requestedBy = Require(body, "requestedBy");
            var requiredApprovals = body["requiredApprovals"]?.GetValue<int>() ?? 1;
            var expiresInHours = body["expiresInHours"]?.GetValue<int>() ?? 24;
            if (requiredApprovals < 1 || expiresInHours < 1)
            {
                return CanonicalOutcome.Refuse("INVALID_APPROVAL_SHAPE",
                    new { requiredApprovals, expiresInHours });
            }

            var id = $"appr-{Guid.NewGuid():N}";
            var record = Record(id,
                ("requestType", requestType), ("requestedBy", requestedBy),
                ("subjectId", Str(body, "subjectId")), ("payload", Obj(body, "payload")),
                ("requiredApprovals", requiredApprovals),
                ("approvers", new System.Text.Json.Nodes.JsonArray()),
                ("rejections", new System.Text.Json.Nodes.JsonArray()),
                ("state", "PENDING"),
                ("expiresAtUtc", ctx.ReceivedUtc.AddHours(expiresInHours)),
                ("correlationId", ctx.CorrelationId), ("createdUtc", ctx.ReceivedUtc));
            await Store.PutAsync(Kind, id, record, ct);

            return CanonicalOutcome.Ok("APPROVAL_CREATED", new
            {
                approvalId = id, requestType, state = "PENDING",
                declaredRequestType = RequestTypes.Contains(requestType) || requestType == "other",
            });
        }, ct);
}
