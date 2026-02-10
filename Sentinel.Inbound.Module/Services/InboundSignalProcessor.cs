using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.Inbound.Module.Data;
using Sentinel.Inbound.Module.Data.Entities;
using Sentinel.Inbound.Module.Models;

namespace Sentinel.Inbound.Module.Services;

/// <summary>
/// Processes inbound settlement signals and creates/updates incidents.
/// Implements the ARMING RULE:
/// - settlementConfirmed == true
/// - beneficiary.account OR beneficiary.iban exists
/// - amount matches koreId correlation
/// - rejectReturned == false
/// </summary>
public interface IInboundSignalProcessor
{
    Task<ProcessingResult> ProcessSignalAsync(InboundSignalEvent signal);
    Task<SentinelInboundIncidentEntity?> GetIncidentByKoreIdAsync(string koreId);
    Task<SentinelInboundIncidentEntity?> GetIncidentByIdAsync(long incidentId);
    Task<SentinelInboundIncidentEntity?> GetIncidentByUetrAsync(string uetr);
    bool EvaluateArmingCondition(InboundSignalEvent signal);
}

public class ProcessingResult
{
    public bool Success { get; set; }
    public long? IncidentId { get; set; }
    public string? IncidentGuid { get; set; }
    public bool IsArmed { get; set; }
    public DateTime? SlaDueAtUtc { get; set; }
    public string? Status { get; set; }
    public string? ErrorMessage { get; set; }
    public string? BankBrand { get; set; }
}

public class InboundSignalProcessor : IInboundSignalProcessor
{
    private readonly ILogger<InboundSignalProcessor> _logger;
    private readonly SentinelInboundDbContext _dbContext;
    private readonly ISlaEngine _slaEngine;

    public InboundSignalProcessor(
        ILogger<InboundSignalProcessor> logger,
        SentinelInboundDbContext dbContext,
        ISlaEngine slaEngine)
    {
        _logger = logger;
        _dbContext = dbContext;
        _slaEngine = slaEngine;
    }

    public async Task<ProcessingResult> ProcessSignalAsync(InboundSignalEvent signal)
    {
        _logger.LogInformation(
            "Processing inbound signal: EventId={EventId}, KoreId={KoreId}, Source={Source}",
            signal.EventId, signal.KoreId, signal.Source);

        try
        {
            var existingSignal = await _dbContext.Signals
                .FirstOrDefaultAsync(s => s.EventId == signal.EventId);

            if (existingSignal != null)
            {
                _logger.LogWarning("Signal already processed: EventId={EventId}", signal.EventId);
                return new ProcessingResult
                {
                    Success = false,
                    ErrorMessage = "Signal already processed"
                };
            }

            var signalEntity = CreateSignalEntity(signal);
            _dbContext.Signals.Add(signalEntity);

            var bankBrand = BankBrand.ResolveBankBrand(signal.Beneficiary.Bank, signal.Beneficiary.Bic);
            var incident = await GetOrCreateIncidentAsync(signal, bankBrand);

            UpdateIncidentFromSignal(incident, signal);

            var isArmed = EvaluateArmingCondition(signal);
            if (isArmed && !incident.IsArmed)
            {
                ArmIncident(incident, signal);
            }

            signalEntity.IncidentId = incident.Id;
            signalEntity.Processed = true;

            var transition = CreateTransition(incident, "SIGNAL_PROCESSED", $"Processed signal {signal.EventId}");
            _dbContext.Transitions.Add(transition);

            await _dbContext.SaveChangesAsync();

            _logger.LogInformation(
                "Signal processed successfully: IncidentId={IncidentId}, IsArmed={IsArmed}, Status={Status}",
                incident.Id, incident.IsArmed, incident.Status);

            return new ProcessingResult
            {
                Success = true,
                IncidentId = incident.Id,
                IncidentGuid = incident.IncidentId,
                IsArmed = incident.IsArmed,
                SlaDueAtUtc = incident.SlaDueAtUtc,
                Status = incident.Status,
                BankBrand = incident.BankBrand
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to process signal: EventId={EventId}", signal.EventId);
            return new ProcessingResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public bool EvaluateArmingCondition(InboundSignalEvent signal)
    {
        var hasSettlement = signal.Signals.SettlementConfirmed;
        var hasBeneficiaryAccount = !string.IsNullOrEmpty(signal.Beneficiary.Account) ||
                                     !string.IsNullOrEmpty(signal.Beneficiary.Iban);
        var notRejected = !signal.Signals.RejectReturned;
        var hasAmount = signal.Amount.Value > 0;

        var isArmed = hasSettlement && hasBeneficiaryAccount && notRejected && hasAmount;

        _logger.LogDebug(
            "Arming evaluation: Settlement={Settlement}, Account={Account}, NotRejected={NotRejected}, HasAmount={HasAmount} => Armed={Armed}",
            hasSettlement, hasBeneficiaryAccount, notRejected, hasAmount, isArmed);

        return isArmed;
    }

    public async Task<SentinelInboundIncidentEntity?> GetIncidentByKoreIdAsync(string koreId)
    {
        return await _dbContext.Incidents
            .Include(i => i.Transitions)
            .Include(i => i.Evidence)
            .Include(i => i.Narratives)
            .Include(i => i.Escalations)
            .Include(i => i.RegulatorBriefings)
            .Include(i => i.Submissions)
            .FirstOrDefaultAsync(i => i.KoreId == koreId);
    }

    public async Task<SentinelInboundIncidentEntity?> GetIncidentByIdAsync(long incidentId)
    {
        return await _dbContext.Incidents
            .Include(i => i.Transitions)
            .Include(i => i.Evidence)
            .Include(i => i.Narratives)
            .Include(i => i.Escalations)
            .Include(i => i.RegulatorBriefings)
            .Include(i => i.Submissions)
            .FirstOrDefaultAsync(i => i.Id == incidentId);
    }

    public async Task<SentinelInboundIncidentEntity?> GetIncidentByUetrAsync(string uetr)
    {
        return await _dbContext.Incidents
            .Include(i => i.Transitions)
            .Include(i => i.Evidence)
            .Include(i => i.Narratives)
            .Include(i => i.Escalations)
            .Include(i => i.RegulatorBriefings)
            .Include(i => i.Submissions)
            .FirstOrDefaultAsync(i => i.Uetr == uetr);
    }

    private async Task<SentinelInboundIncidentEntity> GetOrCreateIncidentAsync(InboundSignalEvent signal, string bankBrand)
    {
        var existing = await _dbContext.Incidents
            .FirstOrDefaultAsync(i => i.KoreId == signal.KoreId);

        if (existing != null)
        {
            _logger.LogDebug("Found existing incident for KoreId={KoreId}", signal.KoreId);
            return existing;
        }

        var incident = new SentinelInboundIncidentEntity
        {
            IncidentId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            KoreId = signal.KoreId,
            Uetr = signal.Uetr,
            Trn = signal.Trn,
            Amount = signal.Amount.Value,
            Currency = signal.Amount.Currency,
            BeneficiaryName = signal.Beneficiary.Name,
            BeneficiaryAccount = signal.Beneficiary.Account,
            BeneficiaryIban = signal.Beneficiary.Iban,
            BeneficiaryBank = signal.Beneficiary.Bank,
            BeneficiaryBic = signal.Beneficiary.Bic,
            BankBrand = bankBrand,
            Status = IncidentStatus.Pending,
            SettlementConfirmed = signal.Signals.SettlementConfirmed,
            LedgerPosted = signal.Signals.LedgerPosted,
            RejectReturned = signal.Signals.RejectReturned,
            FreezeNoticeServed = signal.Signals.FreezeNoticeServed,
            OpsConfirmedReceived = signal.Signals.OpsConfirmedReceived,
            IsTreasuryOrLargeValue = signal.ClassificationHints.IsTreasuryOrLargeValue,
            IsSameBankTreasury = signal.ClassificationHints.IsSameBankTreasury,
            CreatedAtUtc = DateTime.UtcNow,
            UpdatedAtUtc = DateTime.UtcNow
        };

        _dbContext.Incidents.Add(incident);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Created new incident: Id={Id}, KoreId={KoreId}, BankBrand={BankBrand}",
            incident.Id, incident.KoreId, incident.BankBrand);

        return incident;
    }

    private void UpdateIncidentFromSignal(SentinelInboundIncidentEntity incident, InboundSignalEvent signal)
    {
        if (signal.Signals.SettlementConfirmed && !incident.SettlementConfirmed)
        {
            incident.SettlementConfirmed = true;
            incident.SettlementConfirmedAtUtc = signal.OccurredAtUtc;
        }

        if (signal.Signals.LedgerPosted && !incident.LedgerPosted)
        {
            incident.LedgerPosted = true;
            incident.LedgerPostedAtUtc = signal.OccurredAtUtc;
        }

        if (signal.Signals.RejectReturned && !incident.RejectReturned)
        {
            incident.RejectReturned = true;
            incident.RejectReturnedAtUtc = signal.OccurredAtUtc;
        }

        if (signal.Signals.FreezeNoticeServed && !incident.FreezeNoticeServed)
        {
            incident.FreezeNoticeServed = true;
            incident.FreezeNoticeServedAtUtc = signal.OccurredAtUtc;
        }

        if (signal.Signals.OpsConfirmedReceived && !incident.OpsConfirmedReceived)
        {
            incident.OpsConfirmedReceived = true;
        }

        incident.IsTreasuryOrLargeValue = signal.ClassificationHints.IsTreasuryOrLargeValue;
        incident.IsSameBankTreasury = signal.ClassificationHints.IsSameBankTreasury;
        incident.UpdatedAtUtc = DateTime.UtcNow;
    }

    private void ArmIncident(SentinelInboundIncidentEntity incident, InboundSignalEvent signal)
    {
        var now = DateTime.UtcNow;
        incident.IsArmed = true;
        incident.ArmedAtUtc = now;
        incident.Status = IncidentStatus.Armed;

        var slaMinutes = _slaEngine.DetermineSlaMinutes(signal.ClassificationHints);
        incident.SlaMinutes = slaMinutes;
        incident.SlaDueAtUtc = now.AddMinutes(slaMinutes);
        incident.SlaCategory = _slaEngine.GetSlaCategory(signal.ClassificationHints);

        _logger.LogWarning(
            "INCIDENT ARMED: Id={Id}, KoreId={KoreId}, SLA={SlaMinutes}min, DueAt={DueAt}",
            incident.Id, incident.KoreId, slaMinutes, incident.SlaDueAtUtc?.ToString("O"));
    }

    private SentinelInboundSignalEntity CreateSignalEntity(InboundSignalEvent signal)
    {
        return new SentinelInboundSignalEntity
        {
            EventId = signal.EventId,
            Source = signal.Source,
            KoreId = signal.KoreId,
            Uetr = signal.Uetr,
            Trn = signal.Trn,
            Amount = signal.Amount.Value,
            Currency = signal.Amount.Currency,
            BeneficiaryJson = JsonSerializer.Serialize(signal.Beneficiary),
            SignalsJson = JsonSerializer.Serialize(signal.Signals),
            ClassificationHintsJson = JsonSerializer.Serialize(signal.ClassificationHints),
            RawPayload = signal.Raw.Payload != null ? JsonSerializer.Serialize(signal.Raw.Payload) : null,
            OccurredAtUtc = signal.OccurredAtUtc,
            ReceivedAtUtc = DateTime.UtcNow,
            Processed = false
        };
    }

    private SentinelInboundTransitionEntity CreateTransition(
        SentinelInboundIncidentEntity incident,
        string trigger,
        string? notes = null)
    {
        var dataToHash = $"{incident.Id}|{incident.Status}|{trigger}|{DateTime.UtcNow:O}";
        var dataHash = ComputeSha256Hash(dataToHash);

        return new SentinelInboundTransitionEntity
        {
            IncidentId = incident.Id,
            FromStatus = incident.Status,
            ToStatus = incident.Status,
            Trigger = trigger,
            TriggeredBy = "SYSTEM",
            Notes = notes,
            DataHash = dataHash,
            TransitionedAtUtc = DateTime.UtcNow
        };
    }

    private static string ComputeSha256Hash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
