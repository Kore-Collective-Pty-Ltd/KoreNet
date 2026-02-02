using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Commonwealth Sovereign Reserve - Reserve asset registry with multi-currency backing and proof-of-reserves.
/// Provides liquidity backstop for the sovereign financial system.
/// </summary>
public class CommonwealthReserve
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation Commonwealth Sovereign Reserve";
    public string Code { get; set; } = "KNCSR";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public decimal TotalReserveValue { get; set; }
    public string ValuationCurrency { get; set; } = "EUR";
    public DateTime LastValuationUtc { get; set; }
    
    public decimal MinimumReserveRatio { get; set; } = 0.20m;
    public decimal CurrentReserveRatio { get; set; }
    public decimal LiquidityBackstopLimit { get; set; }
    
    public List<ReserveAsset> Assets { get; set; } = new();
    public List<ProofOfReserves> ProofOfReservesHistory { get; set; } = new();
    public List<LiquidityBackstopDrawdown> BackstopDrawdowns { get; set; } = new();
    public List<ReserveRebalancing> Rebalancings { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public string CustodianId { get; set; } = string.Empty;
    public string CustodianName { get; set; } = string.Empty;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Reserve asset held by the Commonwealth Reserve.
/// </summary>
public class ReserveAsset
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ReserveId { get; set; }
    public string AssetCode { get; set; } = string.Empty;
    public string AssetName { get; set; } = string.Empty;
    
    public ReserveAssetType AssetType { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public decimal Quantity { get; set; }
    public string Unit { get; set; } = string.Empty;
    public decimal UnitValue { get; set; }
    public decimal TotalValue { get; set; }
    public string ValuationCurrency { get; set; } = "EUR";
    
    public string? Isin { get; set; }
    public string? Cusip { get; set; }
    public string? BlockchainAddress { get; set; }
    public string? BlockchainNetwork { get; set; }
    
    public string CustodianId { get; set; } = string.Empty;
    public string CustodianName { get; set; } = string.Empty;
    public string CustodianAccountReference { get; set; } = string.Empty;
    
    public string Location { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    
    public DateTime AcquiredAtUtc { get; set; }
    public decimal AcquisitionCost { get; set; }
    public string AcquisitionCurrency { get; set; } = "EUR";
    
    public DateTime LastValuationUtc { get; set; }
    public string ValuationSource { get; set; } = string.Empty;
    
    public bool IsEncumbered { get; set; }
    public string? EncumbranceDetails { get; set; }
    
    public bool IsActive { get; set; } = true;
    public DateTime? DisposedAtUtc { get; set; }
    public string? DisposalReason { get; set; }
    
    public List<AssetValuation> ValuationHistory { get; set; } = new();
    
    public string AssetHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Historical valuation of a reserve asset.
/// </summary>
public class AssetValuation
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AssetId { get; set; }
    public decimal UnitValue { get; set; }
    public decimal TotalValue { get; set; }
    public string Currency { get; set; } = "EUR";
    public string ValuationSource { get; set; } = string.Empty;
    public string ValuationMethod { get; set; } = string.Empty;
    public DateTime ValuationDateUtc { get; set; } = DateTime.UtcNow;
    public string ValuedBy { get; set; } = string.Empty;
    public string ValuationHash { get; set; } = string.Empty;
}

/// <summary>
/// Proof of reserves attestation.
/// </summary>
public class ProofOfReserves
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ReserveId { get; set; }
    public string AttestationNumber { get; set; } = string.Empty;
    
    public ProofOfReservesStatus Status { get; set; } = ProofOfReservesStatus.PENDING;
    
    public decimal TotalAssetsValue { get; set; }
    public decimal TotalLiabilitiesValue { get; set; }
    public decimal NetReserveValue { get; set; }
    public string ValuationCurrency { get; set; } = "EUR";
    
    public DateTime AttestationDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime CutoffDateUtc { get; set; }
    
    public string AuditorId { get; set; } = string.Empty;
    public string AuditorName { get; set; } = string.Empty;
    public string AuditorLicense { get; set; } = string.Empty;
    
    public string Methodology { get; set; } = string.Empty;
    public string Scope { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string? Discrepancies { get; set; }
    
    public List<ProofOfReservesAssetLine> AssetLines { get; set; } = new();
    
    public string MerkleRoot { get; set; } = string.Empty;
    public string AttestationHash { get; set; } = string.Empty;
    public string AuditorSignature { get; set; } = string.Empty;
    
    public bool IsPublished { get; set; }
    public DateTime? PublishedAtUtc { get; set; }
    public string? PublicRepositoryReference { get; set; }
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Line item in a proof of reserves attestation.
/// </summary>
public class ProofOfReservesAssetLine
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ProofOfReservesId { get; set; }
    public Guid AssetId { get; set; }
    public string AssetCode { get; set; } = string.Empty;
    public ReserveAssetType AssetType { get; set; }
    public decimal ReportedValue { get; set; }
    public decimal VerifiedValue { get; set; }
    public decimal? Discrepancy { get; set; }
    public string Currency { get; set; } = "EUR";
    public bool IsVerified { get; set; }
    public string? VerificationNotes { get; set; }
    public string LineHash { get; set; } = string.Empty;
}

/// <summary>
/// Liquidity backstop drawdown from the reserve.
/// </summary>
public class LiquidityBackstopDrawdown
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ReserveId { get; set; }
    public string DrawdownNumber { get; set; } = string.Empty;
    
    public string RequestorId { get; set; } = string.Empty;
    public string RequestorName { get; set; } = string.Empty;
    
    public decimal RequestedAmount { get; set; }
    public decimal ApprovedAmount { get; set; }
    public decimal DisbursedAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string Purpose { get; set; } = string.Empty;
    public string Justification { get; set; } = string.Empty;
    
    public DateTime RequestedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ApprovedAtUtc { get; set; }
    public DateTime? DisbursedAtUtc { get; set; }
    public DateTime? RepaidAtUtc { get; set; }
    
    public string ApprovedBy { get; set; } = string.Empty;
    public string? RejectionReason { get; set; }
    
    public decimal? RepaidAmount { get; set; }
    public decimal? InterestPaid { get; set; }
    
    public bool IsEmergency { get; set; }
    public bool RequiresDaoApproval { get; set; }
    public Guid? DaoProposalId { get; set; }
    
    public string DrawdownHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Reserve rebalancing operation.
/// </summary>
public class ReserveRebalancing
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ReserveId { get; set; }
    public string RebalancingNumber { get; set; } = string.Empty;
    
    public string Reason { get; set; } = string.Empty;
    public string Strategy { get; set; } = string.Empty;
    
    public DateTime PlannedDateUtc { get; set; }
    public DateTime? ExecutedAtUtc { get; set; }
    
    public List<RebalancingTrade> Trades { get; set; } = new();
    
    public decimal TotalValueBefore { get; set; }
    public decimal TotalValueAfter { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string ApprovedBy { get; set; } = string.Empty;
    public string ExecutedBy { get; set; } = string.Empty;
    
    public string RebalancingHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Trade executed as part of a rebalancing.
/// </summary>
public class RebalancingTrade
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid RebalancingId { get; set; }
    public string TradeType { get; set; } = string.Empty;
    public Guid? SellAssetId { get; set; }
    public Guid? BuyAssetId { get; set; }
    public decimal SellQuantity { get; set; }
    public decimal BuyQuantity { get; set; }
    public decimal ExecutionPrice { get; set; }
    public string Currency { get; set; } = "EUR";
    public DateTime ExecutedAtUtc { get; set; }
    public string TradeHash { get; set; } = string.Empty;
}
