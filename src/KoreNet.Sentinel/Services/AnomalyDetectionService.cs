using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.Sentinel.Enums;
using KoreNet.Sentinel.Models;

namespace KoreNet.Sentinel.Services;

/// <summary>
/// Service for detecting anomalies in transactions.
/// Detects non-posting, soft locks, and availability suppression.
/// </summary>
public class AnomalyDetectionService : IAnomalyDetectionService
{
    private readonly ILogger<AnomalyDetectionService> _logger;
    private readonly ISentinelModeService _modeService;
    private readonly IAnomalyRepository _repository;
    private readonly AnomalyDetectionConfig _config;

    public AnomalyDetectionService(
        ILogger<AnomalyDetectionService> logger,
        ISentinelModeService modeService,
        IAnomalyRepository repository,
        AnomalyDetectionConfig config)
    {
        _logger = logger;
        _modeService = modeService;
        _repository = repository;
        _config = config;
    }

    public async Task<DetectAnomalyResult> DetectAnomalyAsync(
        DetectAnomalyRequest request,
        CancellationToken ct = default)
    {
        var result = new DetectAnomalyResult();

        try
        {
            _logger.LogInformation(
                "SENTINEL_ANOMALY: Detecting anomalies for transaction {TransactionId} in vault {VaultId}",
                request.TransactionId, request.VaultId);

            DetectedAnomaly? anomaly = null;

            if (request.SpecificType.HasValue)
            {
                anomaly = request.SpecificType.Value switch
                {
                    AnomalyType.NonPosting => await DetectNonPostingInternalAsync(request, ct),
                    AnomalyType.SoftLock => await DetectSoftLockInternalAsync(request, ct),
                    AnomalyType.AvailabilitySuppression => await DetectAvailabilitySuppressionInternalAsync(request, ct),
                    _ => null
                };
            }
            else
            {
                anomaly = await DetectNonPostingInternalAsync(request, ct);
                anomaly ??= await DetectSoftLockInternalAsync(request, ct);
                anomaly ??= await DetectAvailabilitySuppressionInternalAsync(request, ct);
            }

            if (anomaly != null)
            {
                anomaly.AnomalyHash = ComputeAnomalyHash(anomaly);
                await _repository.InsertAnomalyAsync(anomaly, ct);

                _logger.LogWarning(
                    "SENTINEL_ANOMALY: Detected {AnomalyType} anomaly {AnomalyId} for transaction {TransactionId}",
                    anomaly.AnomalyType, anomaly.AnomalyId, request.TransactionId);

                result.Success = true;
                result.AnomalyDetected = true;
                result.Anomaly = anomaly;
            }
            else
            {
                _logger.LogInformation(
                    "SENTINEL_ANOMALY: No anomalies detected for transaction {TransactionId}",
                    request.TransactionId);

                result.Success = true;
                result.AnomalyDetected = false;
            }

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SENTINEL_ANOMALY: Failed to detect anomalies for transaction {TransactionId}", request.TransactionId);

            result.Success = false;
            result.ErrorCode = "DETECTION_FAILED";
            result.ErrorMessage = ex.Message;
            return result;
        }
    }

    public async Task<DetectAnomalyResult> DetectNonPostingAsync(
        string transactionId,
        string vaultId,
        string epochId,
        CancellationToken ct = default)
    {
        var request = new DetectAnomalyRequest
        {
            TransactionId = transactionId,
            VaultId = vaultId,
            EpochId = epochId,
            SpecificType = AnomalyType.NonPosting
        };

        return await DetectAnomalyAsync(request, ct);
    }

    public async Task<DetectAnomalyResult> DetectSoftLockAsync(
        string transactionId,
        string vaultId,
        string epochId,
        CancellationToken ct = default)
    {
        var request = new DetectAnomalyRequest
        {
            TransactionId = transactionId,
            VaultId = vaultId,
            EpochId = epochId,
            SpecificType = AnomalyType.SoftLock
        };

        return await DetectAnomalyAsync(request, ct);
    }

    public async Task<DetectAnomalyResult> DetectAvailabilitySuppressionAsync(
        string transactionId,
        string vaultId,
        string epochId,
        CancellationToken ct = default)
    {
        var request = new DetectAnomalyRequest
        {
            TransactionId = transactionId,
            VaultId = vaultId,
            EpochId = epochId,
            SpecificType = AnomalyType.AvailabilitySuppression
        };

        return await DetectAnomalyAsync(request, ct);
    }

    public async Task<List<DetectedAnomaly>> ScanVaultForAnomaliesAsync(
        string vaultId,
        string epochId,
        CancellationToken ct = default)
    {
        _logger.LogInformation(
            "SENTINEL_ANOMALY: Scanning vault {VaultId} for anomalies in epoch {EpochId}",
            vaultId, epochId);

        var anomalies = new List<DetectedAnomaly>();

        var transactions = await _repository.GetPendingTransactionsForVaultAsync(vaultId, epochId, ct);

        foreach (var txn in transactions)
        {
            var request = new DetectAnomalyRequest
            {
                TransactionId = txn.TransactionId,
                VaultId = vaultId,
                EpochId = epochId
            };

            var result = await DetectAnomalyAsync(request, ct);
            if (result.AnomalyDetected && result.Anomaly != null)
            {
                anomalies.Add(result.Anomaly);
            }
        }

        _logger.LogInformation(
            "SENTINEL_ANOMALY: Vault scan complete. Found {Count} anomalies in vault {VaultId}",
            anomalies.Count, vaultId);

        return anomalies;
    }

    public async Task<List<DetectedAnomaly>> GetActiveAnomaliesAsync(
        string? epochId = null,
        CancellationToken ct = default)
    {
        return await _repository.GetActiveAnomaliesAsync(epochId, ct);
    }

    public async Task<bool> AcknowledgeAnomalyAsync(
        string anomalyId,
        string acknowledgedBy,
        CancellationToken ct = default)
    {
        var anomaly = await _repository.GetAnomalyByIdAsync(anomalyId, ct);
        if (anomaly == null)
        {
            _logger.LogWarning("SENTINEL_ANOMALY: Anomaly {AnomalyId} not found for acknowledgment", anomalyId);
            return false;
        }

        anomaly.Status = AnomalyStatus.Investigating;
        anomaly.AcknowledgedAtUtc = DateTime.UtcNow;
        anomaly.AcknowledgedBy = acknowledgedBy;

        await _repository.UpdateAnomalyAsync(anomaly, ct);

        _logger.LogInformation(
            "SENTINEL_ANOMALY: Anomaly {AnomalyId} acknowledged by {AcknowledgedBy}",
            anomalyId, acknowledgedBy);

        return true;
    }

    public async Task<bool> ResolveAnomalyAsync(
        string anomalyId,
        string resolvedBy,
        string resolution,
        CancellationToken ct = default)
    {
        var anomaly = await _repository.GetAnomalyByIdAsync(anomalyId, ct);
        if (anomaly == null)
        {
            _logger.LogWarning("SENTINEL_ANOMALY: Anomaly {AnomalyId} not found for resolution", anomalyId);
            return false;
        }

        anomaly.Status = AnomalyStatus.Resolved;
        anomaly.ResolvedAtUtc = DateTime.UtcNow;
        anomaly.ResolvedBy = resolvedBy;
        anomaly.Resolution = resolution;

        await _repository.UpdateAnomalyAsync(anomaly, ct);

        _logger.LogInformation(
            "SENTINEL_ANOMALY: Anomaly {AnomalyId} resolved by {ResolvedBy}: {Resolution}",
            anomalyId, resolvedBy, resolution);

        return true;
    }

    private async Task<DetectedAnomaly?> DetectNonPostingInternalAsync(
        DetectAnomalyRequest request,
        CancellationToken ct)
    {
        var txnState = await _repository.GetTransactionStateAsync(request.TransactionId, ct);
        if (txnState == null) return null;

        if (txnState.ArrivalTimestampUtc.HasValue && !txnState.PostingTimestampUtc.HasValue)
        {
            var elapsed = DateTime.UtcNow - txnState.ArrivalTimestampUtc.Value;
            if (elapsed > _config.NonPostingThreshold)
            {
                var details = new NonPostingDetails
                {
                    TransactionId = request.TransactionId,
                    ArrivalTimestampUtc = txnState.ArrivalTimestampUtc.Value,
                    ElapsedSinceArrival = elapsed,
                    ArrivalSource = txnState.ArrivalSource,
                    ExpectedPostingSystem = txnState.ExpectedPostingSystem,
                    Amount = txnState.Amount,
                    Currency = txnState.Currency,
                    UETR = txnState.UETR,
                    ExternalReference = txnState.ExternalReference
                };

                return CreateAnomaly(
                    request,
                    AnomalyType.NonPosting,
                    DetermineSeverity(elapsed, _config.NonPostingThreshold),
                    $"Funds arrived at {txnState.ArrivalTimestampUtc:O} but not posted after {elapsed.TotalHours:F1} hours",
                    "POSTED",
                    "ARRIVED_NOT_POSTED",
                    txnState.Amount,
                    txnState.Amount,
                    txnState.Currency,
                    details);
            }
        }

        return null;
    }

    private async Task<DetectedAnomaly?> DetectSoftLockInternalAsync(
        DetectAnomalyRequest request,
        CancellationToken ct)
    {
        var lockState = await _repository.GetLockStateAsync(request.TransactionId, request.VaultId, ct);
        if (lockState == null || !lockState.IsLocked) return null;

        if (string.IsNullOrEmpty(lockState.LockReason) || !lockState.HasAuthorization)
        {
            var details = new SoftLockDetails
            {
                TransactionId = request.TransactionId,
                VaultId = request.VaultId,
                LockDetectedAtUtc = lockState.LockDetectedAtUtc,
                LockType = lockState.LockType,
                LockReason = lockState.LockReason,
                HasAuthorization = lockState.HasAuthorization,
                AuthorizationReference = lockState.AuthorizationReference,
                LockedAmount = lockState.LockedAmount,
                Currency = lockState.Currency
            };

            var description = string.IsNullOrEmpty(lockState.LockReason)
                ? "Funds locked without documented reason"
                : lockState.HasAuthorization
                    ? $"Funds locked: {lockState.LockReason}"
                    : $"Funds locked without proper authorization: {lockState.LockReason}";

            return CreateAnomaly(
                request,
                AnomalyType.SoftLock,
                AnomalySeverity.High,
                description,
                "UNLOCKED_OR_AUTHORIZED",
                "LOCKED_WITHOUT_AUTHORIZATION",
                lockState.LockedAmount,
                lockState.LockedAmount,
                lockState.Currency,
                details);
        }

        return null;
    }

    private async Task<DetectedAnomaly?> DetectAvailabilitySuppressionInternalAsync(
        DetectAnomalyRequest request,
        CancellationToken ct)
    {
        var balanceState = await _repository.GetBalanceStateAsync(request.VaultId, ct);
        if (balanceState == null) return null;

        var suppressedAmount = balanceState.VisibleBalance - balanceState.AvailableBalance;
        if (suppressedAmount > 0 && !balanceState.HasDocumentedHold)
        {
            var details = new AvailabilitySuppressionDetails
            {
                TransactionId = request.TransactionId,
                VaultId = request.VaultId,
                SuppressionDetectedAtUtc = DateTime.UtcNow,
                VisibleBalance = balanceState.VisibleBalance,
                AvailableBalance = balanceState.AvailableBalance,
                SuppressedAmount = suppressedAmount,
                Currency = balanceState.Currency,
                SuppressionReason = balanceState.SuppressionReason,
                HasDocumentation = balanceState.HasDocumentedHold,
                HoldReference = balanceState.HoldReference
            };

            return CreateAnomaly(
                request,
                AnomalyType.AvailabilitySuppression,
                AnomalySeverity.High,
                $"Funds visible ({balanceState.VisibleBalance:N2} {balanceState.Currency}) but only {balanceState.AvailableBalance:N2} available. Suppressed: {suppressedAmount:N2} without documentation.",
                balanceState.VisibleBalance.ToString("N2"),
                balanceState.AvailableBalance.ToString("N2"),
                balanceState.VisibleBalance,
                balanceState.AvailableBalance,
                balanceState.Currency,
                details);
        }

        return null;
    }

    private DetectedAnomaly CreateAnomaly<T>(
        DetectAnomalyRequest request,
        AnomalyType anomalyType,
        AnomalySeverity severity,
        string description,
        string expectedState,
        string actualState,
        decimal? expectedValue,
        decimal? actualValue,
        string? currency,
        T details)
    {
        var anomalyId = GenerateAnomalyId();
        var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();

        return new DetectedAnomaly
        {
            AnomalyId = anomalyId,
            EpochId = request.EpochId,
            TransactionId = request.TransactionId,
            KoreId = request.KoreId,
            VaultId = request.VaultId,
            BankAccountId = request.BankAccountId,
            AnomalyType = anomalyType,
            Severity = severity,
            Status = AnomalyStatus.Detected,
            Description = description,
            ExpectedState = expectedState,
            ActualState = actualState,
            ExpectedValue = expectedValue,
            ActualValue = actualValue,
            Currency = currency,
            DetectedAtUtc = DateTime.UtcNow,
            LickTimestamp = lickTimestamp,
            Evidence = new Dictionary<string, object>
            {
                ["details"] = JsonSerializer.Serialize(details),
                ["detection_timestamp"] = DateTime.UtcNow.ToString("O"),
                ["correlation_id"] = request.CorrelationId ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString()
            }
        };
    }

    private AnomalySeverity DetermineSeverity(TimeSpan elapsed, TimeSpan threshold)
    {
        var ratio = elapsed.TotalMinutes / threshold.TotalMinutes;
        return ratio switch
        {
            < 1.5 => AnomalySeverity.Medium,
            < 3.0 => AnomalySeverity.High,
            _ => AnomalySeverity.Critical
        };
    }

    private string GenerateAnomalyId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
        return $"ANO-{timestamp}-{random}";
    }

    private string ComputeAnomalyHash(DetectedAnomaly anomaly)
    {
        var data = $"{anomaly.AnomalyId}:{anomaly.TransactionId}:{anomaly.VaultId}:{anomaly.AnomalyType}:{anomaly.DetectedAtUtc:O}:{anomaly.Description}";
        using var sha256 = SHA256.Create();
        var bytes = Encoding.UTF8.GetBytes(data);
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}

/// <summary>
/// Configuration for anomaly detection.
/// </summary>
public class AnomalyDetectionConfig
{
    public TimeSpan NonPostingThreshold { get; set; } = TimeSpan.FromHours(24);
    public TimeSpan PostingDelayThreshold { get; set; } = TimeSpan.FromHours(4);
    public decimal BalanceMismatchThreshold { get; set; } = 0.01m;
    public bool EnableNonPostingDetection { get; set; } = true;
    public bool EnableSoftLockDetection { get; set; } = true;
    public bool EnableAvailabilitySuppressionDetection { get; set; } = true;
}

/// <summary>
/// Repository interface for anomaly data.
/// </summary>
public interface IAnomalyRepository
{
    Task InsertAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default);
    Task UpdateAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default);
    Task<DetectedAnomaly?> GetAnomalyByIdAsync(string anomalyId, CancellationToken ct = default);
    Task<List<DetectedAnomaly>> GetActiveAnomaliesAsync(string? epochId = null, CancellationToken ct = default);
    Task<List<PendingTransaction>> GetPendingTransactionsForVaultAsync(string vaultId, string epochId, CancellationToken ct = default);
    Task<TransactionState?> GetTransactionStateAsync(string transactionId, CancellationToken ct = default);
    Task<LockState?> GetLockStateAsync(string transactionId, string vaultId, CancellationToken ct = default);
    Task<BalanceState?> GetBalanceStateAsync(string vaultId, CancellationToken ct = default);
}

/// <summary>
/// Pending transaction for anomaly scanning.
/// </summary>
public class PendingTransaction
{
    public string TransactionId { get; set; } = string.Empty;
    public string? KoreId { get; set; }
}

/// <summary>
/// Transaction state for anomaly detection.
/// </summary>
public class TransactionState
{
    public string TransactionId { get; set; } = string.Empty;
    public DateTime? ArrivalTimestampUtc { get; set; }
    public DateTime? PostingTimestampUtc { get; set; }
    public string? ArrivalSource { get; set; }
    public string? ExpectedPostingSystem { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? UETR { get; set; }
    public string? ExternalReference { get; set; }
}

/// <summary>
/// Lock state for soft lock detection.
/// </summary>
public class LockState
{
    public bool IsLocked { get; set; }
    public DateTime LockDetectedAtUtc { get; set; }
    public string? LockType { get; set; }
    public string? LockReason { get; set; }
    public bool HasAuthorization { get; set; }
    public string? AuthorizationReference { get; set; }
    public decimal? LockedAmount { get; set; }
    public string? Currency { get; set; }
}

/// <summary>
/// Balance state for availability suppression detection.
/// </summary>
public class BalanceState
{
    public decimal VisibleBalance { get; set; }
    public decimal AvailableBalance { get; set; }
    public string? Currency { get; set; }
    public bool HasDocumentedHold { get; set; }
    public string? SuppressionReason { get; set; }
    public string? HoldReference { get; set; }
}
