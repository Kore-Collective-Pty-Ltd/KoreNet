using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Services;

namespace KoreWorkflow.Fabric.Designer;

public sealed record DefinitionValidation(
    bool Valid,
    IReadOnlyList<string> Errors,
    JsonObject? Normalised,
    string? Digest,
    string? ActionKey,
    IReadOnlyList<string> RuntimeParameters);

/// <summary>
/// Validates a designer definition: an ordered sequence of approval/signing gates followed by exactly one
/// registered, non-financial action. Gates may only add governance: each gate kind the action's descriptor
/// requires must appear with at least the descriptor's quorum, and gate roles always come from the descriptor.
/// </summary>
public static partial class DefinitionValidator
{
    public const int MaxSteps = 10;
    public const int MaxQuorum = 5;

    /// <summary>Actions that cannot be composed into a definition (the designer's own publish action).</summary>
    public static readonly IReadOnlySet<string> NonComposable = new HashSet<string>(StringComparer.Ordinal) { PublishDefinitionAction.ActionKey };

    public static bool IsValidName(string? name) => name is not null && NamePattern().IsMatch(name);

    public static DefinitionValidation Validate(JsonNode? definition, FabricActionRegistry registry, IReadOnlySet<string> enabledActionKeys)
    {
        var errors = new List<string>();
        if (definition is not JsonObject root)
        {
            return Fail("definition must be a JSON object");
        }
        foreach (var (name, _) in root)
        {
            if (name != "steps")
            {
                errors.Add($"unknown definition property '{name}'");
            }
        }
        if (root["steps"] is not JsonArray steps)
        {
            return Fail("definition.steps must be an array");
        }
        if (steps.Count < 2 || steps.Count > MaxSteps)
        {
            errors.Add($"definition must have 2..{MaxSteps} steps (at least one gate, then one action)");
        }

        var gates = new List<(string Type, int Quorum)>();
        JsonObject? actionStep = null;
        var normalisedSteps = new JsonArray();
        for (var i = 0; i < steps.Count; i++)
        {
            if (steps[i] is not JsonObject step || step["type"] is not JsonValue typeNode || typeNode.GetValueKind() != JsonValueKind.String)
            {
                errors.Add($"step {i + 1}: must be an object with a string 'type'");
                continue;
            }
            var type = typeNode.GetValue<string>();
            switch (type)
            {
                case "approval":
                case "signing":
                {
                    if (actionStep is not null)
                    {
                        errors.Add($"step {i + 1}: gates must come before the action");
                    }
                    foreach (var (name, _) in step)
                    {
                        if (name is not ("type" or "quorum"))
                        {
                            errors.Add($"step {i + 1}: unknown gate property '{name}' (gate roles come from the action registry)");
                        }
                    }
                    if (step["quorum"] is not JsonValue q || q.GetValueKind() != JsonValueKind.Number || !q.TryGetValue<int>(out var quorum)
                        || quorum < 1 || quorum > MaxQuorum)
                    {
                        errors.Add($"step {i + 1}: quorum must be an integer 1..{MaxQuorum}");
                        continue;
                    }
                    gates.Add((type, quorum));
                    normalisedSteps.Add(new JsonObject { ["type"] = type, ["quorum"] = quorum });
                    break;
                }
                case "action":
                    if (actionStep is not null)
                    {
                        errors.Add($"step {i + 1}: a definition has exactly one action");
                        continue;
                    }
                    actionStep = step;
                    if (i != steps.Count - 1)
                    {
                        errors.Add($"step {i + 1}: the action must be the last step");
                    }
                    break;
                default:
                    errors.Add($"step {i + 1}: unknown step type '{type}' (approval, signing, action)");
                    break;
            }
        }

        if (gates.Count == 0)
        {
            errors.Add("definition needs at least one approval or signing gate");
        }

        string? actionKey = null;
        var runtimeParameters = new List<string>();
        if (actionStep is null)
        {
            errors.Add("definition needs one action step");
        }
        else
        {
            foreach (var (name, _) in actionStep)
            {
                if (name is not ("type" or "actionKey" or "actionVersion" or "parameters"))
                {
                    errors.Add($"action: unknown property '{name}'");
                }
            }
            actionKey = actionStep["actionKey"] is JsonValue k && k.GetValueKind() == JsonValueKind.String ? k.GetValue<string>() : null;
            var action = actionKey is null ? null : registry.Find(actionKey);
            if (action is null)
            {
                errors.Add($"action: '{actionKey}' is not a registered fabric action");
            }
            else if (NonComposable.Contains(action.Descriptor.Key))
            {
                errors.Add($"action: '{actionKey}' cannot be composed into a definition");
            }
            else if (action.Descriptor.HasFinancialEffect)
            {
                errors.Add($"action: '{actionKey}' declares a financial effect and cannot be used");
            }
            else
            {
                var d = action.Descriptor;
                if (!enabledActionKeys.Contains(d.Key))
                {
                    errors.Add($"action: '{d.Key}' is disabled in the registry");
                }
                if (actionStep["actionVersion"] is { } pinned
                    && (pinned is not JsonValue pv || pv.GetValueKind() != JsonValueKind.Number || !pv.TryGetValue<int>(out var version) || version != d.Version))
                {
                    errors.Add($"action: definition was composed against a different version of '{d.Key}' (registry is v{d.Version})");
                }
                CheckFloor(errors, gates, "approval", d.RequiredApprovals);
                CheckFloor(errors, gates, "signing", d.RequiredSignatures);

                var presets = actionStep["parameters"];
                if (presets is not null and not JsonObject)
                {
                    errors.Add("action: parameters must be an object");
                }
                // Presets may omit required parameters; those are supplied when a run is started.
                var optional = d with { Parameters = d.Parameters.Select(p => p with { Required = false }).ToList() };
                var (normalisedParams, paramError) = FabricActionRegistry.ValidateParameters(optional, presets as JsonObject);
                if (paramError is not null)
                {
                    errors.Add("action: " + paramError);
                }
                else
                {
                    runtimeParameters.AddRange(d.Parameters.Where(p => p.Required && normalisedParams![p.Name] is null).Select(p => p.Name));
                    normalisedSteps.Add(new JsonObject
                    {
                        ["type"] = "action",
                        ["actionKey"] = d.Key,
                        ["actionVersion"] = d.Version,
                        ["parameters"] = normalisedParams,
                    });
                }
            }
        }

        if (errors.Count > 0)
        {
            return new DefinitionValidation(false, errors, null, null, actionKey, runtimeParameters);
        }
        var normalised = new JsonObject { ["steps"] = normalisedSteps };
        return new DefinitionValidation(true, errors, normalised, Digest.Of(normalised), actionKey, runtimeParameters);

        DefinitionValidation Fail(string error) => new(false, [error], null, null, null, []);
    }

    /// <summary>Starting definition for a registry action: the descriptor's own gates (or one approval), then the action.</summary>
    public static JsonObject TemplateFor(FabricActionDescriptor d)
    {
        var steps = new JsonArray();
        if (d.RequiredApprovals > 0 || d.RequiredSignatures == 0)
        {
            steps.Add(new JsonObject { ["type"] = "approval", ["quorum"] = Math.Max(1, d.RequiredApprovals) });
        }
        if (d.RequiredSignatures > 0)
        {
            steps.Add(new JsonObject { ["type"] = "signing", ["quorum"] = d.RequiredSignatures });
        }
        steps.Add(new JsonObject { ["type"] = "action", ["actionKey"] = d.Key, ["parameters"] = new JsonObject() });
        return new JsonObject { ["steps"] = steps };
    }

    private static void CheckFloor(List<string> errors, List<(string Type, int Quorum)> gates, string type, int required)
    {
        if (required == 0)
        {
            return;
        }
        var best = gates.Where(g => g.Type == type).Select(g => g.Quorum).DefaultIfEmpty(0).Max();
        if (best < required)
        {
            errors.Add($"action requires a {type} gate with quorum >= {required}; definition provides {best}");
        }
    }

    [GeneratedRegex(@"^[A-Za-z0-9][A-Za-z0-9 ._:\-]{2,127}$")]
    private static partial Regex NamePattern();
}
