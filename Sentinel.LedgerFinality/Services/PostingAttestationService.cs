using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Models;

namespace Sentinel.LedgerFinality.Services;

/// <summary>
/// Phase 2: Posting Attestation Enforcement Service
/// Introduces external accountability by requiring banks to attest to posting status.
/// Rules: Silence = refusal, Refusal = escalation trigger, Attestation absence after SLA = violation.
/// </summary>
public interface IPostingAttestationService
{
    Task<PostingAttestation> RequestAttestationAsync(Guid transactionId, string bankCode, string bankName);
    Task<PostingAttestation> RecordAttestationResponseAsync(Guid attestationId, PostingAttestationResponse response);
    Task<IEnumerable<PostingAttestation>> GetPendingAttestationsAsync();
    Task<IEnumerable<PostingAttestation>> GetOverdueAttestationsAsync();
    Task ProcessOverdueAttestationsAsync();
    Task SendAttestationReminderAsync(Guid attestationId);
}

public class PostingAttestationService : IPostingAttestationService
{
    private readonly FabricDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly ILogger<PostingAttestationService> _logger;

    // Default SLA for attestation response (24 hours)
    private const int DefaultAttestationSlaHours = 24;
    
    // Maximum reminders before marking as SILENT
    private const int MaxReminders = 3;

    public PostingAttestationService(
        FabricDbContext dbContext,
        ILickSignatureService lickService,
        ILedgerStateMachineService stateMachineService,
        ILogger<PostingAttestationService> logger)
    {
        _dbContext = dbContext;
        _lickService = lickService;
        _stateMachineService = stateMachineService;
        _logger = logger;
    }

    public async Task<PostingAttestation> RequestAttestationAsync(
        Guid transactionId,
        string bankCode,
        string bankName)
    {
        var transaction = await _dbContext.LedgerFinalityTransactions.FindAsync(transactionId);
        if (transaction == null)
        {
            throw new ArgumentException($"Transaction {transactionId} not found");
        }

        // Calculate SLA deadline based on rail type
        var slaHours = GetSlaHoursForRail(transaction.RailType);
        var slaDeadline = DateTime.UtcNow.AddHours(slaHours);

        var attestation = new PostingAttestation
        {
            TransactionId = transactionId,
            BankCode = bankCode,
            BankName = bankName,
            Status = PostingAttestationStatus.PENDING,
            IssuerType = "SYSTEM",
            RequestedAt = DateTime.UtcNow,
            SlaDeadline = slaDeadline,
            ReminderCount = 0
        };

        // Generate LICK signature
        var signatureData = $"{attestation.Id}|{transactionId}|{bankCode}|{attestation.RequestedAt:O}";
        attestation.LickSignature = await _lickService.GenerateSignatureAsync(signatureData);
        attestation.RecordHash = ComputeHash(signatureData);

        _dbContext.LedgerFinalityPostingAttestations.Add(attestation);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Requested posting attestation {AttestationId} from bank {BankCode} for transaction {TransactionId}. SLA deadline: {Deadline}",
            attestation.Id, bankCode, transactionId, slaDeadline);

        return attestation;
    }

    public async Task<PostingAttestation> RecordAttestationResponseAsync(
        Guid attestationId,
        PostingAttestationResponse response)
    {
        var attestation = await _dbContext.LedgerFinalityPostingAttestations
            .Include(a => a.Transaction)
            .FirstOrDefaultAsync(a => a.Id == attestationId);

        if (attestation == null)
        {
            throw new ArgumentException($"Attestation {attestationId} not found");
        }

        attestation.Status = response.Status;
        attestation.Statement = response.Statement;
        attestation.IssuerId = response.IssuerId;
        attestation.IssuerName = response.IssuerName;
        attestation.IssuerType = response.IssuerType;
        attestation.BankSignature = response.BankSignature;
        attestation.RespondedAt = DateTime.UtcNow;
        attestation.WithinSla = DateTime.UtcNow <= attestation.SlaDeadline;
        attestation.RawResponseJson = JsonSerializer.Serialize(response);
        attestation.UpdatedAt = DateTime.UtcNow;

        // Update LICK signature
        var signatureData = $"{attestation.Id}|{attestation.Status}|{attestation.RespondedAt:O}";
        attestation.LickSignature = await _lickService.GenerateSignatureAsync(signatureData);
        attestation.RecordHash = ComputeHash(signatureData);

        // Handle response based on status
        switch (response.Status)
        {
            case PostingAttestationStatus.CONFIRMED:
                await HandleConfirmedAttestation(attestation);
                break;
                
            case PostingAttestationStatus.REFUSED:
                await HandleRefusedAttestation(attestation);
                break;
                
            case PostingAttestationStatus.SILENT:
                await HandleSilentAttestation(attestation);
                break;
        }

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Recorded attestation response {AttestationId} with status {Status} for transaction {TransactionId}",
            attestationId, response.Status, attestation.TransactionId);

        return attestation;
    }

    public async Task<IEnumerable<PostingAttestation>> GetPendingAttestationsAsync()
    {
        return await _dbContext.LedgerFinalityPostingAttestations
            .Where(a => a.Status == PostingAttestationStatus.PENDING)
            .Include(a => a.Transaction)
            .ToListAsync();
    }

    public async Task<IEnumerable<PostingAttestation>> GetOverdueAttestationsAsync()
    {
        var now = DateTime.UtcNow;
        return await _dbContext.LedgerFinalityPostingAttestations
            .Where(a => a.Status == PostingAttestationStatus.PENDING && a.SlaDeadline < now)
            .Include(a => a.Transaction)
            .ToListAsync();
    }

    public async Task ProcessOverdueAttestationsAsync()
    {
        var overdueAttestations = await GetOverdueAttestationsAsync();

        foreach (var attestation in overdueAttestations)
        {
            _logger.LogWarning(
                "Processing overdue attestation {AttestationId} for transaction {TransactionId}. Bank: {BankCode}",
                attestation.Id, attestation.TransactionId, attestation.BankCode);

            // Mark as SILENT (silence = refusal)
            attestation.Status = PostingAttestationStatus.SILENT;
            attestation.UpdatedAt = DateTime.UtcNow;
            attestation.WithinSla = false;

            // Trigger escalation
            await HandleSilentAttestation(attestation);
        }

        await _dbContext.SaveChangesAsync();
    }

    public async Task SendAttestationReminderAsync(Guid attestationId)
    {
        var attestation = await _dbContext.LedgerFinalityPostingAttestations.FindAsync(attestationId);
        if (attestation == null || attestation.Status != PostingAttestationStatus.PENDING)
        {
            return;
        }

        if (attestation.ReminderCount >= MaxReminders)
        {
            _logger.LogWarning(
                "Max reminders reached for attestation {AttestationId}. Marking as SILENT.",
                attestationId);
            
            attestation.Status = PostingAttestationStatus.SILENT;
            await HandleSilentAttestation(attestation);
            await _dbContext.SaveChangesAsync();
            return;
        }

        attestation.ReminderCount++;
        attestation.LastReminderAt = DateTime.UtcNow;
        attestation.UpdatedAt = DateTime.UtcNow;

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Sent reminder {ReminderCount} for attestation {AttestationId}",
            attestation.ReminderCount, attestationId);
    }

    private async Task HandleConfirmedAttestation(PostingAttestation attestation)
    {
        if (attestation.Transaction == null) return;

        // If attestation is confirmed, transition to POSTED state
        if (attestation.Transaction.CurrentState == LedgerState.SETTLED)
        {
            try
            {
                await _stateMachineService.TransitionStateAsync(
                    attestation.TransactionId,
                    LedgerState.POSTED,
                    new StateTransitionEvidence
                    {
                        EvidenceType = "POSTING_ATTESTATION_CONFIRMED",
                        TriggerEvidence = $"Bank {attestation.BankCode} confirmed posting: {attestation.Statement}"
                    });

                _logger.LogInformation(
                    "Transaction {TransactionId} transitioned to POSTED based on attestation {AttestationId}",
                    attestation.TransactionId, attestation.Id);

                // W6: record the bank-confirmed posting as a canonical
                // DestinationPosting fact so read/report surfaces can project
                // it by true evidence class. Never BeneficiaryCredit —
                // attestation statements are not the authenticated
                // beneficiary-credit evidence channel.
                try
                {
                    if (attestation.Transaction != null)
                    {
                        await SentinelLedgerFinalityTruthGuards.RecordDestinationPostingAsync(
                            attestation.Transaction, attestation);
                    }
                }
                catch (Exception truthEx)
                {
                    _logger.LogWarning(truthEx,
                        "Failed to record DestinationPosting truth fact for attestation {AttestationId}", attestation.Id);
                }
            }
            catch (LedgerStateMismatchException ex)
            {
                _logger.LogError(ex, "Failed to transition transaction {TransactionId} to POSTED", attestation.TransactionId);
            }
        }
    }

    private async Task HandleRefusedAttestation(PostingAttestation attestation)
    {
        attestation.HasTriggeredEscalation = true;
        attestation.EscalationTriggeredAt = DateTime.UtcNow;

        // Record violation event
        var violation = new LedgerViolationEvent
        {
            TransactionId = attestation.TransactionId,
            ViolationType = LedgerViolationType.ATTESTATION_REFUSED,
            ViolationCode = "ATT-REFUSED",
            Description = $"Bank {attestation.BankCode} explicitly refused to attest posting: {attestation.Statement}",
            Severity = 4,
            ResponsibleBankCode = attestation.BankCode,
            HasTriggeredAutoEscalation = true,
            AutoEscalationTriggeredAt = DateTime.UtcNow,
            RecordHash = ComputeHash($"{attestation.Id}|REFUSED|{DateTime.UtcNow:O}")
        };

        violation.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{violation.Id}|{violation.ViolationCode}|{violation.DetectedAt:O}");

        _dbContext.LedgerFinalityViolationEvents.Add(violation);

        // Update transaction violation status
        if (attestation.Transaction != null)
        {
            attestation.Transaction.IsInViolation = true;
            attestation.Transaction.ViolationType = LedgerViolationType.ATTESTATION_REFUSED;
            attestation.Transaction.ViolationDetectedAt = DateTime.UtcNow;
        }

        _logger.LogWarning(
            "Attestation {AttestationId} REFUSED by bank {BankCode}. Escalation triggered.",
            attestation.Id, attestation.BankCode);
    }

    private async Task HandleSilentAttestation(PostingAttestation attestation)
    {
        attestation.HasTriggeredEscalation = true;
        attestation.EscalationTriggeredAt = DateTime.UtcNow;

        // Record violation event - silence is treated as refusal
        var violation = new LedgerViolationEvent
        {
            TransactionId = attestation.TransactionId,
            ViolationType = LedgerViolationType.ATTESTATION_MISSING,
            ViolationCode = "ATT-SILENT",
            Description = $"Bank {attestation.BankCode} failed to respond to attestation request within SLA. Silence = refusal.",
            Severity = 4,
            SlaDeadline = attestation.SlaDeadline,
            SlaOverage = DateTime.UtcNow - attestation.SlaDeadline,
            ResponsibleBankCode = attestation.BankCode,
            HasTriggeredAutoEscalation = true,
            AutoEscalationTriggeredAt = DateTime.UtcNow,
            RecordHash = ComputeHash($"{attestation.Id}|SILENT|{DateTime.UtcNow:O}")
        };

        violation.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{violation.Id}|{violation.ViolationCode}|{violation.DetectedAt:O}");

        _dbContext.LedgerFinalityViolationEvents.Add(violation);

        // Update transaction violation status
        if (attestation.Transaction != null)
        {
            attestation.Transaction.IsInViolation = true;
            attestation.Transaction.ViolationType = LedgerViolationType.ATTESTATION_MISSING;
            attestation.Transaction.ViolationDetectedAt = DateTime.UtcNow;
        }

        _logger.LogWarning(
            "Attestation {AttestationId} marked SILENT for bank {BankCode}. SLA breached. Escalation triggered.",
            attestation.Id, attestation.BankCode);
    }

    private int GetSlaHoursForRail(string railType)
    {
        return railType switch
        {
            "FEDWIRE" => 4,
            "RTGS" => 4,
            "SEPA_INSTANT" => 1,
            "SWIFT" => 24,
            "INTERNAL" => 1,
            _ => DefaultAttestationSlaHours
        };
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

public class PostingAttestationResponse
{
    public PostingAttestationStatus Status { get; set; }
    public string? Statement { get; set; }
    public string IssuerType { get; set; } = "SYSTEM";
    public string? IssuerId { get; set; }
    public string? IssuerName { get; set; }
    public string? BankSignature { get; set; }
}
