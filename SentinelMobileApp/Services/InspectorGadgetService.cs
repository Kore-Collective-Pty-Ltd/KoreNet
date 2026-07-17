using System.Text;

namespace SentinelMobileApp.Services;

public interface IInspectorGadgetService
{
    Task<InspectorAuditPack> GenerateRapidAuditPackAsync(int anomalyHours = 24);
    string BuildMarkdown(InspectorAuditPack pack);
}

public class InspectorGadgetService : IInspectorGadgetService
{
    private readonly IMonitorService _monitorService;
    private readonly ISentinelEventService _sentinelEventService;

    public InspectorGadgetService(IMonitorService monitorService, ISentinelEventService sentinelEventService)
    {
        _monitorService = monitorService;
        _sentinelEventService = sentinelEventService;
    }

    public async Task<InspectorAuditPack> GenerateRapidAuditPackAsync(int anomalyHours = 24)
    {
        var status = await _monitorService.GetStatusAsync();
        var alerts = await _monitorService.GetAlertsAsync();
        var metrics = await _monitorService.GetMetricsAsync();
        var anomalies = await _sentinelEventService.GetAnomaliesAsync(anomalyHours);
        var systemHealth = await _sentinelEventService.GetSystemHealthAsync();

        var criticalAlerts = alerts.Count(a => string.Equals(a.Severity, "Critical", StringComparison.OrdinalIgnoreCase));
        var unresolvedAlerts = alerts.Count(a => a.ResolvedAt == null);
        var severeAnomalies = anomalies.Count(a => a.Severity >= 0.8);

        var riskScore = CalculateRiskScore(criticalAlerts, unresolvedAlerts, severeAnomalies, status, metrics);
        var posture = riskScore >= 70 ? "HIGH RISK" : riskScore >= 40 ? "ELEVATED" : "STABLE";

        var findings = new List<string>
        {
            $"Active alerts: {status.ActiveAlerts}",
            $"Unresolved alerts: {unresolvedAlerts}",
            $"Critical alerts: {criticalAlerts}",
            $"Anomalies ({anomalyHours}h): {anomalies.Count}",
            $"High-severity anomalies: {severeAnomalies}",
            $"System health: {systemHealth.Status}",
            $"Recovery success/fail: {status.TotalRecoveriesSucceeded}/{status.TotalRecoveriesFailed}",
            $"Queue depth: {metrics.CurrentQueueDepth}"
        };

        var recommendations = BuildRecommendations(riskScore, criticalAlerts, severeAnomalies, unresolvedAlerts);

        return new InspectorAuditPack
        {
            CorrelationId = $"INSP-{DateTime.UtcNow:yyyyMMddHHmmss}",
            GeneratedAtUtc = DateTime.UtcNow,
            TimeWindowHours = anomalyHours,
            Posture = posture,
            RiskScore = riskScore,
            Status = status,
            Metrics = metrics,
            Health = systemHealth,
            Alerts = alerts,
            Anomalies = anomalies,
            Findings = findings,
            Recommendations = recommendations
        };
    }

    public string BuildMarkdown(InspectorAuditPack pack)
    {
        var sb = new StringBuilder();
        sb.AppendLine($"# Inspector Gadget Rapid Audit Pack");
        sb.AppendLine();
        sb.AppendLine($"- **Generated (UTC):** {pack.GeneratedAtUtc:yyyy-MM-dd HH:mm:ss}");
        sb.AppendLine($"- **Correlation ID:** {pack.CorrelationId}");
        sb.AppendLine($"- **Window:** Last {pack.TimeWindowHours} hours");
        sb.AppendLine($"- **Posture:** {pack.Posture}");
        sb.AppendLine($"- **Risk Score:** {pack.RiskScore}/100");
        sb.AppendLine();

        sb.AppendLine("## Findings");
        foreach (var finding in pack.Findings)
        {
            sb.AppendLine($"- {finding}");
        }

        sb.AppendLine();
        sb.AppendLine("## Recommended Actions");
        foreach (var recommendation in pack.Recommendations)
        {
            sb.AppendLine($"- {recommendation}");
        }

        sb.AppendLine();
        sb.AppendLine("## Alert Snapshot");
        if (pack.Alerts.Count == 0)
        {
            sb.AppendLine("- No active alerts returned by monitoring service.");
        }
        else
        {
            foreach (var alert in pack.Alerts.Take(10))
            {
                sb.AppendLine($"- [{alert.Severity}] {alert.Condition} | Raised: {alert.RaisedAt:yyyy-MM-dd HH:mm:ss}");
            }
        }

        sb.AppendLine();
        sb.AppendLine("## Anomaly Snapshot");
        if (pack.Anomalies.Count == 0)
        {
            sb.AppendLine("- No anomalies detected for this time window.");
        }
        else
        {
            foreach (var anomaly in pack.Anomalies.Take(10))
            {
                sb.AppendLine($"- {anomaly.Type} | Severity: {anomaly.Severity:F2} | {anomaly.Description}");
            }
        }

        return sb.ToString();
    }

    private static int CalculateRiskScore(
        int criticalAlerts,
        int unresolvedAlerts,
        int severeAnomalies,
        MonitorStatusResponse status,
        MonitorMetricsResponse metrics)
    {
        var score = 0;
        score += criticalAlerts * 20;
        score += Math.Min(unresolvedAlerts, 10) * 5;
        score += severeAnomalies * 10;
        score += status.HealthStatus.Equals("Error", StringComparison.OrdinalIgnoreCase) ? 20 : 0;
        score += status.TotalRecoveriesFailed > status.TotalRecoveriesSucceeded ? 10 : 0;
        score += metrics.CurrentQueueDepth > 500 ? 10 : 0;

        return Math.Clamp(score, 0, 100);
    }

    private static List<string> BuildRecommendations(int riskScore, int criticalAlerts, int severeAnomalies, int unresolvedAlerts)
    {
        var recommendations = new List<string>();

        if (riskScore >= 70)
        {
            recommendations.Add("Escalate to incident bridge and start compliance evidence capture immediately.");
        }

        if (criticalAlerts > 0)
        {
            recommendations.Add("Acknowledge and triage all critical alerts within 5 minutes.");
        }

        if (severeAnomalies > 0)
        {
            recommendations.Add("Run anomaly root-cause investigation and correlate with recent deploys/config changes.");
        }

        if (unresolvedAlerts > 10)
        {
            recommendations.Add("Prioritize unresolved backlog burn-down to reduce operational risk.");
        }

        if (recommendations.Count == 0)
        {
            recommendations.Add("No immediate action required. Continue continuous monitoring and daily review.");
        }

        return recommendations;
    }
}

public class InspectorAuditPack
{
    public string CorrelationId { get; set; } = string.Empty;
    public DateTime GeneratedAtUtc { get; set; }
    public int TimeWindowHours { get; set; }
    public string Posture { get; set; } = string.Empty;
    public int RiskScore { get; set; }
    public MonitorStatusResponse Status { get; set; } = new();
    public MonitorMetricsResponse Metrics { get; set; } = new();
    public SystemHealthResponse Health { get; set; } = new();
    public List<MonitorAlert> Alerts { get; set; } = new();
    public List<SentinelAnomaly> Anomalies { get; set; } = new();
    public List<string> Findings { get; set; } = new();
    public List<string> Recommendations { get; set; } = new();
}