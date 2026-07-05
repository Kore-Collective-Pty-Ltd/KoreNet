using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Events;
using KoreNet.Payments.SA.Core.ValueObjects;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Payments.SA.Core.Entities;

public sealed class Transaction : BaseEntity
{
    public string KoreId { get; private set; } = string.Empty;
    public string? Uetr { get; private set; }
    public string? Uip { get; private set; }
    public string? ExternalReference { get; private set; }
    public TransactionType TransactionType { get; private set; }
    public TransactionStatus Status { get; private set; }
    public VisibilityState VisibilityState { get; private set; }
    public HoldState HoldState { get; private set; }
    public decimal Amount { get; private set; }
    public string Currency { get; private set; } = "ZAR";
    public decimal? SettlementAmount { get; private set; }
    public string? SettlementCurrency { get; private set; }
    public string? DebtorAccountNumber { get; private set; }
    public string? DebtorBranchCode { get; private set; }
    public string? DebtorBankName { get; private set; }
    public string? DebtorAccountHolder { get; private set; }
    public string? CreditorAccountNumber { get; private set; }
    public string? CreditorBranchCode { get; private set; }
    public string? CreditorBankName { get; private set; }
    public string? CreditorAccountHolder { get; private set; }
    public string? CreditorSwiftBic { get; private set; }
    public ClearingRail ClearingRail { get; private set; }
    public string? RemittanceInformation { get; private set; }
    public string? InstructionId { get; private set; }
    public string? EndToEndId { get; private set; }
    public DateTime? ValueDate { get; private set; }
    public DateTime? SettlementDate { get; private set; }
    public DateTime? ClearingTimestamp { get; private set; }
    public string? SettlementReference { get; private set; }
    public string? BankservTransactionCode { get; private set; }
    public int EscalationTier { get; private set; }
    public string? EscalationReason { get; private set; }

    private Transaction() { }

    public static Transaction Create(
        Guid tenantId,
        string koreId,
        TransactionType transactionType,
        decimal amount,
        string currency,
        ClearingRail clearingRail,
        BankAccount? debtor = null,
        BankAccount? creditor = null,
        string? uetr = null,
        string? externalReference = null,
        string? remittanceInformation = null,
        DateTime? valueDate = null,
        string actor = "system")
    {
        if (amount <= 0)
            throw new ArgumentException("Transaction amount must be positive.", nameof(amount));
        if (string.IsNullOrWhiteSpace(koreId))
            throw new ArgumentException("KoreId is required.", nameof(koreId));

        var transaction = new Transaction
        {
            KoreId = koreId,
            Uetr = NormalizeUuid(uetr) ?? Guid.CreateVersion7().ToString("D"),
            Uip = Guid.CreateVersion7().ToString("D"),
            ExternalReference = externalReference,
            TransactionType = transactionType,
            Status = TransactionStatus.Initiated,
            VisibilityState = VisibilityState.NotVisible,
            HoldState = HoldState.None,
            Amount = Math.Round(amount, 4),
            Currency = currency.ToUpperInvariant(),
            ClearingRail = clearingRail,
            RemittanceInformation = remittanceInformation,
            ValueDate = valueDate ?? DateTime.UtcNow.Date,
            EndToEndId = Guid.CreateVersion7().ToString("N")[..16].ToUpperInvariant(),
            InstructionId = $"INSTR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.CreateVersion7().ToString("N")[..8].ToUpperInvariant()}"
        };

        if (debtor is not null)
        {
            transaction.DebtorAccountNumber = debtor.AccountNumber;
            transaction.DebtorBranchCode = debtor.BranchCode;
            transaction.DebtorBankName = debtor.BankName;
            transaction.DebtorAccountHolder = debtor.AccountHolder;
        }

        if (creditor is not null)
        {
            transaction.CreditorAccountNumber = creditor.AccountNumber;
            transaction.CreditorBranchCode = creditor.BranchCode;
            transaction.CreditorBankName = creditor.BankName;
            transaction.CreditorAccountHolder = creditor.AccountHolder;
            transaction.CreditorSwiftBic = creditor.SwiftBic;
        }

        transaction.SetTenant(tenantId);
        transaction.SetAudit(actor);

        transaction.RaiseDomainEvent(new TransactionCreatedEvent
        {
            TransactionId = transaction.Id,
            TenantId = tenantId,
            Amount = amount,
            Currency = currency,
            TransactionType = transactionType,
            ExternalReference = externalReference,
            KoreId = koreId
        });

        return transaction;
    }

    public void AdvanceVisibility(VisibilityState targetState, string reason, string actor)
    {
        ValidateVisibilityTransition(targetState);

        var previousState = VisibilityState;
        VisibilityState = targetState;
        SetAudit(actor);

        if (targetState == VisibilityState.Available)
            Status = TransactionStatus.Settled;
        if (targetState == VisibilityState.Spendable)
            Status = TransactionStatus.Completed;

        RaiseDomainEvent(new VisibilityStateChangedEvent
        {
            TransactionId = Id,
            TenantId = TenantId,
            PreviousState = previousState,
            NewState = targetState,
            Reason = reason,
            Actor = actor
        });
    }

    public void MarkAsSettled(
        string settlementReference,
        decimal? settlementAmount = null,
        string? settlementCurrency = null,
        string actor = "system")
    {
        if (Status == TransactionStatus.Settled || Status == TransactionStatus.Completed)
            return;

        Status = TransactionStatus.Settled;
        SettlementReference = settlementReference;
        SettlementDate = DateTime.UtcNow;
        ClearingTimestamp = DateTime.UtcNow;

        if (settlementAmount.HasValue)
        {
            SettlementAmount = Math.Round(settlementAmount.Value, 4);
            SettlementCurrency = settlementCurrency?.ToUpperInvariant() ?? Currency;
        }
        else
        {
            SettlementAmount = Amount;
            SettlementCurrency = Currency;
        }

        SetAudit(actor);

        RaiseDomainEvent(new TransactionSettledEvent
        {
            TransactionId = Id,
            TenantId = TenantId,
            Amount = SettlementAmount.Value,
            Currency = SettlementCurrency,
            ClearingRail = ClearingRail,
            SettlementReference = settlementReference
        });
    }

    public void ApplyHold(HoldState hold, string actor)
    {
        if (hold == HoldState.None)
            throw new InvalidOperationException("Use ReleaseHold to remove holds.");

        HoldState = hold;
        SetAudit(actor);
    }

    public void ReleaseHold(string actor)
    {
        HoldState = HoldState.None;
        SetAudit(actor);
    }

    public void Escalate(int tier, string reason, string? assignedTo, string actor)
    {
        if (tier < 1 || tier > 6)
            throw new ArgumentOutOfRangeException(nameof(tier), "Escalation tier must be between 1 and 6.");

        EscalationTier = tier;
        EscalationReason = reason;
        SetAudit(actor);

        RaiseDomainEvent(new TransactionEscalatedEvent
        {
            TransactionId = Id,
            TenantId = TenantId,
            EscalationTier = tier,
            Reason = reason,
            AssignedTo = assignedTo
        });
    }

    public void Cancel(string reason, string actor)
    {
        if (Status == TransactionStatus.Completed)
            throw new InvalidOperationException("Cannot cancel a completed transaction.");

        Status = TransactionStatus.Cancelled;
        SetAudit(actor);
    }

    public void Fail(string reason, string actor)
    {
        Status = TransactionStatus.Failed;
        SetAudit(actor);
    }

    public void SetBankservTransactionCode(string code)
    {
        BankservTransactionCode = code;
    }

    public void NormalizeUetrFormat(string actor)
    {
        if (Uetr is not null)
        {
            var normalized = NormalizeUuid(Uetr);
            if (normalized != Uetr)
            {
                Uetr = normalized;
                SetAudit(actor);
            }
        }
    }

    public void SetUip(string uip, string actor)
    {
        if (string.IsNullOrWhiteSpace(uip))
            throw new ArgumentException("UIP cannot be null or whitespace.", nameof(uip));
        Uip = NormalizeUuid(uip) ?? uip;
        SetAudit(actor);
    }

    public void EnsureUip(string actor)
    {
        if (string.IsNullOrWhiteSpace(Uip))
        {
            Uip = Guid.CreateVersion7().ToString("D");
            SetAudit(actor);
        }
    }

    private static string? NormalizeUuid(string? value)
    {
        if (string.IsNullOrWhiteSpace(value)) return null;
        var cleaned = value.Replace("-", "");
        if (cleaned.Length == 32 && Guid.TryParse(cleaned, out var guid))
            return guid.ToString("D");
        return value;
    }

    private void ValidateVisibilityTransition(VisibilityState targetState)
    {
        var isValid = (VisibilityState, targetState) switch
        {
            (VisibilityState.NotVisible, VisibilityState.Visible) => true,
            (VisibilityState.Visible, VisibilityState.Dependable) => true,
            (VisibilityState.Dependable, VisibilityState.Available) => true,
            (VisibilityState.Available, VisibilityState.Spendable) => true,
            _ => false
        };

        if (!isValid)
        {
            throw new InvalidOperationException(
                $"Invalid visibility transition from {VisibilityState} to {targetState}. " +
                $"Valid pipeline: NOT_VISIBLE -> VISIBLE -> DEPENDABLE -> AVAILABLE -> SPENDABLE");
        }

        if (HoldState != HoldState.None && targetState >= VisibilityState.Available)
        {
            throw new InvalidOperationException(
                $"Cannot advance to {targetState} while hold state is {HoldState}. Release the hold first.");
        }
    }
}
