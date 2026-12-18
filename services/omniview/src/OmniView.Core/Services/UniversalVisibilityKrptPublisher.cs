using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// Delegate interface for KRPT event publishing (Service Bus).
/// </summary>
public interface IKrptEventPublisherDelegate
{
    Task PublishAsync(object trigger, CancellationToken ct = default);
}

/// <summary>
/// Delegate interface for KRPT Sentinel notification.
/// </summary>
public interface IKrptSentinelNotifierDelegate
{
    Task NotifyAsync(object trigger, CancellationToken ct = default);
}

/// <summary>
/// Delegate interface for KoreLedger anchoring.
/// </summary>
public interface IKrptLedgerAnchorDelegate
{
    Task<string?> AnchorAsync(object trigger, CancellationToken ct = default);
}

/// <summary>
/// Delegate interface for KoreChain anchoring.
/// </summary>
public interface IKrptKoreChainAnchorDelegate
{
    Task AnchorAsync(object trigger, string? ledgerRefId, CancellationToken ct = default);
}

/// <summary>
/// KRPT trigger for transaction visibility events with LICK authentication.
/// </summary>
public sealed class TransactionVisibilityTrigger
{
    public string Name { get; set; } = "krpt.transaction.visibility.v1";
    public string Severity { get; set; } = "info";
    public DateTime RaisedAtUtc { get; set; } = DateTime.UtcNow;
    public string SourceSystem { get; set; } = "OmniView";
    public string PayloadJson { get; set; } = "{}";

    /// <summary>
    /// LICK authentication level used for this trigger.
    /// </summary>
    public string LickLevel { get; set; } = "OmniView";

    /// <summary>
    /// LICK signature for authentication.
    /// </summary>
    public string? LickSignature { get; set; }

    /// <summary>
    /// LICK signature expiration time.
    /// </summary>
    public DateTime? LickExpiresAtUtc { get; set; }
}

/// <summary>
/// Implementation of IUniversalVisibilityKrptPublisher that publishes transaction visibility
/// events to the KRPT pipeline including Service Bus, Sentinel, KoreLedger, and KoreChain.
/// Integrates with Universal LICK Service for military-grade authentication across all security levels:
/// Standard, Sovereign, Universal, Omniversal, Passport, Symbolic, Infinity, Omega, Omega Infinity,
/// Omega Omega, Omega Ultra, Omega Prime Infinity++, and OmniView.
/// </summary>
public sealed class UniversalVisibilityKrptPublisher : IUniversalVisibilityKrptPublisher
{
    private readonly IKrptEventPublisherDelegate? _eventPublisher;
    private readonly IKrptSentinelNotifierDelegate? _sentinelNotifier;
    private readonly IKrptLedgerAnchorDelegate? _ledgerAnchor;
    private readonly IKrptKoreChainAnchorDelegate? _koreChainAnchor;
    private readonly IUniversalLickService? _lickService;
    private readonly ILogger<UniversalVisibilityKrptPublisher>? _logger;

    private readonly JsonSerializerOptions _jsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false
    };

    public UniversalVisibilityKrptPublisher(
        IKrptEventPublisherDelegate? eventPublisher = null,
        IKrptSentinelNotifierDelegate? sentinelNotifier = null,
        IKrptLedgerAnchorDelegate? ledgerAnchor = null,
        IKrptKoreChainAnchorDelegate? koreChainAnchor = null,
        IUniversalLickService? lickService = null,
        ILogger<UniversalVisibilityKrptPublisher>? logger = null)
    {
        _eventPublisher = eventPublisher;
        _sentinelNotifier = sentinelNotifier;
        _ledgerAnchor = ledgerAnchor;
        _koreChainAnchor = koreChainAnchor;
        _lickService = lickService;
        _logger = logger;

        _logger?.LogInformation(
            "UniversalVisibilityKrptPublisher initialized. EventPublisher: {EventPublisher}, Sentinel: {Sentinel}, Ledger: {Ledger}, Chain: {Chain}, LICK: {Lick}",
            _eventPublisher != null, _sentinelNotifier != null, _ledgerAnchor != null, _koreChainAnchor != null, _lickService != null);
    }

    public async Task<KrptPublishResult> PublishTransactionVisibilityAsync(
        KoreTransaction transaction,
        VisibilityRecord visibilityRecord,
        CancellationToken ct = default)
    {
        var result = new KrptPublishResult();

        try
        {
            // Build the KRPT trigger payload with LICK authentication
            var trigger = await BuildTriggerAsync(transaction, visibilityRecord, ct);

            // 1. Publish to Service Bus (best-effort)
            if (_eventPublisher != null)
            {
                try
                {
                    await _eventPublisher.PublishAsync(trigger, ct);
                    result.Published = true;
                    _logger?.LogDebug(
                        "Published KRPT trigger for transaction {TransactionId} to Service Bus",
                        transaction.Id);
                }
                catch (Exception ex)
                {
                    _logger?.LogError(ex,
                        "Failed to publish KRPT trigger for transaction {TransactionId} to Service Bus",
                        transaction.Id);
                }
            }
            else
            {
                // No event publisher configured - mark as published (no-op)
                result.Published = true;
            }

            // 2. Notify Sentinel (best-effort)
            if (_sentinelNotifier != null)
            {
                try
                {
                    await _sentinelNotifier.NotifyAsync(trigger, ct);
                    _logger?.LogDebug(
                        "Notified Sentinel for transaction {TransactionId}",
                        transaction.Id);
                }
                catch (Exception ex)
                {
                    _logger?.LogError(ex,
                        "Failed to notify Sentinel for transaction {TransactionId}",
                        transaction.Id);
                }
            }

            // 3. Anchor to KoreLedger (best-effort)
            if (_ledgerAnchor != null)
            {
                try
                {
                    result.LedgerRefId = await _ledgerAnchor.AnchorAsync(trigger, ct);
                    if (!string.IsNullOrEmpty(result.LedgerRefId))
                    {
                        _logger?.LogDebug(
                            "Anchored transaction {TransactionId} to KoreLedger. Ref: {LedgerRef}",
                            transaction.Id, result.LedgerRefId);
                    }
                }
                catch (Exception ex)
                {
                    _logger?.LogError(ex,
                        "Failed to anchor transaction {TransactionId} to KoreLedger",
                        transaction.Id);
                }
            }

            // 4. Anchor to KoreChain (best-effort)
            if (_koreChainAnchor != null)
            {
                try
                {
                    await _koreChainAnchor.AnchorAsync(trigger, result.LedgerRefId, ct);
                    result.ChainAnchored = true;
                    _logger?.LogDebug(
                        "Anchored transaction {TransactionId} to KoreChain",
                        transaction.Id);
                }
                catch (Exception ex)
                {
                    _logger?.LogError(ex,
                        "Failed to anchor transaction {TransactionId} to KoreChain",
                        transaction.Id);
                }
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex,
                "Error publishing transaction visibility for {TransactionId}",
                transaction.Id);
            result.Error = ex.Message;
        }

        return result;
    }

    private async Task<TransactionVisibilityTrigger> BuildTriggerAsync(
        KoreTransaction transaction,
        VisibilityRecord visibilityRecord,
        CancellationToken ct)
    {
        // Determine the appropriate LICK level based on transaction amount and type
        var lickLevel = _lickService?.DetermineLickLevel(
            transaction.Amount,
            transaction.Currency,
            transaction.TransactionType) ?? LickLevel.OmniView;

        var payload = new
        {
            transactionId = transaction.Id,
            koreId = transaction.KoreId,
            vaultId = transaction.VaultId,
            amount = transaction.Amount,
            currency = transaction.Currency,
            direction = transaction.Direction,
            status = transaction.Status,
            uetr = transaction.Uetr,
            paymentId = transaction.PaymentId,
            beneficiary = new
            {
                name = transaction.BeneficiaryName,
                account = transaction.BeneficiaryAccount,
                bank = transaction.BeneficiaryBank,
                bankSwift = transaction.BeneficiaryBankSwift
            },
            visibility = new
            {
                recordId = visibilityRecord.Id,
                status = visibilityRecord.Status,
                direction = visibilityRecord.Direction,
                timestampUtc = visibilityRecord.TimestampUtc
            },
            sourceSystem = transaction.SourceSystem,
            transactionType = transaction.TransactionType,
            createdAtUtc = transaction.CreatedAtUtc,
            valueDate = transaction.ValueDate,
            settledAtUtc = transaction.SettledAtUtc,
            lick = new
            {
                level = lickLevel.ToString(),
                levelName = _lickService?.GetLevelDisplayName(lickLevel) ?? "OmniView LICK"
            }
        };

        var severity = transaction.Status?.ToUpperInvariant() switch
        {
            "ERROR" or "FAILED" or "REJECTED" => "critical",
            "PENDING" or "PROCESSING" => "warn",
            _ => "info"
        };

        var payloadJson = JsonSerializer.Serialize(payload, _jsonOptions);

        // Generate LICK signature for the payload
        string? lickSignature = null;
        DateTime? lickExpiresAtUtc = null;

        if (_lickService != null)
        {
            var signatureResult = await _lickService.GenerateSignatureAsync(
                payloadJson,
                lickLevel,
                "visibility",
                ct);

            if (signatureResult.Success)
            {
                lickSignature = signatureResult.Signature;
                lickExpiresAtUtc = signatureResult.ExpiresAtUtc;

                _logger?.LogDebug(
                    "Generated {LickLevel} signature for transaction {TransactionId}",
                    _lickService.GetLevelDisplayName(lickLevel), transaction.Id);
            }
        }

        return new TransactionVisibilityTrigger
        {
            Name = "krpt.transaction.visibility.v1",
            Severity = severity,
            RaisedAtUtc = DateTime.UtcNow,
            SourceSystem = "OmniView.UniversalVisibility",
            PayloadJson = payloadJson,
            LickLevel = lickLevel.ToString(),
            LickSignature = lickSignature,
            LickExpiresAtUtc = lickExpiresAtUtc
        };
    }
}
