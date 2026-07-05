namespace KoreNet.Governance.Contracts;

/// <summary>
/// System-level intervention actions available to omega layers and governance engine
/// for emergency operations (pipeline suspension, vault freeze, corridor pause, etc.).
/// </summary>
public interface ISystemIntervention
{
    /// <summary>Suspend the entire transaction pipeline.</summary>
    Task SuspendTransactionPipelineAsync(string reason, string correlationId, CancellationToken cancellationToken = default);

    /// <summary>Freeze a specific vault to prevent any movement.</summary>
    Task FreezeVaultAsync(string vaultId, string reason, string correlationId, CancellationToken cancellationToken = default);

    /// <summary>Pause a specific corridor to prevent transactions.</summary>
    Task PauseCorridorAsync(string corridorCode, string reason, string correlationId, CancellationToken cancellationToken = default);

    /// <summary>Trigger emergency liquidity operations.</summary>
    Task TriggerEmergencyLiquidityAsync(string reason, string correlationId, CancellationToken cancellationToken = default);

    /// <summary>Escalate to Sentinel for investigation and potential KRPT trigger.</summary>
    Task EscalateToSentinelAsync(string reason, string correlationId, CancellationToken cancellationToken = default);
}
