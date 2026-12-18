using System.Diagnostics;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Exceptions;
using KoreNet.Governance.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.TransactionGate;

/// <summary>
/// Central governance enforcement middleware that wraps any money-moving operation.
/// Ensures no funds move without governance evaluation and settlement release revalidation.
/// </summary>
public sealed class GovernanceEnforcementMiddleware
{
    private readonly ITransactionGovernanceEngine _governanceEngine;
    private readonly ISettlementReleaseGate _releaseGate;
    private readonly ITransactionContextBuilder _contextBuilder;
    private readonly ILogger<GovernanceEnforcementMiddleware> _logger;

    private static readonly ActivitySource ActivitySource = new("KoreNet.Governance.Enforcement");

    public GovernanceEnforcementMiddleware(
        ITransactionGovernanceEngine governanceEngine,
        ISettlementReleaseGate releaseGate,
        ITransactionContextBuilder contextBuilder,
        ILogger<GovernanceEnforcementMiddleware> logger)
    {
        _governanceEngine = governanceEngine;
        _releaseGate = releaseGate;
        _contextBuilder = contextBuilder;
        _logger = logger;
    }

    /// <summary>
    /// Evaluate governance for a transaction before allowing execution.
    /// Throws GovernanceRejectionException if the transaction is not allowed.
    /// </summary>
    public async Task<GovernanceVerdict> EnforceGovernanceAsync(
        string operationType,
        string transactionId,
        string correlationId,
        string currency,
        decimal amount,
        string? sourceVaultId = null,
        string? destinationVaultId = null,
        string? sourceAccountId = null,
        string? destinationAccountId = null,
        string? corridorCode = null,
        string? paymentRail = null,
        string? counterpartyId = null,
        string? counterpartyBic = null,
        string? actorUserId = null,
        string? actorServiceId = null,
        string? channel = null,
        string? sourceSystem = null,
        Dictionary<string, string>? metadata = null,
        CancellationToken cancellationToken = default)
    {
        using var activity = ActivitySource.StartActivity("GovernanceEnforcement");
        activity?.SetTag("transaction.id", transactionId);
        activity?.SetTag("operation.type", operationType);

        var context = await _contextBuilder.BuildAsync(
            operationType, transactionId, correlationId, currency, amount,
            sourceVaultId, destinationVaultId, sourceAccountId, destinationAccountId,
            corridorCode, paymentRail, counterpartyId, counterpartyBic,
            actorUserId, actorServiceId, channel, sourceSystem, metadata,
            cancellationToken);

        var verdict = await _governanceEngine.EvaluateAsync(context, cancellationToken);

        _logger.LogInformation(
            "Governance enforcement for {OperationType} {TransactionId}: {Decision} ({ReasonCode})",
            operationType, transactionId, verdict.Decision, verdict.ReasonCode);

        if (!verdict.Allowed)
        {
            _logger.LogWarning(
                "Governance REJECTED {OperationType} {TransactionId}: {Decision} - {ReasonCode}",
                operationType, transactionId, verdict.Decision, verdict.ReasonCode);
            throw new GovernanceRejectionException(verdict);
        }

        activity?.SetTag("governance.decision", verdict.Decision.ToString());
        return verdict;
    }

    /// <summary>
    /// Evaluate governance for a pre-built TransactionContext.
    /// </summary>
    public async Task<GovernanceVerdict> EnforceGovernanceAsync(
        TransactionContext context,
        CancellationToken cancellationToken = default)
    {
        using var activity = ActivitySource.StartActivity("GovernanceEnforcement");
        activity?.SetTag("transaction.id", context.TransactionId);
        activity?.SetTag("operation.type", context.OperationType);

        var verdict = await _governanceEngine.EvaluateAsync(context, cancellationToken);

        _logger.LogInformation(
            "Governance enforcement for {OperationType} {TransactionId}: {Decision} ({ReasonCode})",
            context.OperationType, context.TransactionId, verdict.Decision, verdict.ReasonCode);

        if (!verdict.Allowed)
        {
            _logger.LogWarning(
                "Governance REJECTED {OperationType} {TransactionId}: {Decision} - {ReasonCode}",
                context.OperationType, context.TransactionId, verdict.Decision, verdict.ReasonCode);
            throw new GovernanceRejectionException(verdict);
        }

        activity?.SetTag("governance.decision", verdict.Decision.ToString());
        return verdict;
    }

    /// <summary>
    /// Revalidate before irreversible settlement release operations.
    /// Throws GovernanceRejectionException if release revalidation fails.
    /// </summary>
    public async Task<GovernanceVerdict> EnforceReleaseGateAsync(
        string operationType,
        string transactionId,
        string correlationId,
        string currency,
        decimal amount,
        string? sourceVaultId = null,
        string? destinationVaultId = null,
        string? counterpartyId = null,
        string? counterpartyBic = null,
        string? paymentRail = null,
        string? actorServiceId = null,
        CancellationToken cancellationToken = default)
    {
        using var activity = ActivitySource.StartActivity("SettlementReleaseEnforcement");
        activity?.SetTag("transaction.id", transactionId);
        activity?.SetTag("operation.type", operationType);

        var context = await _contextBuilder.BuildAsync(
            operationType, transactionId, correlationId, currency, amount,
            sourceVaultId, destinationVaultId, counterpartyId: counterpartyId,
            counterpartyBic: counterpartyBic, paymentRail: paymentRail,
            actorServiceId: actorServiceId,
            cancellationToken: cancellationToken);

        context.IsRevalidation = true;

        var releaseVerdict = await _releaseGate.RevalidateBeforeReleaseAsync(context, cancellationToken);

        _logger.LogInformation(
            "Release gate enforcement for {OperationType} {TransactionId}: {Decision} ({ReasonCode})",
            operationType, transactionId, releaseVerdict.Decision, releaseVerdict.ReasonCode);

        if (!releaseVerdict.Allowed)
        {
            _logger.LogWarning(
                "Release gate REJECTED {OperationType} {TransactionId}: {Decision} - {ReasonCode}",
                operationType, transactionId, releaseVerdict.Decision, releaseVerdict.ReasonCode);
            throw new GovernanceRejectionException(releaseVerdict);
        }

        activity?.SetTag("governance.release.decision", releaseVerdict.Decision.ToString());
        return releaseVerdict;
    }

    /// <summary>
    /// Full governance enforcement: pre-execution evaluation + settlement release gate.
    /// Use this for operations that are both initiated and finalized in a single flow.
    /// </summary>
    public async Task<(GovernanceVerdict PreVerdict, GovernanceVerdict ReleaseVerdict)> EnforceFullPipelineAsync(
        string operationType,
        string transactionId,
        string correlationId,
        string currency,
        decimal amount,
        string? sourceVaultId = null,
        string? destinationVaultId = null,
        string? sourceAccountId = null,
        string? destinationAccountId = null,
        string? corridorCode = null,
        string? paymentRail = null,
        string? counterpartyId = null,
        string? counterpartyBic = null,
        string? actorUserId = null,
        string? actorServiceId = null,
        string? channel = null,
        string? sourceSystem = null,
        Dictionary<string, string>? metadata = null,
        CancellationToken cancellationToken = default)
    {
        // Step 1: Pre-execution governance evaluation
        var preVerdict = await EnforceGovernanceAsync(
            operationType, transactionId, correlationId, currency, amount,
            sourceVaultId, destinationVaultId, sourceAccountId, destinationAccountId,
            corridorCode, paymentRail, counterpartyId, counterpartyBic,
            actorUserId, actorServiceId, channel, sourceSystem, metadata,
            cancellationToken);

        // Step 2: Settlement release revalidation
        var releaseVerdict = await EnforceReleaseGateAsync(
            operationType, transactionId, correlationId, currency, amount,
            sourceVaultId, destinationVaultId, counterpartyId, counterpartyBic,
            paymentRail, actorServiceId, cancellationToken);

        return (preVerdict, releaseVerdict);
    }
}
