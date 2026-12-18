namespace GeneralBenjii.Allocation.Module.Services;

/// <summary>
/// General Benjii Allocation Service Interface — Version 7.7.7
/// QU.E.S.T. system module for fund allocation orchestration
/// </summary>
public interface IBenjiiAllocationService
{
    Task<AllocationResult> CreateAllocationAsync(CreateAllocationRequest request, CancellationToken ct = default);
    Task<AllocationResult> ExecuteAllocationAsync(string allocationId, string lickSignature, CancellationToken ct = default);
    Task<AllocationResult> ApproveAllocationAsync(string allocationId, string approverId, string lickSignature, CancellationToken ct = default);
    Task<AllocationResult> RejectAllocationAsync(string allocationId, string rejecterId, string reason, CancellationToken ct = default);
    Task<AllocationResult> ReverseAllocationAsync(string allocationId, string reverserId, string reason, string lickSignature, CancellationToken ct = default);
    Task<AllocationEntity?> GetAllocationAsync(string allocationId, CancellationToken ct = default);
    Task<List<AllocationEntity>> QueryAllocationsAsync(AllocationQuery query, CancellationToken ct = default);
    Task<AllocationSummary> GetAllocationSummaryAsync(string portfolioId, CancellationToken ct = default);
    Task<AllocationResult> RebalancePortfolioAsync(string portfolioId, RebalanceRequest request, CancellationToken ct = default);
    Task<AllocationResult> SetAllocationLimitsAsync(string portfolioId, AllocationLimits limits, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

// Models
public record CreateAllocationRequest(
    string PortfolioId, string SourceAccountId, string DestinationAccountId,
    decimal Amount, string Currency, string AllocationCategory, string Purpose,
    string RequestedBy, int RequiredApprovals, List<string> ApproverIds,
    Dictionary<string, object>? Metadata = null);

public record AllocationResult(bool Success, string AllocationId, string State, string? TransactionHash,
    string? LickSignature, decimal Amount, string Currency, DateTime Timestamp, string? ErrorMessage);

public record AllocationEntity(
    string AllocationId, string PortfolioId, string SourceAccountId, string DestinationAccountId,
    decimal Amount, string Currency, string AllocationCategory, string Purpose,
    string State, string RequestedBy, int RequiredApprovals, int CollectedApprovals,
    List<string> ApproverIds, string? TransactionHash, string? LickSignature,
    DateTime CreatedAt, DateTime? ExecutedAt, DateTime? ApprovedAt,
    Dictionary<string, object>? Metadata);

public record AllocationQuery(string? PortfolioId = null, string? State = null,
    string? Category = null, DateTime? From = null, DateTime? To = null, int Limit = 100);

public record AllocationSummary(string PortfolioId, decimal TotalAllocated, decimal TotalPending,
    decimal TotalAvailable, Dictionary<string, decimal> ByCategory, DateTime AsOf);

public record RebalanceRequest(Dictionary<string, decimal> TargetWeights, string RebalanceStrategy, string LickSignature);

public record AllocationLimits(decimal MaxSingleAllocation, decimal MaxDailyAllocation,
    decimal MaxPortfolioExposure, Dictionary<string, decimal> CategoryLimits);
