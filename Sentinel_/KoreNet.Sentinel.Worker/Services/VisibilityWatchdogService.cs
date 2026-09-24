using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Data;
using KoreNet.Sentinel.Worker.Models;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Implementation of the Visibility Watchdog service.
/// Handles payment visibility state management and escalation logic.
/// </summary>
public class VisibilityWatchdogService : IVisibilityWatchdogService
{
    private readonly SentinelDbContext _dbContext;
    private readonly VisibilitySlaOptions _slaOptions;
    private readonly IEnumerable<IEscalationChannelService> _escalationChannels;
    private readonly ILogger<VisibilityWatchdogService> _logger;

    public VisibilityWatchdogService(
        SentinelDbContext dbContext,
        IOptions<VisibilitySlaOptions> slaOptions,
        IEnumerable<IEscalationChannelService> escalationChannels,
        ILogger<VisibilityWatchdogService> logger)
    {
        _dbContext = dbContext;
        _slaOptions = slaOptions.Value;
        _escalationChannels = escalationChannels;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<PaymentVisibilityState> UpsertVisibilityStateAsync(VisibilityEvent visibilityEvent)
    {
        var existing = await _dbContext.PaymentVisibilityStates
            .FirstOrDefaultAsync(p => p.KoreId == visibilityEvent.KoreId);

        if (existing == null)
        {
            existing = new PaymentVisibilityState
            {
                KoreId = visibilityEvent.KoreId,
                TransferId = visibilityEvent.TransferId,
                Rail = visibilityEvent.Rail,
                Bank = visibilityEvent.Bank,
                BeneficiaryName = visibilityEvent.BeneficiaryName,
                BeneficiaryAccount = visibilityEvent.BeneficiaryAccount,
                Amount = visibilityEvent.Amount,
                Currency = visibilityEvent.Currency,
                ValueDate = visibilityEvent.ValueDate,
                SettlementStatus = SettlementStatuses.INITIATED,
                VisibilityStatus = VisibilityStatuses.UNKNOWN,
                LastEventAt = visibilityEvent.EventTimestamp,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };
            _dbContext.PaymentVisibilityStates.Add(existing);
        }

        existing.LastEventAt = visibilityEvent.EventTimestamp;
        existing.UpdatedAt = DateTime.UtcNow;

        if (visibilityEvent.EvidenceRefs != null)
        {
            var currentRefs = string.IsNullOrEmpty(existing.EvidenceRefs)
                ? new EvidenceRefs()
                : JsonSerializer.Deserialize<EvidenceRefs>(existing.EvidenceRefs) ?? new EvidenceRefs();

            MergeEvidenceRefs(currentRefs, visibilityEvent.EvidenceRefs);
            existing.EvidenceRefs = JsonSerializer.Serialize(currentRefs);
        }

        switch (visibilityEvent.EventType)
        {
            case VisibilityEventTypes.TRANSFER_COMPLETED:
                if (existing.SettlementStatus == SettlementStatuses.INITIATED)
                {
                    existing.SettlementStatus = SettlementStatuses.SUBMITTED;
                }
                break;

            case VisibilityEventTypes.BANK_ACK_SENDING:
            case VisibilityEventTypes.BANK_ACK_CLEARING:
            case VisibilityEventTypes.BANK_ACK_RECEIVING:
                if (existing.SettlementStatus == SettlementStatuses.SUBMITTED ||
                    existing.SettlementStatus == SettlementStatuses.INITIATED)
                {
                    existing.SettlementStatus = SettlementStatuses.SETTLED;
                    existing.FirstSettledAt ??= visibilityEvent.EventTimestamp;
                }
                break;

            case VisibilityEventTypes.CREDIT_CONFIRMED:
                existing.SettlementStatus = SettlementStatuses.CREDIT_CONFIRMED;
                existing.FirstCreditConfirmedAt ??= visibilityEvent.EventTimestamp;
                
                if (existing.VisibilityStatus == VisibilityStatuses.UNKNOWN)
                {
                    existing.VisibilityStatus = VisibilityStatuses.NOT_CONFIRMED;
                    
                    var ladder = _slaOptions.GetEscalationLadder(existing.Rail, existing.Bank);
                    if (ladder.Length > 0)
                    {
                        existing.NextEscalationAt = visibilityEvent.EventTimestamp.AddMinutes(ladder[0]);
                        existing.EscalationLevel = 0;
                    }
                }
                break;

            case VisibilityEventTypes.PROOF_OF_PAYMENT_GENERATED:
                break;
        }

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Visibility state updated for KoreId {KoreId}: Settlement={Settlement}, Visibility={Visibility}",
            existing.KoreId, existing.SettlementStatus, existing.VisibilityStatus);

        return existing;
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<PaymentVisibilityState>> GetPaymentsDueForEscalationAsync(int maxRecords = 100)
    {
        var now = DateTime.UtcNow;

        return await _dbContext.PaymentVisibilityStates
            .Where(p => p.VisibilityStatus != VisibilityStatuses.CONFIRMED &&
                        p.NextEscalationAt != null &&
                        p.NextEscalationAt <= now &&
                        p.EscalationLevel < _slaOptions.MaxEscalationLevel)
            .OrderBy(p => p.NextEscalationAt)
            .Take(maxRecords)
            .ToListAsync();
    }

    /// <inheritdoc />
    public async Task<EscalationResult> ExecuteEscalationAsync(PaymentVisibilityState payment)
    {
        var result = new EscalationResult
        {
            KoreId = payment.KoreId,
            EscalationLevel = payment.EscalationLevel + 1
        };

        try
        {
            var escalationId = $"ESC-{payment.KoreId:N}-{result.EscalationLevel}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var evidenceRefs = string.IsNullOrEmpty(payment.EvidenceRefs)
                ? new EvidenceRefs()
                : JsonSerializer.Deserialize<EvidenceRefs>(payment.EvidenceRefs) ?? new EvidenceRefs();

            var payload = new EscalationPayload
            {
                KoreId = payment.KoreId,
                TransferId = payment.TransferId,
                Rail = payment.Rail,
                Bank = payment.Bank,
                BeneficiaryName = payment.BeneficiaryName,
                BeneficiaryAccount = payment.BeneficiaryAccount,
                Amount = payment.Amount,
                Currency = payment.Currency,
                ValueDate = payment.ValueDate,
                EscalationLevel = result.EscalationLevel,
                FirstCreditConfirmedAt = payment.FirstCreditConfirmedAt ?? DateTime.UtcNow,
                TimeSinceCreditConfirmed = DateTime.UtcNow - (payment.FirstCreditConfirmedAt ?? DateTime.UtcNow),
                Uetr = evidenceRefs.Uetr,
                EftConfirmationId = evidenceRefs.EftConfirmationId,
                CreditConfirmationId = evidenceRefs.CreditConfirmationId,
                EscalationId = escalationId,
                EscalationTimestamp = DateTime.UtcNow
            };

            var channels = _slaOptions.GetChannelsForLevel(result.EscalationLevel, payment.Rail, payment.Bank);

            foreach (var channelName in channels)
            {
                var channel = _escalationChannels.FirstOrDefault(c => 
                    c.ChannelName.Equals(channelName, StringComparison.OrdinalIgnoreCase) && c.IsConfigured);

                if (channel == null)
                {
                    _logger.LogWarning("Escalation channel {Channel} not configured, skipping", channelName);
                    continue;
                }

                var channelResult = await channel.SendEscalationAsync(payload);
                result.ChannelResults.Add(channelResult);

                var logEntry = new EscalationEventLog
                {
                    KoreId = payment.KoreId,
                    Level = result.EscalationLevel,
                    Channel = channelName,
                    Payload = JsonSerializer.Serialize(payload),
                    SentAt = DateTime.UtcNow,
                    Result = channelResult.Success ? EscalationResults.SUCCESS : EscalationResults.FAILED,
                    Error = channelResult.Error,
                    ReferenceId = channelResult.ReferenceId,
                    DurationMs = channelResult.DurationMs
                };
                _dbContext.EscalationEventLogs.Add(logEntry);
            }

            payment.EscalationLevel = result.EscalationLevel;
            
            var ladder = _slaOptions.GetEscalationLadder(payment.Rail, payment.Bank);
            if (result.EscalationLevel < ladder.Length)
            {
                payment.NextEscalationAt = DateTime.UtcNow.AddMinutes(ladder[result.EscalationLevel]);
                result.NextEscalationAt = payment.NextEscalationAt;
            }
            else
            {
                payment.NextEscalationAt = null;
            }

            payment.UpdatedAt = DateTime.UtcNow;
            await _dbContext.SaveChangesAsync();

            result.Success = result.ChannelResults.Any(c => c.Success);

            _logger.LogInformation(
                "Escalation executed for KoreId {KoreId}: Level={Level}, Channels={Channels}, Success={Success}",
                payment.KoreId, result.EscalationLevel, 
                string.Join(",", result.ChannelResults.Select(c => $"{c.Channel}:{(c.Success ? "OK" : "FAIL")}")),
                result.Success);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing escalation for KoreId {KoreId}", payment.KoreId);
            result.Success = false;
            result.Error = ex.Message;
        }

        return result;
    }

    /// <inheritdoc />
    public async Task<VisibilityConfirmationResponse> ConfirmVisibilityAsync(VisibilityConfirmationRequest request)
    {
        var response = new VisibilityConfirmationResponse
        {
            KoreId = request.KoreId
        };

        try
        {
            var payment = await _dbContext.PaymentVisibilityStates
                .FirstOrDefaultAsync(p => p.KoreId == request.KoreId);

            if (payment == null)
            {
                response.Success = false;
                response.Message = "Payment not found";
                return response;
            }

            if (payment.VisibilityStatus == VisibilityStatuses.CONFIRMED)
            {
                response.Success = true;
                response.VisibilityStatus = VisibilityStatuses.CONFIRMED;
                response.ConfirmedAt = payment.VisibilityConfirmedAt;
                response.Message = "Visibility already confirmed";
                return response;
            }

            payment.VisibilityStatus = VisibilityStatuses.CONFIRMED;
            payment.VisibilityConfirmedAt = DateTime.UtcNow;
            payment.ConfirmedBy = request.ConfirmedBy;
            payment.ConfirmationChannel = request.Channel;
            payment.ConfirmationNote = request.Note;
            payment.NextEscalationAt = null;
            payment.UpdatedAt = DateTime.UtcNow;

            var stoppedEscalations = payment.EscalationLevel;

            await _dbContext.SaveChangesAsync();

            response.Success = true;
            response.VisibilityStatus = VisibilityStatuses.CONFIRMED;
            response.ConfirmedAt = payment.VisibilityConfirmedAt;
            response.EscalationsStopped = stoppedEscalations;
            response.Message = "Visibility confirmed successfully";

            _logger.LogInformation(
                "Visibility confirmed for KoreId {KoreId} by {ConfirmedBy} via {Channel}",
                request.KoreId, request.ConfirmedBy, request.Channel);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error confirming visibility for KoreId {KoreId}", request.KoreId);
            response.Success = false;
            response.Message = ex.Message;
        }

        return response;
    }

    /// <inheritdoc />
    public async Task<PaymentVisibilityState?> GetVisibilityStateAsync(Guid koreId)
    {
        return await _dbContext.PaymentVisibilityStates
            .FirstOrDefaultAsync(p => p.KoreId == koreId);
    }

    /// <inheritdoc />
    public async Task<(bool CanReplay, string? Reason)> CanReplayPaymentAsync(Guid koreId)
    {
        var payment = await _dbContext.PaymentVisibilityStates
            .FirstOrDefaultAsync(p => p.KoreId == koreId);

        if (payment == null)
        {
            return (true, null);
        }

        if (payment.SettlementStatus == SettlementStatuses.CREDIT_CONFIRMED &&
            payment.VisibilityStatus != VisibilityStatuses.CONFIRMED)
        {
            return (false, "Payment is CREDIT_CONFIRMED but visibility is NOT_CONFIRMED. " +
                          "Please use the escalation workflow to resolve visibility before replaying. " +
                          $"Current escalation level: {payment.EscalationLevel}");
        }

        return (true, null);
    }

    private static void MergeEvidenceRefs(EvidenceRefs target, EvidenceRefs source)
    {
        target.EftConfirmationId ??= source.EftConfirmationId;
        target.Uetr ??= source.Uetr;
        target.PopId ??= source.PopId;
        target.CreditConfirmationId ??= source.CreditConfirmationId;
        target.Trn ??= source.Trn;
        target.KoreTransactionId ??= source.KoreTransactionId;
        target.SendingBankAck ??= source.SendingBankAck;
        target.ClearingBankAck ??= source.ClearingBankAck;
        target.ReceivingBankAck ??= source.ReceivingBankAck;
        target.EvidencePackId ??= source.EvidencePackId;
        target.Mt103Ref ??= source.Mt103Ref;
        target.Pacs008Ref ??= source.Pacs008Ref;

        if (source.AdditionalAcks != null)
        {
            target.AdditionalAcks ??= new Dictionary<string, string>();
            foreach (var kvp in source.AdditionalAcks)
            {
                target.AdditionalAcks.TryAdd(kvp.Key, kvp.Value);
            }
        }
    }
}
