using System.Diagnostics;
using System.Text.Json.Nodes;
using KoreWorkflow.Fabric.Services;

namespace KoreWorkflow.Fabric.Actions.BuiltIn;

public sealed class ProbeOptions
{
    /// <summary>Exact hosts or ".suffix" entries the probe may call. Empty = probe disabled (fail-closed).</summary>
    public List<string> AllowedHosts { get; set; } = [];
}

/// <summary>Real HTTP health probe against an allow-listed KoreNet service endpoint.</summary>
public sealed class ServiceProbeAction(IHttpClientFactory http, ProbeOptions options) : IFabricAction
{
    public FabricActionDescriptor Descriptor { get; } = new()
    {
        Key = "ops.service.probe",
        DisplayName = "Probe service health endpoint",
        Description = "GETs an allow-listed service health URL and records status code and latency. Non-2xx responses are retried, then dead-lettered.",
        Category = "operations",
        MaxAttempts = 3,
        Parameters = [new FabricParameter("url", "string", true, "Absolute https/http URL on an allow-listed host", 512)],
    };

    public async Task<FabricActionResult> ExecuteAsync(FabricActionContext context, CancellationToken cancellationToken)
    {
        if (!Uri.TryCreate(context.GetString("url"), UriKind.Absolute, out var uri) || uri.Scheme is not ("https" or "http"))
        {
            return FabricActionResult.Permanent("url must be an absolute http(s) URL");
        }
        if (!IsAllowed(uri.Host, options.AllowedHosts))
        {
            return FabricActionResult.Permanent($"host '{uri.Host}' is not in Fabric:Probe:AllowedHosts");
        }
        using var client = http.CreateClient("fabric-probe");
        using var request = new HttpRequestMessage(HttpMethod.Get, uri);
        request.Headers.TryAddWithoutValidation("X-Correlation-Id", context.CorrelationId);
        var sw = Stopwatch.StartNew();
        using var response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, cancellationToken);
        sw.Stop();
        var code = (int)response.StatusCode;
        if (!response.IsSuccessStatusCode)
        {
            return FabricActionResult.Transient($"{uri.Host} responded {code}");
        }
        return FabricActionResult.Success(new JsonObject
        {
            ["url"] = uri.ToString(),
            ["statusCode"] = code,
            ["latencyMs"] = sw.ElapsedMilliseconds,
            ["attempt"] = context.Attempt,
        });
    }

    public static bool IsAllowed(string host, IEnumerable<string> allowed) =>
        allowed.Any(a => a.StartsWith('.')
            ? host.EndsWith(a, StringComparison.OrdinalIgnoreCase)
            : string.Equals(host, a, StringComparison.OrdinalIgnoreCase));
}

/// <summary>Publishes an approved operational notice to the workflow event topic via the outbox.</summary>
public sealed class OperationalNoticeAction : IFabricAction
{
    public FabricActionDescriptor Descriptor { get; } = new()
    {
        Key = "ops.notice.publish",
        DisplayName = "Publish operational notice",
        Description = "Publishes an operator-authored notice to the KoreNet workflow event topic after one independent approval.",
        Category = "communications",
        RequiredApprovals = 1,
        MaxAttempts = 1,
        Parameters =
        [
            new FabricParameter("title", "string", true, "Notice title", 200),
            new FabricParameter("body", "string", true, "Notice body", 4000),
            new FabricParameter("severity", "string", false, "info | warning | critical", 16),
        ],
    };

    public async Task<FabricActionResult> ExecuteAsync(FabricActionContext context, CancellationToken cancellationToken)
    {
        var severity = context.Parameters["severity"]?.GetValue<string>() ?? "info";
        if (severity is not ("info" or "warning" or "critical"))
        {
            return FabricActionResult.Permanent("severity must be info, warning or critical");
        }
        var db = context.Services.GetRequiredService<Data.FabricDbContext>();
        var audit = context.Services.GetRequiredService<AuditLog>();
        await using var tx = await db.Database.BeginTransactionAsync(cancellationToken);
        await audit.RecordAsync(context.TenantId, context.RunId, context.InitiatedBy, "ops.notice.published",
            new { title = context.GetString("title"), body = context.GetString("body"), severity }, context.CorrelationId, cancellationToken);
        await db.SaveChangesAsync(cancellationToken);
        await tx.CommitAsync(cancellationToken);
        return FabricActionResult.Success(new JsonObject { ["severity"] = severity, ["queuedForEventBus"] = true });
    }
}

/// <summary>Records a signed governance attestation (no external effect) after one cryptographic signature.</summary>
public sealed class GovernanceAttestationAction : IFabricAction
{
    public FabricActionDescriptor Descriptor { get; } = new()
    {
        Key = "governance.attestation.record",
        DisplayName = "Record signed governance attestation",
        Description = "Records an attestation statement into the hash-chained audit trail after one approval and one ECDSA P-256 signature.",
        Category = "governance",
        RequiredApprovals = 1,
        RequiredSignatures = 1,
        MaxAttempts = 1,
        Parameters =
        [
            new FabricParameter("subject", "string", true, "What is being attested", 256),
            new FabricParameter("statement", "string", true, "Attestation statement", 4000),
        ],
    };

    public Task<FabricActionResult> ExecuteAsync(FabricActionContext context, CancellationToken cancellationToken) =>
        Task.FromResult(FabricActionResult.Success(new JsonObject
        {
            ["subject"] = context.GetString("subject"),
            ["statementDigest"] = Digest.Of(JsonValue.Create(context.GetString("statement"))),
        }));
}
