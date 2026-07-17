using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Services;

public sealed class PostingEscalationService : IPostingEscalationService
{
    private readonly IPaymentsUnitOfWork _unitOfWork;
    private readonly ILogger<PostingEscalationService> _logger;

    private static readonly Dictionary<int, (TimeSpan SlaWindow, string Label, string Action)> EscalationTiers = new()
    {
        { 1, (TimeSpan.FromHours(24), "T1-Observation", "Monitor and log") },
        { 2, (TimeSpan.FromHours(48), "T2-Technical Nudge", "Automated retry and ops notification") },
        { 3, (TimeSpan.FromHours(72), "T3-Ops Escalation", "Operations team direct intervention") },
        { 4, (TimeSpan.FromHours(96), "T4-Compliance Notice", "Compliance officer notification") },
        { 5, (TimeSpan.FromHours(120), "T5-Executive Notice", "Executive management notification") },
        { 6, (TimeSpan.FromHours(168), "T6-Regulatory Readiness", "Human gate - manual approval required") }
    };

    public PostingEscalationService(
        IPaymentsUnitOfWork unitOfWork,
        ILogger<PostingEscalationService> logger)
    {
        _unitOfWork = unitOfWork;
        _logger = logger;
    }

    public async Task<EscalationResult> EvaluateAndEscalateAsync(
        Transaction transaction,
        CancellationToken ct = default)
    {
        var elapsed = DateTime.UtcNow - transaction.CreatedAt;
        var currentTier = transaction.EscalationTier;
        var targetTier = DetermineEscalationTier(elapsed, transaction);

        if (targetTier <= currentTier)
        {
            return new EscalationResult
            {
                TransactionId = transaction.Id,
                IsEscalated = false,
                Tier = currentTier,
                Reason = "No escalation needed",
                SlaRemaining = GetSlaRemaining(currentTier, elapsed)
            };
        }

        var tierInfo = EscalationTiers[targetTier];
        string? assignedTo = targetTier switch
        {
            6 => "bryan@korenet.cloud",
            5 => "executive-team@korenet.cloud",
            >= 4 => "compliance-team@korenet.cloud",
            _ => null
        };

        var reason = $"{tierInfo.Label}: Transaction {transaction.KoreId} has been pending for {elapsed.TotalHours:F1}h. Action: {tierInfo.Action}";

        transaction.Escalate(targetTier, reason, assignedTo, "posting-escalation-service");
        _unitOfWork.Transactions.Update(transaction);
        await _unitOfWork.SaveChangesAsync(ct);

        _logger.LogWarning(
            "Transaction escalated: {TransactionId} Tier={Tier} ({Label}) Elapsed={Elapsed:F1}h",
            transaction.Id, targetTier, tierInfo.Label, elapsed.TotalHours);

        return new EscalationResult
        {
            TransactionId = transaction.Id,
            IsEscalated = true,
            Tier = targetTier,
            Reason = reason,
            AssignedTo = assignedTo,
            SlaRemaining = GetSlaRemaining(targetTier, elapsed)
        };
    }

    public async Task<DocumentGenerationResult> GenerateEscalationDocumentAsync(
        Transaction transaction,
        int escalationTier,
        CancellationToken ct = default)
    {
        var complianceEvents = await _unitOfWork.ComplianceEvents.GetByTransactionIdAsync(transaction.Id, ct);
        var visibilityLogs = await _unitOfWork.VisibilityStateLogs.GetByTransactionIdAsync(transaction.Id, ct);
        var clearingConfirmations = await _unitOfWork.ClearingConfirmations.GetByTransactionIdAsync(transaction.Id, ct);

        var tierInfo = EscalationTiers.GetValueOrDefault(escalationTier, (TimeSpan.Zero, "Unknown", "Unknown"));
        var tierLabel = tierInfo.Item2;
        var tierAction = tierInfo.Item3;

        var document = new
        {
            header = new
            {
                title = $"POSTING ESCALATION REPORT - {tierLabel}",
                generated_at = DateTime.UtcNow.ToString("O"),
                transaction_id = transaction.Id,
                kore_id = transaction.KoreId,
                uetr = transaction.Uetr,
                escalation_tier = escalationTier,
                escalation_label = tierLabel,
                sla_action = tierAction
            },
            transaction_details = new
            {
                amount = transaction.Amount,
                currency = transaction.Currency,
                transaction_type = transaction.TransactionType.ToString(),
                status = transaction.Status.ToString(),
                visibility_state = transaction.VisibilityState.ToString(),
                hold_state = transaction.HoldState.ToString(),
                clearing_rail = transaction.ClearingRail.ToString(),
                created_at = transaction.CreatedAt.ToString("O"),
                value_date = transaction.ValueDate?.ToString("O"),
                settlement_date = transaction.SettlementDate?.ToString("O"),
                debtor = new { account = transaction.DebtorAccountNumber, bank = transaction.DebtorBankName, holder = transaction.DebtorAccountHolder },
                creditor = new { account = transaction.CreditorAccountNumber, bank = transaction.CreditorBankName, holder = transaction.CreditorAccountHolder }
            },
            compliance_history = complianceEvents.Select(e => new
            {
                event_type = e.EventType.ToString(),
                outcome = e.Outcome.ToString(),
                rule_id = e.RuleId,
                details = e.Details,
                risk_score = e.RiskScore,
                created_at = e.CreatedAt.ToString("O")
            }),
            visibility_timeline = visibilityLogs.Select(l => new
            {
                previous_state = l.PreviousState.ToString(),
                new_state = l.NewState.ToString(),
                reason = l.Reason,
                actor = l.Actor,
                created_at = l.CreatedAt.ToString("O")
            }),
            clearing_confirmations = clearingConfirmations.Select(c => new
            {
                clearing_rail = c.ClearingRail.ToString(),
                confirmation_reference = c.ConfirmationReference,
                is_successful = c.IsSuccessful,
                response_code = c.ResponseCode,
                timestamp = c.ConfirmationTimestamp.ToString("O")
            })
        };

        var jsonContent = JsonSerializer.Serialize(document, new JsonSerializerOptions
        {
            WriteIndented = true,
            PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower
        });

        var contentBytes = Encoding.UTF8.GetBytes(jsonContent);
        var hash = Convert.ToHexString(SHA256.HashData(contentBytes)).ToLowerInvariant();

        return new DocumentGenerationResult
        {
            TransactionId = transaction.Id,
            DocumentType = $"escalation-report-t{escalationTier}",
            Content = contentBytes,
            ContentType = "application/json",
            FileName = $"escalation-{transaction.KoreId}-T{escalationTier}-{DateTime.UtcNow:yyyyMMddHHmmss}.json",
            Hash = hash
        };
    }

    private static int DetermineEscalationTier(TimeSpan elapsed, Transaction transaction)
    {
        if (transaction.HoldState != HoldState.None)
        {
            if (elapsed > TimeSpan.FromHours(120)) return 5;
            if (elapsed > TimeSpan.FromHours(72)) return 4;
            if (elapsed > TimeSpan.FromHours(24)) return 3;
            return 2;
        }

        foreach (var tier in EscalationTiers.OrderByDescending(t => t.Key))
        {
            if (elapsed >= tier.Value.SlaWindow)
                return tier.Key;
        }

        return 0;
    }

    private static TimeSpan? GetSlaRemaining(int currentTier, TimeSpan elapsed)
    {
        var nextTier = currentTier + 1;
        if (!EscalationTiers.TryGetValue(nextTier, out var tierInfo))
            return null;

        var remaining = tierInfo.SlaWindow - elapsed;
        return remaining > TimeSpan.Zero ? remaining : TimeSpan.Zero;
    }
}
