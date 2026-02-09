using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Custodial Trust & Title Registry - Legal title registry with beneficial ownership tracking.
/// Implements vault attestations and non-rehypothecation controls.
/// </summary>
public class CustodialTrust
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation Custodial Trust";
    public string Code { get; set; } = "KNCT";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string TrusteeId { get; set; } = string.Empty;
    public string TrusteeName { get; set; } = string.Empty;
    public string TrustDeed { get; set; } = string.Empty;
    public string TrustDeedHash { get; set; } = string.Empty;
    
    public List<TitleRegistration> TitleRegistry { get; set; } = new();
    public List<BeneficialOwnership> BeneficialOwnerships { get; set; } = new();
    public List<VaultAttestation> VaultAttestations { get; set; } = new();
    public List<RehypothecationControl> RehypothecationControls { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Title registration in the legal title registry.
/// </summary>
public class TitleRegistration
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CustodialTrustId { get; set; }
    public string TitleNumber { get; set; } = string.Empty;
    
    public TitleType TitleType { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public string AssetId { get; set; } = string.Empty;
    public string AssetDescription { get; set; } = string.Empty;
    public string AssetType { get; set; } = string.Empty;
    
    public decimal? AssetValue { get; set; }
    public string? ValuationCurrency { get; set; }
    public DateTime? ValuationDateUtc { get; set; }
    
    public string LegalOwnerId { get; set; } = string.Empty;
    public string LegalOwnerName { get; set; } = string.Empty;
    public string LegalOwnerJurisdiction { get; set; } = string.Empty;
    
    public string? PreviousOwnerId { get; set; }
    public string? PreviousOwnerName { get; set; }
    
    public DateTime RegistrationDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime? TransferDateUtc { get; set; }
    
    public bool IsEncumbered { get; set; }
    public List<TitleEncumbrance> Encumbrances { get; set; } = new();
    
    public List<TitleTransfer> TransferHistory { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime? CancelledAtUtc { get; set; }
    public string? CancellationReason { get; set; }
    
    public string TitleHash { get; set; } = string.Empty;
    public string? PreviousTitleHash { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Encumbrance on a title.
/// </summary>
public class TitleEncumbrance
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid TitleRegistrationId { get; set; }
    public string EncumbranceType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string EncumbranceHolderId { get; set; } = string.Empty;
    public string EncumbranceHolderName { get; set; } = string.Empty;
    public decimal? SecuredAmount { get; set; }
    public string? Currency { get; set; }
    public DateTime RegisteredAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ReleasedAtUtc { get; set; }
    public bool IsActive { get; set; } = true;
    public string EncumbranceHash { get; set; } = string.Empty;
}

/// <summary>
/// Transfer of title.
/// </summary>
public class TitleTransfer
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid TitleRegistrationId { get; set; }
    public string TransferNumber { get; set; } = string.Empty;
    public string TransferorId { get; set; } = string.Empty;
    public string TransferorName { get; set; } = string.Empty;
    public string TransfereeId { get; set; } = string.Empty;
    public string TransfereeName { get; set; } = string.Empty;
    public string TransferReason { get; set; } = string.Empty;
    public decimal? Consideration { get; set; }
    public string? Currency { get; set; }
    public DateTime TransferDateUtc { get; set; } = DateTime.UtcNow;
    public string AuthorizedBy { get; set; } = string.Empty;
    public string TransferHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Beneficial ownership record.
/// </summary>
public class BeneficialOwnership
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CustodialTrustId { get; set; }
    public Guid? TitleRegistrationId { get; set; }
    public string OwnershipNumber { get; set; } = string.Empty;
    
    public string AssetId { get; set; } = string.Empty;
    public string AssetDescription { get; set; } = string.Empty;
    
    public string LegalOwnerId { get; set; } = string.Empty;
    public string LegalOwnerName { get; set; } = string.Empty;
    
    public string BeneficialOwnerId { get; set; } = string.Empty;
    public string BeneficialOwnerName { get; set; } = string.Empty;
    public string BeneficialOwnerType { get; set; } = string.Empty;
    public string BeneficialOwnerJurisdiction { get; set; } = string.Empty;
    
    public decimal OwnershipPercentage { get; set; } = 100m;
    public string OwnershipBasis { get; set; } = string.Empty;
    
    public DateTime EffectiveDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime? TerminationDateUtc { get; set; }
    
    public bool IsUltimate { get; set; }
    public Guid? ParentOwnershipId { get; set; }
    
    public string? KycReference { get; set; }
    public DateTime? KycVerifiedAtUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string OwnershipHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Vault attestation for custody verification.
/// </summary>
public class VaultAttestation
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CustodialTrustId { get; set; }
    public string AttestationNumber { get; set; } = string.Empty;
    
    public string VaultId { get; set; } = string.Empty;
    public string VaultName { get; set; } = string.Empty;
    public string VaultType { get; set; } = string.Empty;
    
    public string CustodianId { get; set; } = string.Empty;
    public string CustodianName { get; set; } = string.Empty;
    
    public decimal TotalAssetsValue { get; set; }
    public string ValuationCurrency { get; set; } = "EUR";
    
    public DateTime AttestationDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime CutoffDateUtc { get; set; }
    
    public string AttestorId { get; set; } = string.Empty;
    public string AttestorName { get; set; } = string.Empty;
    public string AttestorRole { get; set; } = string.Empty;
    
    public List<VaultAttestationLine> AssetLines { get; set; } = new();
    
    public string Methodology { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public bool HasDiscrepancies { get; set; }
    public string? DiscrepancyDetails { get; set; }
    
    public string MerkleRoot { get; set; } = string.Empty;
    public string AttestationHash { get; set; } = string.Empty;
    public string AttestorSignature { get; set; } = string.Empty;
    
    public bool IsPublished { get; set; }
    public DateTime? PublishedAtUtc { get; set; }
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Line item in a vault attestation.
/// </summary>
public class VaultAttestationLine
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid VaultAttestationId { get; set; }
    public string AssetId { get; set; } = string.Empty;
    public string AssetType { get; set; } = string.Empty;
    public string AssetDescription { get; set; } = string.Empty;
    public decimal Quantity { get; set; }
    public string Unit { get; set; } = string.Empty;
    public decimal UnitValue { get; set; }
    public decimal TotalValue { get; set; }
    public string Currency { get; set; } = "EUR";
    public bool IsVerified { get; set; }
    public string? VerificationMethod { get; set; }
    public string LineHash { get; set; } = string.Empty;
}

/// <summary>
/// Rehypothecation control to prevent unauthorized re-pledging.
/// </summary>
public class RehypothecationControl
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CustodialTrustId { get; set; }
    public Guid? TitleRegistrationId { get; set; }
    public string ControlNumber { get; set; } = string.Empty;
    
    public string AssetId { get; set; } = string.Empty;
    public string AssetDescription { get; set; } = string.Empty;
    
    public string OwnerId { get; set; } = string.Empty;
    public string OwnerName { get; set; } = string.Empty;
    
    public RehypothecationStatus Status { get; set; } = RehypothecationStatus.PROHIBITED;
    
    public bool RehypothecationAllowed { get; set; }
    public decimal? RehypothecationLimit { get; set; }
    public string? RehypothecationCurrency { get; set; }
    public decimal? CurrentRehypothecatedAmount { get; set; }
    
    public string? ConsentReference { get; set; }
    public DateTime? ConsentDateUtc { get; set; }
    public string? ConsentedBy { get; set; }
    
    public List<RehypothecationEvent> Events { get; set; } = new();
    
    public DateTime EffectiveDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ExpiryDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string ControlHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Event related to rehypothecation.
/// </summary>
public class RehypothecationEvent
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid RehypothecationControlId { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? CounterpartyId { get; set; }
    public string? CounterpartyName { get; set; }
    public DateTime EventDateUtc { get; set; } = DateTime.UtcNow;
    public string RecordedBy { get; set; } = string.Empty;
    public string EventHash { get; set; } = string.Empty;
}
