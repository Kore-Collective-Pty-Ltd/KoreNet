using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services;

public sealed class PolicyDecisionService : IPolicyDecisionService
{
    private readonly IPolicyRuleSource _ruleSource;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<PolicyDecisionService> _logger;
    private readonly TimeProvider _timeProvider;

    public PolicyDecisionService(
        IPolicyRuleSource ruleSource,
        IAuditTrail auditTrail,
        ILogger<PolicyDecisionService> logger,
        TimeProvider? timeProvider = null)
    {
        _ruleSource = ruleSource;
        _auditTrail = auditTrail;
        _logger = logger;
        _timeProvider = timeProvider ?? TimeProvider.System;
    }

    public Task<UnifiedPolicyDecision> EvaluateAsync(
        UnifiedPolicyRequest request,
        CancellationToken cancellationToken = default) =>
        DecideAsync(request, false, cancellationToken);

    public Task<UnifiedPolicyDecision> SimulateAsync(
        UnifiedPolicyRequest request,
        CancellationToken cancellationToken = default) =>
        DecideAsync(request, true, cancellationToken);

    private async Task<UnifiedPolicyDecision> DecideAsync(
        UnifiedPolicyRequest request,
        bool isSimulation,
        CancellationToken cancellationToken)
    {
        ValidateRequest(request);
        IReadOnlyList<UnifiedPolicyRule> rules;
        var sourceUnavailable = false;
        try
        {
            rules = await _ruleSource.GetRulesAsync(
                request.PolicyId,
                request.PolicyVersion,
                cancellationToken);
        }
        catch (Exception exception)
        {
            sourceUnavailable = true;
            _logger.LogError(exception, "Policy source unavailable for {PolicyId} v{PolicyVersion}",
                request.PolicyId, request.PolicyVersion);
            rules = [];
        }

        var orderedRules = rules
            .Where(rule => rule.PolicyId == request.PolicyId && rule.PolicyVersion == request.PolicyVersion)
            .OrderBy(rule => rule.Priority)
            .ThenBy(rule => rule.RuleId, StringComparer.Ordinal)
            .ToArray();
        ValidateRules(orderedRules);

        var lineage = orderedRules.Select(rule => new UnifiedPolicyRuleLineage
        {
            RuleId = rule.RuleId,
            Effect = rule.Effect,
            Matched = Matches(rule, request.Attributes),
            RuleSha256 = HashCanonical(rule)
        }).ToArray();

        var matchedDeny = orderedRules
            .Where((rule, index) => rule.Effect == UnifiedPolicyEffect.Deny && lineage[index].Matched)
            .ToArray();
        var matchedPermit = orderedRules
            .Where((rule, index) => rule.Effect == UnifiedPolicyEffect.Permit && lineage[index].Matched)
            .ToArray();

        var effect = matchedDeny.Length > 0 || matchedPermit.Length == 0
            ? UnifiedPolicyEffect.Deny
            : UnifiedPolicyEffect.Permit;
        var reason = matchedDeny.Length > 0
            ? $"DENY_OVERRIDE:{matchedDeny[0].RuleId}"
            : matchedPermit.Length == 0
                ? sourceUnavailable
                    ? "POLICY_SOURCE_UNAVAILABLE"
                    : orderedRules.Length == 0 ? "POLICY_NOT_FOUND" : "NO_PERMIT_RULE_MATCHED"
                : "PERMIT_RULE_MATCHED";
        var obligations = effect == UnifiedPolicyEffect.Permit
            ? matchedPermit.SelectMany(rule => rule.Obligations)
                .GroupBy(obligation => obligation.Id, StringComparer.Ordinal)
                .Select(group => group.First())
                .OrderBy(obligation => obligation.Id, StringComparer.Ordinal)
                .ToArray()
            : Array.Empty<UnifiedPolicyObligation>();
        var lineageHash = HashCanonical(new
        {
            request.PolicyId,
            request.PolicyVersion,
            Rules = lineage,
            Effect = effect.ToString(),
            reason,
            Obligations = obligations
        });
        var decision = new UnifiedPolicyDecision
        {
            EventType = "policy.decision.evaluated",
            TimestampUtc = _timeProvider.GetUtcNow().UtcDateTime,
            CorrelationId = request.CorrelationId,
            CausationId = request.CausationId,
            PolicyId = request.PolicyId,
            PolicyVersion = request.PolicyVersion,
            Effect = effect,
            Reason = reason,
            IsSimulation = isSimulation,
            LineageSha256 = lineageHash,
            RuleLineage = lineage,
            Obligations = obligations
        };

        await _auditTrail.LogAsync("policy_decision_evaluated", new
        {
            decision.EventType,
            decision.TimestampUtc,
            decision.CorrelationId,
            decision.CausationId,
            decision.PolicyId,
            decision.PolicyVersion,
            Effect = decision.Effect.ToString(),
            decision.Reason,
            decision.IsSimulation,
            decision.LineageSha256,
            SubjectKoreIdSha256 = Sha256(request.SubjectKoreId),
            ActionSha256 = Sha256(request.Action)
        });
        return decision;
    }

    private static bool Matches(
        UnifiedPolicyRule rule,
        IReadOnlyDictionary<string, string> attributes) =>
        rule.Conditions.All(condition => MatchCondition(condition, attributes));

    private static bool MatchCondition(
        UnifiedPolicyCondition condition,
        IReadOnlyDictionary<string, string> attributes)
    {
        var exists = attributes.TryGetValue(condition.Attribute, out var actual);
        return condition.Operator switch
        {
            UnifiedPolicyOperator.Exists => exists,
            UnifiedPolicyOperator.Equals => exists && condition.Values.Count == 1
                && string.Equals(actual, condition.Values[0], StringComparison.Ordinal),
            UnifiedPolicyOperator.NotEquals => exists && condition.Values.Count == 1
                && !string.Equals(actual, condition.Values[0], StringComparison.Ordinal),
            UnifiedPolicyOperator.In => exists && condition.Values.Contains(actual!, StringComparer.Ordinal),
            _ => false
        };
    }

    private static void ValidateRequest(UnifiedPolicyRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        if (string.IsNullOrWhiteSpace(request.PolicyId) || request.PolicyVersion < 1 ||
            string.IsNullOrWhiteSpace(request.CorrelationId) || string.IsNullOrWhiteSpace(request.CausationId) ||
            string.IsNullOrWhiteSpace(request.SubjectKoreId) || string.IsNullOrWhiteSpace(request.Action))
        {
            throw new ArgumentException("Policy request identity, version, correlation, causation, subject and action are required");
        }
    }

    private static void ValidateRules(IReadOnlyCollection<UnifiedPolicyRule> rules)
    {
        if (rules.GroupBy(rule => rule.RuleId, StringComparer.Ordinal).Any(group => group.Count() > 1))
            throw new InvalidOperationException("Policy contains duplicate rule IDs");
        foreach (var rule in rules)
        {
            if (string.IsNullOrWhiteSpace(rule.RuleId) || rule.Priority < 0 || rule.Conditions.Count == 0)
                throw new InvalidOperationException("Policy rule ID, non-negative priority and conditions are required");
            foreach (var condition in rule.Conditions)
            {
                if (string.IsNullOrWhiteSpace(condition.Attribute) ||
                    (condition.Operator is UnifiedPolicyOperator.Equals or UnifiedPolicyOperator.NotEquals && condition.Values.Count != 1) ||
                    (condition.Operator == UnifiedPolicyOperator.In && condition.Values.Count == 0))
                    throw new InvalidOperationException($"Policy rule {rule.RuleId} contains an invalid condition");
            }
        }
    }

    private static string HashCanonical(object value)
    {
        using var document = JsonDocument.Parse(JsonSerializer.Serialize(value));
        return Sha256(Canonicalize(document.RootElement));
    }

    private static string Canonicalize(JsonElement element) => element.ValueKind switch
    {
        JsonValueKind.Object => "{" + string.Join(",", element.EnumerateObject()
            .OrderBy(property => property.Name, StringComparer.Ordinal)
            .Select(property => $"{JsonSerializer.Serialize(property.Name)}:{Canonicalize(property.Value)}")) + "}",
        JsonValueKind.Array => "[" + string.Join(",", element.EnumerateArray().Select(Canonicalize)) + "]",
        JsonValueKind.String => JsonSerializer.Serialize(element.GetString()),
        JsonValueKind.Number => element.GetRawText(),
        JsonValueKind.True => "true",
        JsonValueKind.False => "false",
        JsonValueKind.Null => "null",
        _ => throw new InvalidOperationException($"Unsupported policy lineage value {element.ValueKind}")
    };

    private static string Sha256(string value) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();
}