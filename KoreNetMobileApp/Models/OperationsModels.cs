using System.Text.Json.Serialization;

namespace KoreNetMobileApp.Models;

/// <summary>Payment corridor from GET /api/v1/topology/corridors
/// (korenet_infrastructure topology manager — source/destination countries,
/// rails, settlement currencies, status).</summary>
public sealed class CorridorInfo
{
    [JsonPropertyName("corridor_id")] public string Id { get; set; } = string.Empty;
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("source_country")] public string SourceCountry { get; set; } = string.Empty;
    [JsonPropertyName("destination_country")] public string DestinationCountry { get; set; } = string.Empty;
    [JsonPropertyName("source_region")] public string SourceRegion { get; set; } = string.Empty;
    [JsonPropertyName("destination_region")] public string DestinationRegion { get; set; } = string.Empty;
    [JsonPropertyName("status")] public string Status { get; set; } = string.Empty;
    [JsonPropertyName("supported_rails")] public List<string> SupportedRails { get; set; } = new();
    [JsonPropertyName("settlement_currencies")] public List<string> SettlementCurrencies { get; set; } = new();
    [JsonPropertyName("max_transaction_amount")] public decimal MaxTransactionAmount { get; set; }
    [JsonPropertyName("estimated_settlement_time")] public string EstimatedSettlementTime { get; set; } = string.Empty;
    [JsonPropertyName("activated_at")] public string? ActivatedAt { get; set; }

    public string RouteText => $"{SourceCountry} → {DestinationCountry}";
    public string RailsText => SupportedRails.Count > 0 ? string.Join(", ", SupportedRails) : "—";
    public string CurrenciesText => SettlementCurrencies.Count > 0 ? string.Join(", ", SettlementCurrencies) : "—";
}

/// <summary>Pipeline orchestrator dashboard — GET /api/v1/pipeline/dashboard.</summary>
public sealed class PipelineDashboardInfo
{
    [JsonPropertyName("total_executed")] public int TotalExecuted { get; set; }
    [JsonPropertyName("total_succeeded")] public int TotalSucceeded { get; set; }
    [JsonPropertyName("total_failed")] public int TotalFailed { get; set; }
    [JsonPropertyName("success_rate")] public double SuccessRate { get; set; }
    [JsonPropertyName("avg_duration_ms")] public double AvgDurationMs { get; set; }
    [JsonPropertyName("pipeline_steps")] public List<string> PipelineSteps { get; set; } = new();
    [JsonPropertyName("registered_handlers")] public List<string> RegisteredHandlers { get; set; } = new();

    public string SuccessRateText => $"Success rate: {SuccessRate:P1}";
    public string StepsText => PipelineSteps.Count > 0 ? string.Join(" → ", PipelineSteps) : "—";
}

/// <summary>Single pipeline execution — GET /api/v1/pipeline/executions.</summary>
public sealed class PipelineExecutionInfo
{
    [JsonPropertyName("execution_id")] public string ExecutionId { get; set; } = string.Empty;
    [JsonPropertyName("kore_id")] public string KoreId { get; set; } = string.Empty;
    [JsonPropertyName("status")] public string Status { get; set; } = string.Empty;
    [JsonPropertyName("steps")] public List<PipelineStepInfo> Steps { get; set; } = new();
    [JsonPropertyName("started_at")] public string StartedAt { get; set; } = string.Empty;
    [JsonPropertyName("completed_at")] public string CompletedAt { get; set; } = string.Empty;
    [JsonPropertyName("total_duration_ms")] public double TotalDurationMs { get; set; }
    [JsonPropertyName("error")] public string Error { get; set; } = string.Empty;

    public string StepsText => Steps.Count > 0
        ? string.Join(", ", Steps.Select(s => $"{s.Name}:{s.Status}"))
        : "—";
}

public sealed class PipelineStepInfo
{
    [JsonPropertyName("name")] public string Name { get; set; } = string.Empty;
    [JsonPropertyName("status")] public string Status { get; set; } = string.Empty;
    [JsonPropertyName("duration_ms")] public double DurationMs { get; set; }
    [JsonPropertyName("error")] public string Error { get; set; } = string.Empty;
}

/// <summary>Sovereign fleet agent — GET /api/v1/fleet/agents. Agents carry their
/// mission wiring via assigned bots; dispatch itself stays server-side.</summary>
public sealed class FleetAgentInfo
{
    [JsonPropertyName("agent_id")] public string AgentId { get; set; } = string.Empty;
    [JsonPropertyName("agent_name")] public string AgentName { get; set; } = string.Empty;
    [JsonPropertyName("agent_type")] public string AgentType { get; set; } = string.Empty;
    [JsonPropertyName("role")] public string Role { get; set; } = string.Empty;
    [JsonPropertyName("status")] public string Status { get; set; } = string.Empty;
    [JsonPropertyName("armed")] public bool Armed { get; set; }
    [JsonPropertyName("autonomous")] public bool Autonomous { get; set; }
    [JsonPropertyName("assigned_bots")] public List<string> AssignedBots { get; set; } = new();
    [JsonPropertyName("tasks_completed")] public int TasksCompleted { get; set; }
    [JsonPropertyName("uptime_pct")] public double UptimePct { get; set; }
    [JsonPropertyName("last_heartbeat")] public string LastHeartbeat { get; set; } = string.Empty;

    public string MissionsText => AssignedBots.Count > 0
        ? $"Missions/bots: {string.Join(", ", AssignedBots)}"
        : "No bot wiring";
}

/// <summary>Fleet dashboard counters — GET /api/v1/fleet/dashboard.</summary>
public sealed class FleetDashboardInfo
{
    [JsonPropertyName("total_agents")] public int TotalAgents { get; set; }
    [JsonPropertyName("total_bots")] public int TotalBots { get; set; }
    [JsonPropertyName("total_wirings")] public int TotalWirings { get; set; }
    [JsonPropertyName("total_campaigns")] public int TotalCampaigns { get; set; }
    [JsonPropertyName("all_agents_wired")] public bool AllAgentsWired { get; set; }
    [JsonPropertyName("all_autonomous")] public bool AllAutonomous { get; set; }
    [JsonPropertyName("marketing_agent_active")] public bool MarketingAgentActive { get; set; }

    public string SummaryText =>
        $"{TotalAgents} agents · {TotalBots} bots · {TotalCampaigns} campaigns";
}

/// <summary>Marketing campaign — GET /api/v1/fleet/campaigns.</summary>
public sealed class MarketingCampaignInfo
{
    [JsonPropertyName("campaign_id")] public string CampaignId { get; set; } = string.Empty;
    [JsonPropertyName("campaign_name")] public string CampaignName { get; set; } = string.Empty;
    [JsonPropertyName("campaign_type")] public string CampaignType { get; set; } = string.Empty;
    [JsonPropertyName("target_audience")] public string TargetAudience { get; set; } = string.Empty;
    [JsonPropertyName("target_nations")] public List<string> TargetNations { get; set; } = new();
    [JsonPropertyName("channels")] public List<string> Channels { get; set; } = new();
    [JsonPropertyName("status")] public string Status { get; set; } = string.Empty;
    [JsonPropertyName("impressions")] public int Impressions { get; set; }
    [JsonPropertyName("conversions")] public int Conversions { get; set; }
    [JsonPropertyName("budget_usd")] public double BudgetUsd { get; set; }
    [JsonPropertyName("spent_usd")] public double SpentUsd { get; set; }
    [JsonPropertyName("created_at")] public string CreatedAt { get; set; } = string.Empty;

    public string NationsText => TargetNations.Count > 0 ? string.Join(", ", TargetNations) : "—";
    public string ChannelsText => Channels.Count > 0 ? string.Join(", ", Channels) : "—";
    public string BudgetText => $"Budget: ${BudgetUsd:N0} · Spent: ${SpentUsd:N0}";
}
