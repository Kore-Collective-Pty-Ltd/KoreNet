using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using KoreWorkflow.Fabric.Services;

namespace KoreWorkflow.Fabric.Actions.BuiltIn;

public sealed class TeamsOptions
{
    /// <summary>Channel alias to Teams incoming-webhook (Workflows) URL. Values come from Key Vault, never config files.</summary>
    public Dictionary<string, string> Channels { get; set; } = new(StringComparer.OrdinalIgnoreCase);
}

/// <summary>Posts an approved operator message to a configured Teams channel webhook. Non-financial; one independent approval.</summary>
public sealed class TeamsChannelPostAction(IHttpClientFactory http, TeamsOptions options) : IFabricAction
{
    public static readonly string[] AllowedWebhookHostSuffixes = [".webhook.office.com", ".logic.azure.com", ".api.powerplatform.com"];

    public FabricActionDescriptor Descriptor { get; } = new()
    {
        Key = "ops.teams.channel.post",
        DisplayName = "Post message to Teams channel",
        Description = "Posts an operator-authored message to a configured Teams channel webhook after one independent approval. 5xx/429 responses are retried, then dead-lettered.",
        Category = "communications",
        RequiredApprovals = 1,
        MaxAttempts = 3,
        Parameters =
        [
            new FabricParameter("channel", "string", true, "Configured channel alias (Fabric:Teams:Channels)", 64),
            new FabricParameter("title", "string", true, "Message title", 200),
            new FabricParameter("body", "string", true, "Message body", 4000),
            new FabricParameter("severity", "string", false, "info | warning | critical", 16),
        ],
    };

    public static bool IsAllowedWebhook(Uri uri) =>
        uri.Scheme == Uri.UriSchemeHttps
        && AllowedWebhookHostSuffixes.Any(s => uri.Host.EndsWith(s, StringComparison.OrdinalIgnoreCase));

    public async Task<FabricActionResult> ExecuteAsync(FabricActionContext context, CancellationToken cancellationToken)
    {
        var channel = context.GetString("channel");
        var severity = context.Parameters["severity"]?.GetValue<string>() ?? "info";
        if (severity is not ("info" or "warning" or "critical"))
        {
            return FabricActionResult.Permanent("severity must be info, warning or critical");
        }
        if (!options.Channels.TryGetValue(channel, out var raw) || string.IsNullOrWhiteSpace(raw))
        {
            return FabricActionResult.Permanent($"activation-required: Fabric:Teams:Channels:{channel}");
        }
        if (!Uri.TryCreate(raw, UriKind.Absolute, out var webhook) || !IsAllowedWebhook(webhook))
        {
            return FabricActionResult.Permanent($"channel '{channel}' webhook must be https on a Teams/Workflows webhook host");
        }

        var title = context.GetString("title");
        var text = $"**[{severity.ToUpperInvariant()}] {title}**\n\n{context.GetString("body")}\n\n"
            + $"runId={context.RunId:D}; correlationId={context.CorrelationId}; initiatedBy={context.InitiatedBy}";
        using var request = new HttpRequestMessage(HttpMethod.Post, webhook)
        {
            Content = new StringContent(JsonSerializer.Serialize(new { text }), Encoding.UTF8, "application/json"),
        };
        request.Headers.TryAddWithoutValidation("X-Correlation-Id", context.CorrelationId);
        using var response = await http.CreateClient("fabric-teams").SendAsync(request, cancellationToken);
        var code = (int)response.StatusCode;
        if (!response.IsSuccessStatusCode)
        {
            return code == 429 || code >= 500
                ? FabricActionResult.Transient($"Teams webhook responded {code}")
                : FabricActionResult.Permanent($"Teams webhook rejected the message ({code})");
        }

        var db = context.Services.GetRequiredService<Data.FabricDbContext>();
        var audit = context.Services.GetRequiredService<AuditLog>();
        await using var tx = await db.Database.BeginTransactionAsync(cancellationToken);
        await audit.RecordAsync(context.TenantId, context.RunId, context.InitiatedBy, "ops.teams.posted",
            new { channel, title, severity, statusCode = code }, context.CorrelationId, cancellationToken);
        await db.SaveChangesAsync(cancellationToken);
        await tx.CommitAsync(cancellationToken);
        return FabricActionResult.Success(new JsonObject
        {
            ["channel"] = channel,
            ["statusCode"] = code,
            ["attempt"] = context.Attempt,
        });
    }
}
