using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Sovereign Treasury - Manages budgets, guarantees, reserve allocations, and systemic insurance fund.
/// Constitutional constraint: Cannot compel Central Bank to issue money.
/// </summary>
public class SovereignTreasury
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation Sovereign Treasury";
    public string Code { get; set; } = "KNST";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public decimal TotalBudget { get; set; }
    public decimal AllocatedBudget { get; set; }
    public decimal AvailableBudget { get; set; }
    public string BaseCurrency { get; set; } = "EUR";
    
    public decimal TreasuryCeiling { get; set; }
    public decimal CurrentDebt { get; set; }
    public decimal DebtCeiling { get; set; }
    
    public List<Budget> Budgets { get; set; } = new();
    public List<SovereignGuarantee> Guarantees { get; set; } = new();
    public List<ReserveAllocation> ReserveAllocations { get; set; } = new();
    public List<TreasuryTransaction> Transactions { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public string TreasurerSecretaryId { get; set; } = string.Empty;
    public string TreasurerSecretaryName { get; set; } = string.Empty;
    
    public DateTime FiscalYearStart { get; set; }
    public DateTime FiscalYearEnd { get; set; }
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Budget allocation within the Treasury.
/// </summary>
public class Budget
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid TreasuryId { get; set; }
    public string BudgetCode { get; set; } = string.Empty;
    public string BudgetName { get; set; } = string.Empty;
    
    public BudgetCategory Category { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public decimal AllocatedAmount { get; set; }
    public decimal SpentAmount { get; set; }
    public decimal CommittedAmount { get; set; }
    public decimal AvailableAmount => AllocatedAmount - SpentAmount - CommittedAmount;
    public string Currency { get; set; } = "EUR";
    
    public DateTime FiscalYearStart { get; set; }
    public DateTime FiscalYearEnd { get; set; }
    
    public Guid? ApprovedByProposalId { get; set; }
    public DateTime ApprovedAtUtc { get; set; }
    public string ApprovedBy { get; set; } = string.Empty;
    
    public List<BudgetLineItem> LineItems { get; set; } = new();
    public List<BudgetTransfer> Transfers { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public bool IsFrozen { get; set; }
    public string? FreezeReason { get; set; }
    
    public string BudgetHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Line item within a budget.
/// </summary>
public class BudgetLineItem
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid BudgetId { get; set; }
    public string LineItemCode { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal AllocatedAmount { get; set; }
    public decimal SpentAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string ResponsibleParty { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Transfer between budgets.
/// </summary>
public class BudgetTransfer
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid SourceBudgetId { get; set; }
    public Guid DestinationBudgetId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string Justification { get; set; } = string.Empty;
    public string ApprovedBy { get; set; } = string.Empty;
    public DateTime ApprovedAtUtc { get; set; }
    public DateTime ExecutedAtUtc { get; set; }
    public string TransferHash { get; set; } = string.Empty;
}

/// <summary>
/// Sovereign guarantee issued by the Treasury.
/// </summary>
public class SovereignGuarantee
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid TreasuryId { get; set; }
    public string GuaranteeNumber { get; set; } = string.Empty;
    
    public GuaranteeType Type { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public string BeneficiaryId { get; set; } = string.Empty;
    public string BeneficiaryName { get; set; } = string.Empty;
    public string ObligorId { get; set; } = string.Empty;
    public string ObligorName { get; set; } = string.Empty;
    
    public decimal GuaranteeAmount { get; set; }
    public decimal? MaximumLiability { get; set; }
    public decimal CoveragePercentage { get; set; } = 100m;
    public string Currency { get; set; } = "EUR";
    
    public string UnderlyingObligation { get; set; } = string.Empty;
    public string? UnderlyingObligationReference { get; set; }
    
    public DateTime IssuedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime ExpiryDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    public bool IsCalled { get; set; }
    public DateTime? CalledAtUtc { get; set; }
    public decimal? CalledAmount { get; set; }
    public decimal? PaidAmount { get; set; }
    public DateTime? PaidAtUtc { get; set; }
    
    public Guid? ApprovedByProposalId { get; set; }
    public string ApprovedBy { get; set; } = string.Empty;
    
    public List<GuaranteeEvent> Events { get; set; } = new();
    
    public string GuaranteeHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Event related to a guarantee.
/// </summary>
public class GuaranteeEvent
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid GuaranteeId { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal? Amount { get; set; }
    public DateTime EventDateUtc { get; set; } = DateTime.UtcNow;
    public string RecordedBy { get; set; } = string.Empty;
    public string EventHash { get; set; } = string.Empty;
}

/// <summary>
/// Reserve allocation from the Treasury.
/// </summary>
public class ReserveAllocation
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid TreasuryId { get; set; }
    public string AllocationCode { get; set; } = string.Empty;
    
    public string Purpose { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public decimal AllocatedAmount { get; set; }
    public decimal UtilizedAmount { get; set; }
    public decimal AvailableAmount => AllocatedAmount - UtilizedAmount;
    public string Currency { get; set; } = "EUR";
    
    public string DestinationEntityId { get; set; } = string.Empty;
    public string DestinationEntityName { get; set; } = string.Empty;
    
    public DateTime AllocatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ExpiresAtUtc { get; set; }
    
    public Guid? ApprovedByProposalId { get; set; }
    public string ApprovedBy { get; set; } = string.Empty;
    
    public bool IsActive { get; set; } = true;
    public bool IsRevoked { get; set; }
    public string? RevocationReason { get; set; }
    
    public string AllocationHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Transaction recorded by the Treasury.
/// </summary>
public class TreasuryTransaction
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid TreasuryId { get; set; }
    public Guid? BudgetId { get; set; }
    public string TransactionReference { get; set; } = string.Empty;
    
    public string TransactionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string CounterpartyId { get; set; } = string.Empty;
    public string CounterpartyName { get; set; } = string.Empty;
    
    public DateTime TransactionDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime ValueDateUtc { get; set; }
    
    public string AuthorizedBy { get; set; } = string.Empty;
    public string ExecutedBy { get; set; } = string.Empty;
    
    public string TransactionHash { get; set; } = string.Empty;
    public string? PreviousTransactionHash { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}
