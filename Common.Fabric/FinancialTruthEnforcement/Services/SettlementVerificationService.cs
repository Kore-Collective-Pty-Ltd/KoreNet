// SettlementVerificationService.cs
// Version 777.7.7 - Survivable Financial Operating System
// Phase 2: Financial Truth Enforcement - Settlement Verification
// Funds must NOT be marked as "credited", "posted", or "available" until PASA rails have actually crossed the node desk

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Common.Fabric.FinancialTruthEnforcement.Models;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.SettlementTruth;
using SettlementStatus = Common.Fabric.FinancialTruthEnforcement.Models.SettlementStatus;
using System.Security.Cryptography;

namespace Common.Fabric.FinancialTruthEnforcement.Services;

public class SettlementVerificationService : ISettlementVerificationService
{
    private readonly ILogger<SettlementVerificationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ITripleAuditService _tripleAudit;
    private readonly ILickSigner _lickSigner;
    private readonly INodeDeskVerificationService _nodeDeskVerification;
    private const string VERSION = "777.7.7";

    public SettlementVerificationService(
        ILogger<SettlementVerificationService> logger,
        IAuditTrail auditTrail,
        ITripleAuditService tripleAudit,
        ILickSigner lickSigner,
        INodeDeskVerificationService nodeDeskVerification)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _tripleAudit = tripleAudit;
        _lickSigner = lickSigner;
        _nodeDeskVerification = nodeDeskVerification;
    }

    public async Task<SettlementVerification> VerifySettlementAsync(string transactionId, CancellationToken ct = default)
    {
        var verificationId = Guid.NewGuid().ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{VerificationId}] Starting settlement verification for transaction {TransactionId}", verificationId, transactionId);

        var verification = new SettlementVerification
        {
            VerificationId = verificationId,
            TransactionId = transactionId,
            InitiatedAt = DateTime.UtcNow
        };

        try
        {
            verification.VerificationSteps.Add($"[{DateTime.UtcNow:HH:mm:ss.fff}] Settlement verification initiated");

            var railInfo = await DetermineSettlementRailAsync(transactionId, ct);
            verification.Rail = railInfo.Rail;
            verification.Amount = railInfo.Amount;
            verification.Currency = railInfo.Currency;
            verification.SourceAccount = railInfo.SourceAccount;
            verification.DestinationAccount = railInfo.DestinationAccount;
            verification.VerificationSteps.Add($"[{DateTime.UtcNow:HH:mm:ss.fff}] Settlement rail determined: {verification.Rail}");

            var railStatus = await CheckRailSettlementStatusAsync(transactionId, verification.Rail, ct);
            verification.Status = railStatus;
            verification.VerificationSteps.Add($"[{DateTime.UtcNow:HH:mm:ss.fff}] Rail settlement status: {railStatus}");

            if (verification.Rail == SettlementRail.PASA || verification.Rail == SettlementRail.RTGS)
            {
                verification.PASARailCrossed = await VerifyPASARailCrossingAsync(transactionId, ct);
                if (verification.PASARailCrossed)
                {
                    verification.PASACrossingTime = DateTime.UtcNow;
                    verification.VerificationSteps.Add($"[{DateTime.UtcNow:HH:mm:ss.fff}] PASA rail crossing CONFIRMED");
                }
                else
                {
                    verification.VerificationSteps.Add($"[{DateTime.UtcNow:HH:mm:ss.fff}] PASA rail crossing NOT YET CONFIRMED - funds NOT available");
                    verification.Status = SettlementStatus.Pending;
                }
            }

            var nodeDeskConfirmed = await VerifyNodeDeskConfirmationAsync(transactionId, ct);
            if (nodeDeskConfirmed)
            {
                verification.NodeDeskConfirmation = $"NODEDESK-{verificationId}-CONFIRMED";
                verification.VerificationSteps.Add($"[{DateTime.UtcNow:HH:mm:ss.fff}] Node desk confirmation received");
            }
            else
            {
                verification.VerificationSteps.Add($"[{DateTime.UtcNow:HH:mm:ss.fff}] Node desk confirmation PENDING - funds NOT available");
                verification.Status = SettlementStatus.Pending;
            }

            if (verification.Status == SettlementStatus.Settled)
            {
                verification.SettledAt = DateTime.UtcNow;
                verification.VerifiedAt = DateTime.UtcNow;
                verification.SettlementReference = $"SETTLE-{verificationId}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            }

            await _auditTrail.LogAsync($"[{verificationId}] Settlement verification completed: Status={verification.Status}, PASACrossed={verification.PASARailCrossed}, NodeDeskConfirmed={nodeDeskConfirmed}",
                new { verificationId, transactionId, verification.Status, verification.PASARailCrossed, nodeDeskConfirmed });

            _logger.LogInformation("[{VerificationId}] Settlement verification completed: Status={Status}", verificationId, verification.Status);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{VerificationId}] Settlement verification failed for transaction {TransactionId}", verificationId, transactionId);
            verification.Status = SettlementStatus.Failed;
            verification.Errors.Add(new SettlementVerificationError
            {
                ErrorCode = "VERIFY_FAILED",
                ErrorMessage = ex.Message,
                OccurredAt = DateTime.UtcNow,
                IsRecoverable = true
            });
        }

        return verification;
    }

    public async Task<SettlementBatch> ProcessSettlementBatchAsync(List<string> transactionIds, SettlementRail rail, CancellationToken ct = default)
    {
        var batchId = Guid.NewGuid().ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{BatchId}] Processing settlement batch with {Count} transactions on {Rail}", batchId, transactionIds.Count, rail);

        var batch = new SettlementBatch
        {
            BatchId = batchId,
            Rail = rail,
            TotalTransactions = transactionIds.Count
        };

        foreach (var transactionId in transactionIds)
        {
            ct.ThrowIfCancellationRequested();

            var verification = await VerifySettlementAsync(transactionId, ct);
            batch.Verifications.Add(verification);

            if (verification.Status == SettlementStatus.Settled)
            {
                batch.SettledTransactions++;
                batch.SettledAmount += verification.Amount;
            }
            else if (verification.Status == SettlementStatus.Failed)
            {
                batch.FailedTransactions++;
            }

            batch.TotalAmount += verification.Amount;
        }

        batch.Status = batch.FailedTransactions == 0 && batch.SettledTransactions == batch.TotalTransactions
            ? SettlementStatus.Settled
            : batch.FailedTransactions == batch.TotalTransactions
                ? SettlementStatus.Failed
                : SettlementStatus.InProgress;

        await _auditTrail.LogAsync($"[{batchId}] Settlement batch completed: Settled={batch.SettledTransactions}/{batch.TotalTransactions}, Failed={batch.FailedTransactions}",
            new { batchId, batch.TotalTransactions, batch.SettledTransactions, batch.FailedTransactions, batch.Status });

        return batch;
    }

    public async Task<bool> VerifyPASARailCrossingAsync(string transactionId, CancellationToken ct = default)
    {
        _logger.LogInformation("Verifying PASA rail crossing for transaction {TransactionId}", transactionId);

        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var nodeDeskStatus = await _nodeDeskVerification.GetNodeDeskStatusAsync(transactionId, ct);

        var crossed = nodeDeskStatus.Found && nodeDeskStatus.CanProgressVisibility;

        var body = $"PASA_CROSSING_CHECK:{transactionId}:{crossed}:{nodeDeskStatus.Status}";
        var sig = _lickSigner.Sign(body, ts);

        await _tripleAudit.LogToAllChannelsAsync(
            crossed ? "PASA_RAIL_CROSSING_VERIFIED" : "PASA_RAIL_CROSSING_NOT_VERIFIED",
            transactionId,
            new { transactionId, crossed, nodeDeskStatus = nodeDeskStatus.Status.ToString(), verifiedAt = DateTime.UtcNow },
            sig, ts, ct);

        return crossed;
    }

    public async Task<bool> VerifyNodeDeskConfirmationAsync(string transactionId, CancellationToken ct = default)
    {
        _logger.LogInformation("Verifying node desk confirmation for transaction {TransactionId}", transactionId);

        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var nodeDeskStatus = await _nodeDeskVerification.GetNodeDeskStatusAsync(transactionId, ct);

        var confirmed = nodeDeskStatus.Found && nodeDeskStatus.Status >= NodeDeskStatus.VERIFIED;

        var body = $"NODE_DESK_CONFIRMATION:{transactionId}:{confirmed}:{nodeDeskStatus.Status}";
        var sig = _lickSigner.Sign(body, ts);

        await _tripleAudit.LogToAllChannelsAsync(
            confirmed ? "NODE_DESK_CONFIRMED" : "NODE_DESK_NOT_CONFIRMED",
            transactionId,
            new { transactionId, confirmed, nodeDeskStatus = nodeDeskStatus.Status.ToString(), confirmedAt = DateTime.UtcNow },
            sig, ts, ct);

        return confirmed;
    }

    public async Task<SettlementTruthStatus> GetSettlementTruthStatusAsync(CancellationToken ct = default)
    {
        var baseUrl = Environment.GetEnvironmentVariable("SETTLEMENT_TRUTH_API_BASE_URL") ?? "https://api.korenet.cloud/api/v1";
        using var http = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var response = await http.GetAsync($"{baseUrl}/settlement/truth/status", ct);
        response.EnsureSuccessStatusCode();
        var json = await response.Content.ReadAsStringAsync(ct);
        var status = System.Text.Json.JsonSerializer.Deserialize<SettlementTruthStatus>(json,
            new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        return status ?? throw new InvalidOperationException("Settlement truth status returned null");
    }

    #region Private Helper Methods

    private async Task<(SettlementRail Rail, decimal Amount, string Currency, string SourceAccount, string DestinationAccount)> DetermineSettlementRailAsync(string transactionId, CancellationToken ct)
    {
        var baseUrl = Environment.GetEnvironmentVariable("SETTLEMENT_TRUTH_API_BASE_URL") ?? "https://api.korenet.cloud/api/v1";
        using var http = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var payload = System.Text.Json.JsonSerializer.Serialize(new { transactionId });
        using var content = new System.Net.Http.StringContent(payload, System.Text.Encoding.UTF8, "application/json");
        var response = await http.PostAsync($"{baseUrl}/settlement/transaction/rail-info", content, ct);
        response.EnsureSuccessStatusCode();
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = System.Text.Json.JsonDocument.Parse(json);
        var root = doc.RootElement;
        var rail = System.Enum.Parse<SettlementRail>(root.GetProperty("rail").GetString()!);
        var amount = root.GetProperty("amount").GetDecimal();
        var currency = root.GetProperty("currency").GetString()!;
        var sourceAccount = root.GetProperty("sourceAccount").GetString()!;
        var destinationAccount = root.GetProperty("destinationAccount").GetString()!;
        return (rail, amount, currency, sourceAccount, destinationAccount);
    }

    private async Task<SettlementStatus> CheckRailSettlementStatusAsync(string transactionId, SettlementRail rail, CancellationToken ct)
    {
        var baseUrl = Environment.GetEnvironmentVariable("SETTLEMENT_TRUTH_API_BASE_URL") ?? "https://api.korenet.cloud/api/v1";
        using var http = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        var payload = System.Text.Json.JsonSerializer.Serialize(new { transactionId, rail = rail.ToString() });
        using var content = new System.Net.Http.StringContent(payload, System.Text.Encoding.UTF8, "application/json");
        var response = await http.PostAsync($"{baseUrl}/settlement/transaction/status", content, ct);
        response.EnsureSuccessStatusCode();
        var json = await response.Content.ReadAsStringAsync(ct);
        using var doc = System.Text.Json.JsonDocument.Parse(json);
        return System.Enum.Parse<SettlementStatus>(doc.RootElement.GetProperty("status").GetString()!);
    }

    #endregion
}
