using System.Text.Json;
using System.Text.Json.Nodes;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Engines;

/// <summary>
/// Policy-as-Code engine (§31). Policies are versioned data:
///   { all: [{path, op, value}] } → decision when ALL conditions match.
/// Decision precedence: DENY &gt; REQUIRE_REMEDIATION &gt; REQUIRE_APPROVAL &gt; ALLOW.
/// Ops: eq | neq | in | contains | exists | gte | lte | truthy.
/// </summary>
public class PolicyEngine
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);
    private static readonly Dictionary<string, int> Precedence = new()
    {
        ["ALLOW"] = 0, ["REQUIRE_APPROVAL"] = 1, ["REQUIRE_REMEDIATION"] = 2, ["DENY"] = 3
    };

    public PolicyOutcome Evaluate(IEnumerable<PolicyEntity> policies, string phase,
        IReadOnlyDictionary<string, JsonNode?> context)
    {
        var outcome = new PolicyOutcome();
        foreach (var policy in policies.Where(p => p.Enabled
                     && string.Equals(p.Phase, phase, StringComparison.OrdinalIgnoreCase)))
        {
            if (!Matches(policy.RuleJson, context)) continue;
            outcome.MatchedPolicies.Add(new PolicyMatch
            {
                PolicyKey = policy.PolicyKey,
                Decision = policy.Decision,
                Reason = policy.Reason,
                Severity = policy.Severity
            });
        }

        foreach (var match in outcome.MatchedPolicies)
            if (Precedence[match.Decision] > Precedence[outcome.Decision])
                outcome.Decision = match.Decision;

        outcome.Blocking = outcome.Decision is "DENY" or "REQUIRE_REMEDIATION";
        return outcome;
    }

    private static bool Matches(string ruleJson, IReadOnlyDictionary<string, JsonNode?> context)
    {
        JsonObject rule;
        try { rule = JsonNode.Parse(ruleJson) as JsonObject ?? new JsonObject(); }
        catch { return false; }
        var all = rule["all"] as JsonArray;
        if (all is null || all.Count == 0) return false;
        foreach (var cond in all)
        {
            if (cond is not JsonObject c) return false;
            var path = c["path"]?.GetValue<string>();
            var op = c["op"]?.GetValue<string>() ?? "eq";
            var expected = c["value"];
            if (path is null || !ConditionHolds(path, op, expected, context))
                return false;
        }
        return true;
    }

    private static bool ConditionHolds(string path, string op, JsonNode? expected,
        IReadOnlyDictionary<string, JsonNode?> context)
    {
        context.TryGetValue(path, out var actual);
        return op switch
        {
            "exists" => actual is not null,
            "truthy" => IsTruthy(actual),
            "eq" => JsonEquals(actual, expected),
            "neq" => !JsonEquals(actual, expected),
            "in" => expected is JsonArray arr && arr.Any(x => JsonEquals(actual, x)),
            "contains" => actual is JsonArray a && a.Any(x => JsonEquals(x, expected)),
            "gte" => ToDouble(actual) is double av && ToDouble(expected) is double ev && av >= ev,
            "lte" => ToDouble(actual) is double av2 && ToDouble(expected) is double ev2 && av2 <= ev2,
            _ => false
        };
    }

    private static bool JsonEquals(JsonNode? a, JsonNode? b)
    {
        if (a is null || b is null) return a is null && b is null;
        if (a is JsonValue va && b is JsonValue vb)
        {
            if (va.TryGetValue<string>(out var sa) && vb.TryGetValue<string>(out var sb))
                return string.Equals(sa, sb, StringComparison.OrdinalIgnoreCase);
        }
        return JsonNode.DeepEquals(a, b);
    }

    private static bool IsTruthy(JsonNode? n) => n switch
    {
        null => false,
        JsonValue v when v.TryGetValue<bool>(out var b) => b,
        JsonValue v when v.TryGetValue<string>(out var s) => !string.IsNullOrEmpty(s)
            && !string.Equals(s, "false", StringComparison.OrdinalIgnoreCase),
        JsonValue v when v.TryGetValue<int>(out var i) => i != 0,
        _ => true
    };

    private static double? ToDouble(JsonNode? n) => n switch
    {
        null => null,
        JsonValue v when v.TryGetValue<double>(out var d) => d,
        JsonValue v when v.TryGetValue<int>(out var i) => i,
        JsonValue v when v.TryGetValue<string>(out var s) && double.TryParse(s, out var d2) => d2,
        _ => null
    };

    /// <summary>Flatten an evaluation payload into dotted-path context.</summary>
    public static Dictionary<string, JsonNode?> Flatten(JsonNode? node, string prefix = "")
    {
        var map = new Dictionary<string, JsonNode?>(StringComparer.OrdinalIgnoreCase);
        if (node is JsonObject obj)
        {
            foreach (var kv in obj)
            {
                var path = string.IsNullOrEmpty(prefix) ? kv.Key : $"{prefix}.{kv.Key}";
                map[path] = kv.Value;
                foreach (var inner in Flatten(kv.Value, path))
                    map.TryAdd(inner.Key, inner.Value);
            }
        }
        return map;
    }
}
