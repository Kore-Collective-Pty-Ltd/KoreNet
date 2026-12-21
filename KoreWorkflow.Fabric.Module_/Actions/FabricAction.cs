using System.Text.Json;
using System.Text.Json.Nodes;

namespace KoreWorkflow.Fabric.Actions;

public sealed record FabricActionDescriptor
{
    public required string Key { get; init; }
    public int Version { get; init; } = 1;
    public required string DisplayName { get; init; }
    public required string Description { get; init; }
    public required string Category { get; init; }
    public string InitiatorRole { get; init; } = FabricRoles.Operator;
    public int RequiredApprovals { get; init; }
    public string ApproverRole { get; init; } = FabricRoles.Approver;
    public int RequiredSignatures { get; init; }
    public string SignerRole { get; init; } = FabricRoles.Signer;
    public int MaxAttempts { get; init; } = 3;
    public TimeSpan InitialBackoff { get; init; } = TimeSpan.FromMilliseconds(500);
    public IReadOnlyList<FabricParameter> Parameters { get; init; } = [];

    /// <summary>
    /// Financial-effect actions (fund movement, settlement, ledger/vault state, bank instructions)
    /// are never executable through the fabric; the registry refuses to register them.
    /// </summary>
    public bool HasFinancialEffect { get; init; }
}

public sealed record FabricParameter(string Name, string Type, bool Required, string Description, int MaxLength = 2048);

public static class FabricRoles
{
    public const string Operator = "workflow.operator";
    public const string Approver = "workflow.approver";
    public const string Signer = "workflow.signer";
    public const string Admin = "workflow.admin";
}

public sealed class FabricActionContext
{
    public required Guid RunId { get; init; }
    public required string TenantId { get; init; }
    public required string CorrelationId { get; init; }
    public required string InitiatedBy { get; init; }
    public required int Attempt { get; init; }
    public required JsonObject Parameters { get; init; }
    public required IServiceProvider Services { get; init; }

    public string GetString(string name) =>
        Parameters[name]?.GetValue<string>() ?? throw new FabricActionException($"parameter '{name}' is required", permanent: true);
}

public enum FabricActionOutcome
{
    Succeeded,
    TransientFailure,
    PermanentFailure,
}

public sealed record FabricActionResult(FabricActionOutcome Outcome, JsonObject? Output, string? Error)
{
    public static FabricActionResult Success(JsonObject output) => new(FabricActionOutcome.Succeeded, output, null);
    public static FabricActionResult Transient(string error) => new(FabricActionOutcome.TransientFailure, null, error);
    public static FabricActionResult Permanent(string error) => new(FabricActionOutcome.PermanentFailure, null, error);
}

public sealed class FabricActionException(string message, bool permanent) : Exception(message)
{
    public bool Permanent { get; } = permanent;
}

public interface IFabricAction
{
    FabricActionDescriptor Descriptor { get; }
    Task<FabricActionResult> ExecuteAsync(FabricActionContext context, CancellationToken cancellationToken);
}

public static class FabricJson
{
    public static readonly JsonSerializerOptions Options = new(JsonSerializerDefaults.Web)
    {
        WriteIndented = false,
    };
}
