namespace Escrow.Module.Services;

public interface IEscrowService
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();
    
    // Escrow lifecycle operations
    Task<CreateEscrowResult> CreateEscrowAsync(CreateEscrowRequest request, CancellationToken ct = default);
    Task<FundEscrowResult> FundEscrowAsync(FundEscrowRequest request, CancellationToken ct = default);
    Task<ReleaseEscrowResult> ReleaseEscrowAsync(ReleaseEscrowRequest request, CancellationToken ct = default);
    Task<RefundEscrowResult> RefundEscrowAsync(RefundEscrowRequest request, CancellationToken ct = default);
    Task<CancelEscrowResult> CancelEscrowAsync(CancelEscrowRequest request, CancellationToken ct = default);
    Task<GetEscrowResult> GetEscrowAsync(string escrowId, CancellationToken ct = default);
    Task<QueryEscrowsResult> QueryEscrowsAsync(QueryEscrowsRequest request, CancellationToken ct = default);
    
    // Condition operations
    Task<AddConditionResult> AddConditionAsync(AddConditionRequest request, CancellationToken ct = default);
    Task<VerifyConditionResult> VerifyConditionAsync(VerifyConditionRequest request, CancellationToken ct = default);
    Task<GetConditionStatusResult> GetConditionStatusAsync(string escrowId, CancellationToken ct = default);
    
    // Signature operations
    Task<AddSignatureResult> AddSignatureAsync(AddSignatureRequest request, CancellationToken ct = default);
    Task<GetSignatureStatusResult> GetSignatureStatusAsync(string escrowId, CancellationToken ct = default);
    
    // Dispute operations
    Task<RaiseDisputeResult> RaiseDisputeAsync(RaiseDisputeRequest request, CancellationToken ct = default);
    Task<ResolveDisputeResult> ResolveDisputeAsync(ResolveDisputeRequest request, CancellationToken ct = default);
    Task<GetDisputeStatusResult> GetDisputeStatusAsync(string escrowId, CancellationToken ct = default);
    
    // Blockchain anchoring
    Task<AnchorEscrowResult> AnchorEscrowAsync(AnchorEscrowRequest request, CancellationToken ct = default);
    Task<VerifyAnchorResult> VerifyAnchorAsync(string escrowId, CancellationToken ct = default);
}

// Common records
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);

// Escrow lifecycle records
public record CreateEscrowRequest(string EscrowType, string PayerId, string PayeeId, decimal Amount, string Currency, int RequiredSignatures, List<string> Signers, string Description, DateTime? ExpiryDate);
public record CreateEscrowResult(bool Success, string EscrowId, string EscrowAddress, string? TransactionHash, string? AnchorHash, DateTime CreatedAt, string? ErrorMessage);

public record FundEscrowRequest(string EscrowId, decimal Amount, string FunderId);
public record FundEscrowResult(bool Success, string EscrowId, string? TransactionHash, decimal FundedAmount, decimal TotalFunded, string Status, DateTime FundedAt, string? ErrorMessage);

public record ReleaseEscrowRequest(string EscrowId, string ReleaserId);
public record ReleaseEscrowResult(bool Success, string EscrowId, string? TransactionHash, string? SettlementId, decimal ReleasedAmount, string Status, DateTime ReleasedAt, string? ErrorMessage);

public record RefundEscrowRequest(string EscrowId, string RefunderId, string RefundReason);
public record RefundEscrowResult(bool Success, string EscrowId, decimal RefundedAmount, string TransactionHash, DateTime RefundedAt, string? ErrorMessage);

public record CancelEscrowRequest(string EscrowId, string CancellerId, string CancelReason);
public record CancelEscrowResult(bool Success, string EscrowId, DateTime CancelledAt, string? ErrorMessage);

public record GetEscrowResult(bool Success, string EscrowId, string EscrowType, string EscrowAddress, string PayerId, string PayeeId, decimal Amount, string Currency, string Status, decimal FundedAmount, int RequiredSignatures, int CurrentSignatures, List<string> Signers, DateTime CreatedAt, DateTime? ExpiryDate, string? Description, string? ErrorMessage);

public record QueryEscrowsRequest(string? PayerId, string? PayeeId, string? Status, DateTime? StartDate, DateTime? EndDate, int PageSize, string? PageToken);
public record QueryEscrowsResult(bool Success, List<EscrowSummaryDto> Escrows, string? NextPageToken, int TotalCount, string? ErrorMessage);
public record EscrowSummaryDto(string EscrowId, string EscrowType, string PayerId, string PayeeId, decimal Amount, string Currency, string Status, DateTime CreatedAt);

// Condition records
public record AddConditionRequest(string EscrowId, string ConditionType, string Description, string VerificationMethod, Dictionary<string, string> Parameters);
public record AddConditionResult(bool Success, string ConditionId, DateTime AddedAt, string? ErrorMessage);

public record VerifyConditionRequest(string EscrowId, string ConditionId, string VerifierId, string Evidence);
public record VerifyConditionResult(bool Success, string ConditionId, bool IsMet, DateTime VerifiedAt, string? ErrorMessage);

public record GetConditionStatusResult(bool Success, string EscrowId, List<ConditionDto> Conditions, int TotalConditions, int MetConditions, string? ErrorMessage);
public record ConditionDto(string ConditionId, string ConditionType, string Description, bool IsMet, DateTime? VerifiedAt, string? VerifierId);

// Signature records
public record AddSignatureRequest(string EscrowId, string SignerId, string Signature, string SignatureType);
public record AddSignatureResult(bool Success, string SignatureId, int CurrentSignatures, int RequiredSignatures, DateTime SignedAt, string? ErrorMessage);

public record GetSignatureStatusResult(bool Success, string EscrowId, int RequiredSignatures, int CurrentSignatures, List<SignatureDto> Signatures, bool IsFullySigned, string? ErrorMessage);
public record SignatureDto(string SignatureId, string SignerId, string SignatureType, DateTime SignedAt);

// Dispute records
public record RaiseDisputeRequest(string EscrowId, string DisputerId, string DisputeType, string Description, string Evidence);
public record RaiseDisputeResult(bool Success, string DisputeId, DateTime RaisedAt, string? ErrorMessage);

public record ResolveDisputeRequest(string EscrowId, string DisputeId, string ResolverId, string Resolution, string Outcome);
public record ResolveDisputeResult(bool Success, string DisputeId, string Outcome, DateTime ResolvedAt, string? ErrorMessage);

public record GetDisputeStatusResult(bool Success, string EscrowId, List<DisputeDto> Disputes, string? ErrorMessage);
public record DisputeDto(string DisputeId, string DisputeType, string DisputerId, string Description, string Status, string? Resolution, DateTime RaisedAt, DateTime? ResolvedAt);

// Blockchain anchoring records
public record AnchorEscrowRequest(string EscrowId, string Chain);
public record AnchorEscrowResult(bool Success, string EscrowId, string? AnchorId, string TransactionHash, string BlockNumber, string ContractAddress, DateTime AnchoredAt, string? ErrorMessage);

public record VerifyAnchorResult(bool Success, string EscrowId, bool IsValid, string? AnchorId, string TransactionHash, DateTime VerifiedAt, string? ErrorMessage);
