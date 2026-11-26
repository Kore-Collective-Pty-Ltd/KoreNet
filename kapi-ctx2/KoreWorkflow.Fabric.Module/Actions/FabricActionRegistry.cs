using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

namespace KoreWorkflow.Fabric.Actions;

public sealed partial class FabricActionRegistry
{
    private readonly Dictionary<string, IFabricAction> _actions = new(StringComparer.Ordinal);

    public FabricActionRegistry(IEnumerable<IFabricAction> actions)
    {
        foreach (var action in actions)
        {
            Validate(action.Descriptor);
            if (!_actions.TryAdd(action.Descriptor.Key, action))
            {
                throw new InvalidOperationException($"Duplicate fabric action key '{action.Descriptor.Key}'.");
            }
        }
    }

    public IReadOnlyCollection<IFabricAction> All => _actions.Values;

    public IFabricAction? Find(string key) => _actions.GetValueOrDefault(key);

    public static void Validate(FabricActionDescriptor d)
    {
        if (!KeyPattern().IsMatch(d.Key))
        {
            throw new InvalidOperationException($"Invalid action key '{d.Key}'.");
        }
        if (d.HasFinancialEffect)
        {
            throw new InvalidOperationException(
                $"Action '{d.Key}' declares a financial effect; financial execution is gated and cannot be registered in the workflow fabric.");
        }
        if (d.MaxAttempts is < 1 or > 10)
        {
            throw new InvalidOperationException($"Action '{d.Key}' MaxAttempts must be 1..10.");
        }
        if (d.RequiredApprovals is < 0 or > 5 || d.RequiredSignatures is < 0 or > 5)
        {
            throw new InvalidOperationException($"Action '{d.Key}' approval/signature quorum must be 0..5.");
        }
    }

    /// <summary>Validates caller parameters against the descriptor; returns a normalised object or an error.</summary>
    public static (JsonObject? Parameters, string? Error) ValidateParameters(FabricActionDescriptor d, JsonObject? input)
    {
        input ??= [];
        var known = d.Parameters.ToDictionary(p => p.Name, StringComparer.Ordinal);
        foreach (var (name, _) in input)
        {
            if (!known.ContainsKey(name))
            {
                return (null, $"unknown parameter '{name}'");
            }
        }

        var normalised = new JsonObject();
        foreach (var p in d.Parameters)
        {
            var node = input[p.Name];
            if (node is null)
            {
                if (p.Required)
                {
                    return (null, $"parameter '{p.Name}' is required");
                }
                continue;
            }
            if (node is not JsonValue value || !Matches(p.Type, value.GetValueKind()))
            {
                return (null, $"parameter '{p.Name}' must be of type {p.Type}");
            }
            if (p.Type == "string" && value.GetValue<string>().Length > p.MaxLength)
            {
                return (null, $"parameter '{p.Name}' exceeds {p.MaxLength} characters");
            }
            normalised[p.Name] = node.DeepClone();
        }
        return (normalised, null);
    }

    private static bool Matches(string type, JsonValueKind kind) => type switch
    {
        "string" => kind == JsonValueKind.String,
        "number" => kind == JsonValueKind.Number,
        "boolean" => kind is JsonValueKind.True or JsonValueKind.False,
        _ => throw new InvalidOperationException($"Unsupported parameter type '{type}'."),
    };

    [GeneratedRegex("^[a-z][a-z0-9]*(\\.[a-z][a-z0-9-]*){1,4}$")]
    private static partial Regex KeyPattern();
}
