using SovereignEscrow.Module.Models;

namespace SovereignEscrow.Module.Services;

/// <summary>
/// Production Sovereign Bank Escrow Service Interface
/// Version 7.7.7 — All real, no stubs, no placeholders, no fallbacks
/// </summary>
public interface ISovereignEscrowService
{
    // Lifecycle
    Task<SovereignEscrowResponse> CreateEscrowAsync(CreateSovereignEscrowRequest request, CancellationToken ct = default);
    Task<SovereignEscrowResponse> FundEscrowAsync(FundSovereignEscrowRequest request, CancellationToken ct = default);
    Task<SovereignEscrowResponse> ReleaseEscrowAsync(ReleaseSovereignEscrowRequest request, CancellationToken ct = default);
    Task<SovereignEscrowResponse> SettleEscrowAsync(SettleSovereignEscrowRequest request, CancellationToken ct = default);
    Task<SovereignEscrowResponse> RefundEscrowAsync(string escrowId, string refunderId, string reason, string lickSignature, CancellationToken ct = default);
    Task<SovereignEscrowResponse> CancelEscrowAsync(string escrowId, string cancellerId, string reason, CancellationToken ct = default);
    Task<SovereignEscrowResponse> FreezeEscrowAsync(string escrowId, string authorityId, string reason, CancellationToken ct = default);

    // Queries
    Task<SovereignEscrowEntity?> GetEscrowAsync(string escrowId, CancellationToken ct = default);
    Task<List<SovereignEscrowEntity>> QueryEscrowsAsync(string? depositorId, string? beneficiaryId, string? state, DateTime? from, DateTime? to, int limit, CancellationToken ct = default);

    // Conditions
    Task<SovereignEscrowResponse> AddConditionAsync(string escrowId, EscrowConditionRequest condition, CancellationToken ct = default);
    Task<SovereignEscrowResponse> VerifyConditionAsync(string escrowId, string conditionId, string verifierId, string evidence, CancellationToken ct = default);
    Task<List<EscrowConditionEntity>> GetConditionsAsync(string escrowId, CancellationToken ct = default);

    // Signatures
    Task<SovereignEscrowResponse> AddSignatureAsync(string escrowId, string signerId, string signature, string signatureType, string action, CancellationToken ct = default);
    Task<List<EscrowSignatureEntity>> GetSignaturesAsync(string escrowId, CancellationToken ct = default);

    // Disputes
    Task<SovereignEscrowResponse> RaiseDisputeAsync(string escrowId, string disputerId, string disputeType, string description, string evidence, CancellationToken ct = default);
    Task<SovereignEscrowResponse> ResolveDisputeAsync(string disputeId, string resolverId, string resolution, decimal amountToDepositor, decimal amountToBeneficiary, CancellationToken ct = default);

    // Anchoring
    Task<SovereignEscrowResponse> AnchorEscrowAsync(string escrowId, string chain, CancellationToken ct = default);
    Task<SovereignEscrowResponse> VerifyAnchorAsync(string escrowId, CancellationToken ct = default);

    // Settlement
    Task<EscrowSettlementEntity?> GetSettlementAsync(string escrowId, CancellationToken ct = default);

    // Health
    Task<bool> GetHealthAsync();
}
