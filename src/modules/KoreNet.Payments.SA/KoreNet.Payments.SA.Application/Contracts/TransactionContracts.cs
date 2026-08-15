using KoreNet.Payments.SA.Core.Enums;

namespace KoreNet.Payments.SA.Application.Contracts;

public sealed record CreateTransactionCommand
{
    public required Guid TenantId { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }
    public required TransactionType TransactionType { get; init; }
    public required ClearingRail ClearingRail { get; init; }
    public required string Uetr { get; init; }
    public string? DebtorAccountNumber { get; init; }
    public string? DebtorBranchCode { get; init; }
    public string? DebtorBankName { get; init; }
    public string? DebtorAccountHolder { get; init; }
    public string? CreditorAccountNumber { get; init; }
    public string? CreditorBranchCode { get; init; }
    public string? CreditorBankName { get; init; }
    public string? CreditorAccountHolder { get; init; }
    public string? CreditorSwiftBic { get; init; }
    public string? RemittanceInformation { get; init; }
    public string? ExternalReference { get; init; }
    public DateTime? ValueDate { get; init; }
    public string Actor { get; init; } = "system";
}

public sealed record UpdateTransactionCommand
{
    public required Guid TransactionId { get; init; }
    public required Guid TenantId { get; init; }
    public string? RemittanceInformation { get; init; }
    public string? ExternalReference { get; init; }
    public DateTime? ValueDate { get; init; }
    public string Actor { get; init; } = "system";
}

public sealed record AdvanceVisibilityCommand
{
    public required Guid TransactionId { get; init; }
    public required Guid TenantId { get; init; }
    public required VisibilityState TargetState { get; init; }
    public required string Reason { get; init; }
    public string Actor { get; init; } = "system";
}

public sealed record SettleTransactionCommand
{
    public required Guid TransactionId { get; init; }
    public required Guid TenantId { get; init; }
    public required string SettlementReference { get; init; }
    public decimal? SettlementAmount { get; init; }
    public string? SettlementCurrency { get; init; }
    public string Actor { get; init; } = "system";
}

public sealed record RecordComplianceCheckCommand
{
    public required Guid TransactionId { get; init; }
    public required Guid TenantId { get; init; }
    public required ComplianceEventType EventType { get; init; }
    public required ComplianceOutcome Outcome { get; init; }
    public string? RuleId { get; init; }
    public string? RuleName { get; init; }
    public string? Details { get; init; }
    public string? RiskScore { get; init; }
    public string? ScreeningProvider { get; init; }
    public string? ScreeningReference { get; init; }
    public string? JurisdictionCode { get; init; }
    public string Actor { get; init; } = "system";
}

public sealed record QueryTransactionsRequest
{
    public required Guid TenantId { get; init; }
    public VisibilityState? VisibilityState { get; init; }
    public TransactionStatus? Status { get; init; }
    public string? KoreId { get; init; }
    public string? Uetr { get; init; }
    public string? Uip { get; init; }
    public string? Beneficiary { get; init; }
    public string? BeneficiaryAccount { get; init; }
    public string? ExternalReference { get; init; }
    public int Skip { get; init; } = 0;
    public int Take { get; init; } = 50;
}

public sealed record TransactionDto
{
    public required Guid Id { get; init; }
    public required Guid TenantId { get; init; }
    public required string KoreId { get; init; }
    public string? Uetr { get; init; }
    public string? Uip { get; init; }
    public string? ExternalReference { get; init; }
    public required string TransactionType { get; init; }
    public required string Status { get; init; }
    public required string VisibilityState { get; init; }
    public required string HoldState { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }
    public decimal? SettlementAmount { get; init; }
    public string? SettlementCurrency { get; init; }
    public string? DebtorAccountNumber { get; init; }
    public string? DebtorBankName { get; init; }
    public string? DebtorAccountHolder { get; init; }
    public string? CreditorAccountNumber { get; init; }
    public string? CreditorBankName { get; init; }
    public string? CreditorAccountHolder { get; init; }
    public string? ClearingRail { get; init; }
    public string? RemittanceInformation { get; init; }
    public DateTime? ValueDate { get; init; }
    public DateTime? SettlementDate { get; init; }
    public string? SettlementReference { get; init; }
    public int EscalationTier { get; init; }
    public DateTime CreatedAt { get; init; }
    public string CreatedBy { get; init; } = string.Empty;
    public DateTime? UpdatedAt { get; init; }
}

public sealed record TransactionListResult
{
    public required IReadOnlyList<TransactionDto> Items { get; init; }
    public required int TotalCount { get; init; }
}

public sealed record CommandResult
{
    public bool IsSuccess { get; init; }
    public Guid? EntityId { get; init; }
    public string? Error { get; init; }
    public IReadOnlyList<string> ValidationErrors { get; init; } = Array.Empty<string>();

    public static CommandResult Success(Guid entityId) => new() { IsSuccess = true, EntityId = entityId };
    public static CommandResult Failure(string error) => new() { IsSuccess = false, Error = error };
    public static CommandResult ValidationFailure(IReadOnlyList<string> errors) => new() { IsSuccess = false, ValidationErrors = errors };
}
