using BRYAN.Module.Models;
using System.Collections.Concurrent;

namespace BRYAN.Module.Services;

public sealed class RiskScoringEngine : IRiskScoringEngine
{
    private readonly ILogger<RiskScoringEngine> _logger;
    private readonly ConcurrentDictionary<string, List<RiskScore>> _scoreHistory = new();

    // High-risk corridors — FATF grey/blacklist countries
    private static readonly HashSet<string> HighRiskCorridors = new(StringComparer.OrdinalIgnoreCase)
    {
        "IR", "KP", "SY", "MM", "RU", "BY", "CU", "VE", "AF"
    };

    public RiskScoringEngine(ILogger<RiskScoringEngine> logger) => _logger = logger;

    public Task<RiskScore> ScoreAsync(RiskAssessmentRequest request, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        var factors = new List<string>();
        decimal score = 10.00m; // baseline low risk

        // Corridor risk
        if (!string.IsNullOrEmpty(request.Corridor))
        {
            var parts = request.Corridor.Split('-');
            if (parts.Any(p => HighRiskCorridors.Contains(p)))
            {
                score += 40;
                factors.Add("HIGH_RISK_CORRIDOR");
            }
        }

        // Amount-based risk
        if (request.TransactionAmount.HasValue)
        {
            if (request.TransactionAmount >= 1_000_000) { score += 15; factors.Add("LARGE_TRANSACTION"); }
            if (request.TransactionAmount >= 10_000_000) { score += 20; factors.Add("VERY_LARGE_TRANSACTION"); }
        }

        // Fraud context
        if (request.RiskContext.Equals("FRAUD", StringComparison.OrdinalIgnoreCase))
        {
            score += 30;
            factors.Add("FRAUD_CONTEXT_ACTIVE");
        }

        // Context additional factors
        if (request.AdditionalFactors.ContainsKey("PEP") && request.AdditionalFactors["PEP"] == "true")
        { score += 20; factors.Add("PEP_IDENTIFIED"); }

        if (request.AdditionalFactors.ContainsKey("SANCTIONS") && request.AdditionalFactors["SANCTIONS"] == "true")
        { score = 100; factors.Add("SANCTIONS_HIT"); }

        score = Math.Min(score, 100);

        var band = score switch
        {
            >= 90 => "BLOCKED",
            >= 70 => "CRITICAL",
            >= 50 => "HIGH",
            >= 30 => "MEDIUM",
            _ => "LOW"
        };

        var recommendation = band switch
        {
            "BLOCKED" => "REJECT immediately. Do not process. File SAR.",
            "CRITICAL" => "Escalate to compliance. Manual review mandatory before any action.",
            "HIGH" => "Enhanced due diligence required. Flag for compliance review.",
            "MEDIUM" => "Standard KYC checks required. Apply enhanced monitoring.",
            _ => "Standard processing. Continue with normal controls."
        };

        var riskScore = new RiskScore
        {
            RequestId = request.RequestId,
            EntityId = request.EntityId,
            Score = Math.Round(score, 2),
            RiskBand = band,
            RiskFactors = factors.ToArray(),
            Recommendation = recommendation,
            CorrelationId = correlationId,
            ScoredAt = DateTimeOffset.UtcNow
        };

        _scoreHistory.AddOrUpdate(request.EntityId,
            _ => new List<RiskScore> { riskScore },
            (_, list) => { list.Add(riskScore); return list; });

        _logger.LogInformation("{\"event\":\"bryan.risk.scored\",\"correlationId\":\"{CorrelationId}\",\"entityId\":\"{EntityId}\",\"score\":{Score},\"band\":\"{Band}\",\"factors\":{FactorCount},\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, request.EntityId, score, band, factors.Count, DateTimeOffset.UtcNow);

        return Task.FromResult(riskScore);
    }

    public Task<IReadOnlyList<RiskScore>> GetRecentScoresAsync(string entityId, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<RiskScore>>(
            _scoreHistory.TryGetValue(entityId, out var list) ? list.TakeLast(20).ToList() : []);
}

public sealed class DecisionEngine : IDecisionEngine
{
    private readonly ILogger<DecisionEngine> _logger;

    public DecisionEngine(ILogger<DecisionEngine> logger) => _logger = logger;

    public Task<DecisionOutcome> DecideAsync(DecisionRequest request, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        var riskBand = request.RiskBand ?? "LOW";
        var riskScore = request.RiskScore ?? 0;

        string outcome;
        string reason;
        string[] actions;

        if (riskBand == "BLOCKED" || riskScore >= 90)
        {
            outcome = "REJECTED";
            reason = "Sanctions or compliance block. Automatic rejection mandated.";
            actions = ["FILE_SAR", "FREEZE_ENTITY", "NOTIFY_COMPLIANCE", "PUBLISH_KORENET_COMPLIANCE_ERROR"];
        }
        else if (riskBand == "CRITICAL" || riskScore >= 70)
        {
            outcome = "ESCALATED";
            reason = "Critical risk score. Manual compliance review required.";
            actions = ["ASSIGN_COMPLIANCE_OFFICER", "HOLD_TRANSACTION", "ENHANCED_KYC"];
        }
        else if (riskBand == "HIGH" || riskScore >= 50)
        {
            outcome = "DEFERRED";
            reason = "High risk. Enhanced due diligence check required before release.";
            actions = ["ENHANCED_KYC", "REQUEST_ADDITIONAL_DOCS", "ENHANCED_MONITORING"];
        }
        else
        {
            outcome = "APPROVED";
            reason = "Risk within acceptable parameters. Standard controls apply.";
            actions = ["APPLY_MONITORING", "LOG_TRANSACTION"];
        }

        var decision = new DecisionOutcome
        {
            DecisionId = request.DecisionId,
            Outcome = outcome,
            Reason = reason,
            RequiredActions = actions,
            CorrelationId = correlationId,
            DecidedAt = DateTimeOffset.UtcNow
        };

        _logger.LogInformation("{\"event\":\"bryan.decision.made\",\"correlationId\":\"{CorrelationId}\",\"decisionId\":\"{DecisionId}\",\"outcome\":\"{Outcome}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, request.DecisionId, outcome, DateTimeOffset.UtcNow);

        return Task.FromResult(decision);
    }
}

public sealed class SystemIntelligenceService : ISystemIntelligenceService
{
    private readonly ILogger<SystemIntelligenceService> _logger;

    public SystemIntelligenceService(ILogger<SystemIntelligenceService> logger) => _logger = logger;

    public Task<IntelligenceResponse> QueryAsync(IntelligenceQuery query, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");

        // Rule-based domain intelligence
        var (analysis, recommendations, confidence) = query.Domain.ToUpperInvariant() switch
        {
            "SETTLEMENT" => (
                "Settlement health: Monitor batch windows for aging items >T+2. Escalate corridors with liquidity gaps.",
                new[] { "Prioritise high-value settlement instructions", "Monitor ACB corridor liquidity", "Trigger GRU rebalancing if reserve drops below 80%" },
                "HIGH"),
            "LIQUIDITY" => (
                "Liquidity position requires continuous oracle monitoring from AFRA for reserve backing levels.",
                new[] { "Review corridor liquidity via ACB module", "Submit reserve backing contributions to GRU", "Alert if any corridor drops below $10M liquidity" },
                "HIGH"),
            "COMPLIANCE" => (
                "Compliance posture: ensure all transactions screened against OFAC, EU, UN consolidated lists.",
                new[] { "Re-run PEP/Sanctions screening on high-risk corridors", "Review FATF grey-list exposures", "Submit compliance report to Treaty module" },
                "MEDIUM"),
            "ROUTING" => (
                "Routing intelligence: distribute across RailSync corridors based on cost, speed, and risk profile.",
                new[] { "Prefer ACB routing for intra-African corridors", "Use SATOSHI rails for cross-border > $100K", "Flag corridors with >24h settlement latency" },
                "HIGH"),
            _ => (
                $"Domain '{query.Domain}' analysis: general operational intelligence available. Consult specific domain modules.",
                new[] { "Review KoreNet SITREP for full operational picture" },
                "LOW")
        };

        var response = new IntelligenceResponse
        {
            QueryId = query.QueryId,
            Domain = query.Domain,
            Analysis = analysis,
            Recommendations = recommendations,
            Confidence = confidence,
            CorrelationId = correlationId,
            GeneratedAt = DateTimeOffset.UtcNow
        };

        _logger.LogInformation("{\"event\":\"bryan.intelligence.response\",\"correlationId\":\"{CorrelationId}\",\"queryId\":\"{QueryId}\",\"domain\":\"{Domain}\",\"confidence\":\"{Confidence}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, query.QueryId, query.Domain, confidence, DateTimeOffset.UtcNow);

        return Task.FromResult(response);
    }
}

public sealed class AiOrchestrationService : IAiOrchestrationService
{
    private readonly ISystemIntelligenceService _intelligence;

    public AiOrchestrationService(ISystemIntelligenceService intelligence) => _intelligence = intelligence;

    public Task<IntelligenceResponse> OrchestrateAsync(IntelligenceQuery query, CancellationToken ct) =>
        _intelligence.QueryAsync(query, ct);
}
