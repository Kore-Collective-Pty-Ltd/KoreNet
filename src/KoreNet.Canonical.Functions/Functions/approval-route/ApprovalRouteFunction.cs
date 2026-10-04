using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Approval;

/// <summary>
/// Reports the declared approval route for a request type: which roles must sign. Routing is
/// a policy lookup, not a dispatch.
/// </summary>
public sealed class ApprovalRouteFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "approval-route";

    private static readonly IReadOnlyDictionary<string, string[]> Routes =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["deploy"] = ["release-manager", "owner"],
            ["access"] = ["security-admin"],
            ["config-change"] = ["platform-lead"],
            ["evidence-seal"] = ["compliance"],
            ["reconciliation-resolve"] = ["recon-lead", "finance-ops"],
            ["playbook-run"] = ["duty-officer"],
            ["other"] = ["owner"],
        };

    [Function("approval-route")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/approval-route")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
        {
            var requestType = (Str(body, "requestType") ?? "other").ToLowerInvariant();
            var roles = Routes.TryGetValue(requestType, out var route) ? route : Routes["other"];
            return Task.FromResult(CanonicalOutcome.Ok("ROUTE_RESOLVED",
                new { requestType, requiredRoles = roles }));
        }, ct);
}
