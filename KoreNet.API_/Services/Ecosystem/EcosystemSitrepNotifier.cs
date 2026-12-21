using System.Text;
using Azure.Identity;
using Microsoft.Graph;
using GChatMessage = Microsoft.Graph.Models.ChatMessage;
using GItemBody = Microsoft.Graph.Models.ItemBody;
using GBodyType = Microsoft.Graph.Models.BodyType;

namespace KoreNet.API.Services.Ecosystem;

public sealed class EcosystemSitrepNotifier : IEcosystemSitrepNotifier
{
    private readonly IEcosystemApexOrchestrationService _ecosystem;
    private readonly IConfiguration _configuration;
    private readonly ILogger<EcosystemSitrepNotifier> _logger;

    public EcosystemSitrepNotifier(
        IEcosystemApexOrchestrationService ecosystem,
        IConfiguration configuration,
        ILogger<EcosystemSitrepNotifier> logger)
    {
        _ecosystem = ecosystem;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<EcosystemSitrepPostResult> PostFleetSitrepAsync(string correlationId, CancellationToken ct = default)
    {
        var health = await _ecosystem.ProbeEcosystemHealthAsync(correlationId, ct);
        var html = BuildSitrepHtml(health, correlationId);

        var teamId = _configuration["EcosystemApex:Sitrep:TeamId"]
                     ?? _configuration["Teams:TeamId"];
        var channelId = _configuration["EcosystemApex:Sitrep:ChannelId"]
                        ?? _configuration["Teams:ChannelRouting:OpsChannelId"];

        if (string.IsNullOrWhiteSpace(teamId) || string.IsNullOrWhiteSpace(channelId)
            || teamId.StartsWith("${", StringComparison.Ordinal) || channelId.StartsWith("${", StringComparison.Ordinal))
        {
            _logger.LogWarning(
                "[EcosystemSitrep] Teams channel not configured [byte 0x9d] SITREP logged only correlationId={CorrelationId}",
                correlationId);
            return new EcosystemSitrepPostResult
            {
                CorrelationId = correlationId,
                Posted = false,
                Channel = "Ops",
                DeliveryMode = "log-only",
                Health = health,
                Error = "Teams TeamId/ChannelId not configured"
            };
        }

        try
        {
            var graph = new GraphServiceClient(global::Common.Fabric.Security.AzureCredentialFactory.Create(), new[] { "https://graph.microsoft.com/.default" });
            var msg = await graph.Teams[teamId].Channels[channelId].Messages.PostAsync(
                new GChatMessage
                {
                    Body = new GItemBody { Content = html, ContentType = GBodyType.Html }
                }, cancellationToken: ct);

            _logger.LogInformation(
                "[EcosystemSitrep] Posted to Teams correlationId={CorrelationId} messageId={MessageId}",
                correlationId, msg?.Id);

            return new EcosystemSitrepPostResult
            {
                CorrelationId = correlationId,
                Posted = true,
                Channel = "Ops",
                MessageId = msg?.Id,
                DeliveryMode = "microsoft-graph",
                Health = health
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[EcosystemSitrep] Graph post failed correlationId={CorrelationId}", correlationId);
            return new EcosystemSitrepPostResult
            {
                CorrelationId = correlationId,
                Posted = false,
                Channel = "Ops",
                DeliveryMode = "failed",
                Health = health,
                Error = ex.Message
            };
        }
    }

    public string BuildSitrepHtml(EcosystemHealthReport health, string correlationId)
    {
        var sb = new StringBuilder();
        sb.Append("<h2>KoreNet Fleet Ecosystem SITREP</h2>");
        sb.Append($"<p><b>CorrelationId:</b> {correlationId}<br/>");
        sb.Append($"<b>Overall:</b> {health.OverallStatus}<br/>");
        sb.Append($"<b>Healthy:</b> {health.HealthyCount}/{health.TotalModules}<br/>");
        sb.Append($"<b>Reported:</b> {health.ReportedAt:O}</p>");
        sb.Append("<table border='1' cellpadding='4'><tr><th>Module</th><th>Category</th><th>Status</th><th>Latency</th></tr>");

        foreach (var m in health.Modules.OrderBy(x => x.Category).ThenBy(x => x.Id))
        {
            var status = m.Reachable ? "REACHABLE" : "DOWN";
            sb.Append($"<tr><td>{m.Id}</td><td>{m.Category}</td><td>{status}</td><td>{m.LatencyMs}ms</td></tr>");
        }

        sb.Append("</table>");
        sb.Append("<p><i>KoreHQ [byte 0x9d] OneKore [byte 0x9d] Ecosystem Apex</i></p>");
        return sb.ToString();
    }
}
