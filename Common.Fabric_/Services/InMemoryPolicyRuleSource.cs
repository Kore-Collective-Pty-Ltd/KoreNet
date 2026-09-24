using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric.Services;

public sealed class InMemoryPolicyRuleSource : IPolicyRuleSource
{
    private readonly IReadOnlyDictionary<(string PolicyId, int Version), IReadOnlyList<UnifiedPolicyRule>> _rules;

    public InMemoryPolicyRuleSource(IEnumerable<UnifiedPolicyRule> rules)
    {
        ArgumentNullException.ThrowIfNull(rules);
        var materialized = rules.ToArray();
        var duplicate = materialized
            .GroupBy(rule => (rule.PolicyId, rule.PolicyVersion, rule.RuleId))
            .FirstOrDefault(group => group.Count() > 1);
        if (duplicate is not null)
            throw new InvalidOperationException(
                $"Duplicate policy rule {duplicate.Key.PolicyId} v{duplicate.Key.PolicyVersion}/{duplicate.Key.RuleId}");

        _rules = materialized
            .GroupBy(rule => (rule.PolicyId, rule.PolicyVersion))
            .ToDictionary(
                group => group.Key,
                group => (IReadOnlyList<UnifiedPolicyRule>)group
                    .OrderBy(rule => rule.Priority)
                    .ThenBy(rule => rule.RuleId, StringComparer.Ordinal)
                    .ToArray());
    }

    public Task<IReadOnlyList<UnifiedPolicyRule>> GetRulesAsync(
        string policyId,
        int policyVersion,
        CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        return Task.FromResult(
            _rules.TryGetValue((policyId, policyVersion), out var rules)
                ? rules
                : (IReadOnlyList<UnifiedPolicyRule>)Array.Empty<UnifiedPolicyRule>());
    }
}

public static class PolicyDecisionServiceCollectionExtensions
{
    public static IServiceCollection AddUnifiedPolicyDecisionService(
        this IServiceCollection services,
        IEnumerable<UnifiedPolicyRule> rules)
    {
        ArgumentNullException.ThrowIfNull(services);
        var source = new InMemoryPolicyRuleSource(rules);
        services.AddSingleton<IPolicyRuleSource>(source);
        services.AddScoped<IPolicyDecisionService, PolicyDecisionService>();
        return services;
    }
}