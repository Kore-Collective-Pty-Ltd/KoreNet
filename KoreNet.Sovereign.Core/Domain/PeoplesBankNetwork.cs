using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// People's Bank Network - Network of member banks providing financial services.
/// </summary>
public class PeoplesBankNetwork
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation People's Bank Network";
    public string Code { get; set; } = "KNPBN";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string NetworkCharter { get; set; } = string.Empty;
    public string NetworkCharterHash { get; set; } = string.Empty;
    public int CharterVersion { get; set; } = 1;
    
    public List<NetworkMember> Members { get; set; } = new();
    public List<NetworkService> Services { get; set; } = new();
    public List<NetworkSettlement> Settlements { get; set; } = new();
    public List<NetworkAgreement> Agreements { get; set; } = new();
    
    public decimal TotalNetworkAssets { get; set; }
    public decimal TotalNetworkDeposits { get; set; }
    public string BaseCurrency { get; set; } = "EUR";
    
    public bool IsActive { get; set; } = true;
    public string NetworkDirectorId { get; set; } = string.Empty;
    public string NetworkDirectorName { get; set; } = string.Empty;
    
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Member of the People's Bank Network.
/// </summary>
public class NetworkMember
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid NetworkId { get; set; }
    public string MemberCode { get; set; } = string.Empty;
    
    public PeoplesBankMemberType MemberType { get; set; }
    
    public string InstitutionId { get; set; } = string.Empty;
    public string InstitutionName { get; set; } = string.Empty;
    public string InstitutionType { get; set; } = string.Empty;
    
    public string SwiftCode { get; set; } = string.Empty;
    public string? Bic { get; set; }
    public string Jurisdiction { get; set; } = string.Empty;
    
    public Guid? LicenseId { get; set; }
    public string LicenseNumber { get; set; } = string.Empty;
    
    public decimal? TotalAssets { get; set; }
    public decimal? TotalDeposits { get; set; }
    public string? AssetCurrency { get; set; }
    
    public List<string> ServicesProvided { get; set; } = new();
    public List<string> CurrenciesSupported { get; set; } = new();
    
    public DateTime JoinedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspensionReason { get; set; }
    public DateTime? TerminatedAtUtc { get; set; }
    public string? TerminationReason { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public List<MemberContact> Contacts { get; set; } = new();
    public List<MemberAccount> Accounts { get; set; } = new();
    
    public string MemberHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Contact for a network member.
/// </summary>
public class MemberContact
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid MemberId { get; set; }
    public string ContactType { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string? Phone { get; set; }
    public bool IsPrimary { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Account held by a network member.
/// </summary>
public class MemberAccount
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid MemberId { get; set; }
    public string AccountType { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string AccountName { get; set; } = string.Empty;
    public string Currency { get; set; } = "EUR";
    public string? Iban { get; set; }
    public string? SwiftCode { get; set; }
    public string? BranchCode { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Service provided through the network.
/// </summary>
public class NetworkService
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid NetworkId { get; set; }
    public string ServiceCode { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    
    public string Description { get; set; } = string.Empty;
    public string ServiceType { get; set; } = string.Empty;
    
    public List<string> SupportedCurrencies { get; set; } = new();
    public List<string> SupportedCountries { get; set; } = new();
    
    public decimal? MinimumAmount { get; set; }
    public decimal? MaximumAmount { get; set; }
    public string? AmountCurrency { get; set; }
    
    public string? FeeStructure { get; set; }
    public decimal? FlatFee { get; set; }
    public decimal? PercentageFee { get; set; }
    
    public string? ProcessingTime { get; set; }
    public string? CutoffTime { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string ServiceHash { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Settlement between network members.
/// </summary>
public class NetworkSettlement
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid NetworkId { get; set; }
    public string SettlementNumber { get; set; } = string.Empty;
    
    public string SettlementType { get; set; } = string.Empty;
    public string SettlementCycle { get; set; } = string.Empty;
    
    public DateTime SettlementDateUtc { get; set; }
    public DateTime CutoffDateUtc { get; set; }
    
    public List<SettlementPosition> Positions { get; set; } = new();
    public List<SettlementInstruction> Instructions { get; set; } = new();
    
    public decimal TotalGrossValue { get; set; }
    public decimal TotalNetValue { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string SettlementStatus { get; set; } = "PENDING";
    
    public DateTime? InitiatedAtUtc { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    public DateTime? FailedAtUtc { get; set; }
    public string? FailureReason { get; set; }
    
    public string SettlementHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Position of a member in a settlement.
/// </summary>
public class SettlementPosition
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid SettlementId { get; set; }
    public Guid MemberId { get; set; }
    public string MemberCode { get; set; } = string.Empty;
    public decimal GrossPayable { get; set; }
    public decimal GrossReceivable { get; set; }
    public decimal NetPosition { get; set; }
    public string Currency { get; set; } = "EUR";
    public bool IsSettled { get; set; }
    public DateTime? SettledAtUtc { get; set; }
    public string PositionHash { get; set; } = string.Empty;
}

/// <summary>
/// Settlement instruction for fund movement.
/// </summary>
public class SettlementInstruction
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid SettlementId { get; set; }
    public string InstructionNumber { get; set; } = string.Empty;
    public Guid PayerMemberId { get; set; }
    public Guid PayeeMemberId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string PaymentMethod { get; set; } = string.Empty;
    public string? PaymentReference { get; set; }
    public string InstructionStatus { get; set; } = "PENDING";
    public DateTime? ExecutedAtUtc { get; set; }
    public string InstructionHash { get; set; } = string.Empty;
}

/// <summary>
/// Agreement between network members.
/// </summary>
public class NetworkAgreement
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid NetworkId { get; set; }
    public string AgreementNumber { get; set; } = string.Empty;
    
    public string AgreementType { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public List<Guid> PartyMemberIds { get; set; } = new();
    
    public string Terms { get; set; } = string.Empty;
    public string TermsHash { get; set; } = string.Empty;
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    public DateTime? TerminatedAtUtc { get; set; }
    public string? TerminationReason { get; set; }
    
    public List<AgreementSignature> Signatures { get; set; } = new();
    
    public string AgreementHash { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Signature on an agreement.
/// </summary>
public class AgreementSignature
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AgreementId { get; set; }
    public Guid MemberId { get; set; }
    public string SignatoryId { get; set; } = string.Empty;
    public string SignatoryName { get; set; } = string.Empty;
    public string SignatoryTitle { get; set; } = string.Empty;
    public DateTime SignedAtUtc { get; set; } = DateTime.UtcNow;
    public string SignatureHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Correspondent banking relationship.
/// </summary>
public class CorrespondentRelationship
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid NetworkId { get; set; }
    public string RelationshipCode { get; set; } = string.Empty;
    
    public Guid PrincipalMemberId { get; set; }
    public Guid CorrespondentMemberId { get; set; }
    
    public string RelationshipType { get; set; } = string.Empty;
    public List<string> ServicesProvided { get; set; } = new();
    public List<string> CurrenciesSupported { get; set; } = new();
    
    public string? NostroAccountNumber { get; set; }
    public string? VostroAccountNumber { get; set; }
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? TerminatedAtUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string RelationshipHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}
