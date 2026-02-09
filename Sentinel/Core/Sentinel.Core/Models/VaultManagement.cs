using System.ComponentModel.DataAnnotations;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Sentinel.Core.Models;

public class VaultAccount
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_VAULT_ID"), out var vaultId) ? vaultId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_VAULT_ID"), out var fallbackVaultId) ? fallbackVaultId : new Guid("11111111-2222-3333-4444-555555555555");
    public string Name { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public string Address { get; set; } = string.Empty;
    public decimal Balance { get; set; }
    public string Owner { get; set; } = string.Empty;
    public List<string> WhitelistedRoutes { get; set; } = new();
    public bool IsRingfenced { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class PaymentLimit
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_PAYMENT_LIMIT_ID"), out var limitId) ? limitId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_PAYMENT_LIMIT_ID"), out var fallbackLimitId) ? fallbackLimitId : new Guid("22222222-3333-4444-5555-666666666666");
    public decimal WeeklyLimit { get; set; } = 500_000_000;
    public decimal CurrentWeeklyUsage { get; set; }
    public DateTime WeekStartDate { get; set; }
    public bool IsActive { get; set; } = true;
}

public class MultisigApproval
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_MULTISIG_ID"), out var multisigId) ? multisigId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_MULTISIG_ID"), out var fallbackMultisigId) ? fallbackMultisigId : new Guid("33333333-4444-5555-6666-777777777777");
    public Guid TransactionId { get; set; }
    public List<string> RequiredApprovers { get; set; } = new() { "Bryan", "GeneralBenjii", "Lara", "Luke" };
    public List<string> ReceivedApprovals { get; set; } = new();
    public int RequiredApprovalCount { get; set; } = 2;
    public string TransactionType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public bool IsApproved => ReceivedApprovals.Count >= RequiredApprovalCount;
    public string Field52Reference { get; set; } = string.Empty;
    public string Field50Reference { get; set; } = string.Empty;
}

public class FamilyDirectorEntity
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_ENTITY_ID"), out var entityId) ? entityId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_ENTITY_ID"), out var fallbackEntityId) ? fallbackEntityId : new Guid("44444444-5555-6666-7777-888888888888");
    public string Name { get; set; } = string.Empty;
    public string Relationship { get; set; } = string.Empty;
    public List<string> MonitoredAccounts { get; set; } = new();
    public List<string> AlertTriggers { get; set; } = new();
    public bool IsSuspicious { get; set; }
    public DateTime LastActivity { get; set; }
}

public class CallableVault : VaultAccount
{
    public bool IsCallable { get; set; } = true;
    public decimal CallableAmount { get; set; }
    public DateTime CallableDate { get; set; }
    public string BondId { get; set; } = string.Empty;
    public CallableInsuranceBond? InsuranceBond { get; set; }
    public List<string> AuthorizedCallers { get; set; } = new();
    
    public new string Owner { get; set; } = string.Empty;
    public string Currency { get; set; } = "USD";
    public string Status { get; set; } = "active";
    public string SecurityLevel { get; set; } = "maximum";
    public bool MultiSignatureRequired { get; set; } = true;
    public bool ExternalOwnership { get; set; } = true;
    public string WalletAddress { get; set; } = string.Empty;
}

public class CallableInsuranceBond
{
    public string BondId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public decimal BondAmount { get; set; }
    public string Custodian { get; set; } = string.Empty;
    public string Guarantor { get; set; } = string.Empty;
    public DateTime IssuedDate { get; set; }
    public DateTime MaturityDate { get; set; }
    public bool IsWrapped { get; set; } = true;
    public bool IsNotarised { get; set; } = true;
    public string NotarySignature { get; set; } = string.Empty;
    public string InsuranceProvider { get; set; } = "KoreNet Sovereign Insurance";
    public BondStatus Status { get; set; } = BondStatus.Active;
}

public enum BondStatus
{
    Pending,
    Active,
    Called,
    Matured,
    Cancelled
}

public enum ValidationLevel
{
    LOW,
    MEDIUM,
    HIGH,
    ULTIMATE
}

public class PromissoryBond
{
    public string BondId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public decimal BondAmount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string Beneficiary { get; set; } = string.Empty;
    public string BeneficiaryAccount { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string BankCode { get; set; } = string.Empty;
    public string BranchCode { get; set; } = string.Empty;
    public string Issuer { get; set; } = "Kore Collective SA";
    public DateTime IssuedDate { get; set; } = DateTime.UtcNow;
    public DateTime MaturityDate { get; set; }
    public decimal InterestRate { get; set; } = 0.0m;
    public string PaymentTerms { get; set; } = "On Demand";
    public bool IsSecured { get; set; } = false;
    public string NotarySignature { get; set; } = string.Empty;
    public BondStatus Status { get; set; } = BondStatus.Active;
    public List<string> AuthorizedSigners { get; set; } = new();
    public string KoreID { get; set; } = string.Empty;
    public string MT103Reference { get; set; } = string.Empty;
}

public class PromissoryBondRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string Beneficiary { get; set; } = string.Empty;
    public string BeneficiaryAccount { get; set; } = string.Empty;
    public string BankName { get; set; } = "Capitec Bank";
    public string BankCode { get; set; } = "470010";
    public string BranchCode { get; set; } = "250655";
    public DateTime MaturityDate { get; set; } = DateTime.UtcNow.AddYears(1);
    public decimal InterestRate { get; set; } = 0.0m;
    public string VaultId { get; set; } = string.Empty;
    public List<string> AuthorizedSigners { get; set; } = new() { "Bryan", "General Benjii" };
    public string PaymentTerms { get; set; } = "On Demand";
    public bool IsSecured { get; set; } = false;
}

public class BondCertificateRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string Beneficiary { get; set; } = string.Empty;
    public string BeneficiaryAccount { get; set; } = string.Empty;
    public string BankName { get; set; } = "Standard Bank";
    public string BankCode { get; set; } = "051001";
    public string BranchCode { get; set; } = "051001";
    public DateTime MaturityDate { get; set; } = DateTime.UtcNow.AddYears(1);
    public decimal InterestRate { get; set; } = 0.0m;
    public string PaymentTerms { get; set; } = "On Demand";
    public string VaultId { get; set; } = string.Empty;
    public List<string> AuthorizedSigners { get; set; } = new() { "bryan@korenet.vip", "general.benjii@korenet.vip" };
    public bool IsSecured { get; set; } = false;
}

public class VIPVaultCreationRequest
{
    public string VipEmail { get; set; } = string.Empty;
    public decimal VaultAmount { get; set; }
    public bool IsCallable { get; set; } = true;
    public string VaultName { get; set; } = string.Empty;
    public List<string> AuthorizedSigners { get; set; } = new();
}

public class BridgeValidator
{
    public string ValidatorId { get; set; } = string.Empty;
    public string ChainName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal StakeAmount { get; set; }
    public DateTime LastValidation { get; set; } = DateTime.UtcNow;
}

public class BridgeNode
{
    public string NodeId { get; set; } = string.Empty;
    public string ChainName { get; set; } = string.Empty;
    public string NodeType { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime DeployedAt { get; set; } = DateTime.UtcNow;
    public string Endpoint { get; set; } = string.Empty;
}
public class VaultPairingRequest
{
    public Guid VaultId { get; set; }
    public string BarclaysAccountId { get; set; } = string.Empty;
    public string WalletAddress { get; set; } = string.Empty;
    public byte[] Signature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_VAULT_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    public List<string> WhitelistedRoutes { get; set; } = new();
}

public class VaultPairing
{
    public Guid Id { get; set; }
    public string VaultId { get; set; } = string.Empty;
    public string ExternalAccountId { get; set; } = string.Empty;
    public string WalletAddress { get; set; } = string.Empty;
    public string Provider { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public DateTime CreatedAt { get; set; }
}

public class SecureTransferRequest
{
    public Guid PairingId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Direction { get; set; } = string.Empty;
}

public class CardIssuanceRequest
{
    public string CardType { get; set; } = "virtual";
    public string VaultId { get; set; } = string.Empty;
    public decimal SpendingLimit { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime ExpiryDate { get; set; }
    public List<string> AllowedMerchants { get; set; } = new();
}

public class IssuedCard
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string CardNumber { get; set; } = string.Empty;
    public string CardType { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public decimal SpendingLimit { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime IssuedDate { get; set; } = DateTime.UtcNow;
    public DateTime ExpiryDate { get; set; }
    public bool IsActive { get; set; } = true;
}

public class BondIssuanceRequest
{
    public string BondType { get; set; } = "issued";
    public decimal Value { get; set; }
    public byte[] BeneficiarySignature { get; set; } = Array.Empty<byte>();
    public Guid BeneficiaryId { get; set; }
    public byte[] GuarantorSignature { get; set; } = Array.Empty<byte>();
    public Guid GuarantorId { get; set; }
    public DateTime MaturityDate { get; set; } = DateTime.UtcNow.AddYears(1);
    public string Beneficiary { get; set; } = string.Empty;
    public string Guarantor { get; set; } = string.Empty;
    public List<string> Terms { get; set; } = new();
}

public class ChainLaunchRequest
{
    public string ChainName { get; set; } = string.Empty;
    public string ChainType { get; set; } = "ethereum";
    public List<string> Validators { get; set; } = new();
    public decimal InitialSupply { get; set; }
    public string TokenSymbol { get; set; } = string.Empty;
}

public class BridgeDeploymentRequest
{
    public string SourceChain { get; set; } = string.Empty;
    public string TargetChain { get; set; } = string.Empty;
    public List<string> SupportedTokens { get; set; } = new();
    public decimal MinTransactionAmount { get; set; }
    public decimal MaxTransactionAmount { get; set; }
}

public class BridgeTransactionRequest
{
    public string ContractAddress { get; set; } = string.Empty;
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Token { get; set; } = string.Empty;
}

public class BondCallRequest
{
    public Guid BondId { get; set; }
    public string BondType { get; set; } = string.Empty;
    public byte[] BeneficiarySignature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_BENEFICIARY_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    public Guid BeneficiaryId { get; set; }
    public byte[] GuarantorSignature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_GUARANTOR_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    public Guid GuarantorId { get; set; }
    public string CallReason { get; set; } = string.Empty;
}

public class Bond
{
    public Guid Id { get; set; }
    public string Type { get; set; } = string.Empty;
    public decimal Value { get; set; }
    public DateTime MaturityDate { get; set; }
    public bool IsActive { get; set; }
    public string Beneficiary { get; set; } = string.Empty;
    public string Guarantor { get; set; } = string.Empty;
}

public class UnsynchronizedVault
{
    public Guid Id { get; set; }
    public string Name { get; set; } = "";
    public DateTime? LastSyncDate { get; set; }
    public string SyncStatus { get; set; } = "";
    public string SyncIssues { get; set; } = "";
}

public class PaymentResponse
{
    [JsonPropertyName("payment_id")]
    public long PaymentIdNumber { get; set; }
    
    public string PaymentId => PaymentIdNumber.ToString();
    
    [JsonPropertyName("pay_address")]
    public string PayAddress { get; set; } = string.Empty;
    
    [JsonPropertyName("pay_amount")]
    public decimal PayAmount { get; set; }
    
    [JsonPropertyName("pay_currency")]
    public string PayCurrency { get; set; } = string.Empty;
    
    [JsonPropertyName("order_id")]
    public string OrderId { get; set; } = string.Empty;
    
    [JsonPropertyName("payment_status")]
    public string PaymentStatus { get; set; } = string.Empty;
    
    [JsonPropertyName("price_amount")]
    public decimal PriceAmount { get; set; }
    
    [JsonPropertyName("price_currency")]
    public string PriceCurrency { get; set; } = string.Empty;
    
    [JsonPropertyName("created_at")]
    public DateTime CreatedAt { get; set; }
    
    [JsonPropertyName("updated_at")]
    public DateTime UpdatedAt { get; set; }
}

public class PaymentStatusResponse
{
    [JsonPropertyName("payment_id")]
    public long PaymentIdNumber { get; set; }
    
    public string PaymentId => PaymentIdNumber.ToString();
    
    [JsonPropertyName("payment_status")]
    public string PaymentStatus { get; set; } = string.Empty;
    
    [JsonPropertyName("pay_amount")]
    public decimal PayAmount { get; set; }
    
    [JsonPropertyName("pay_currency")]
    public string PayCurrency { get; set; } = string.Empty;
    
    [JsonPropertyName("created_at")]
    public DateTime CreatedAt { get; set; }
}

public class PaymentStatus
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_PAYMENT_STATUS_ID"), out var statusId) ? statusId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_PAYMENT_STATUS_ID"), out var fallbackStatusId) ? fallbackStatusId : new Guid("55555555-6666-7777-8888-999999999999");
    public string PaymentId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
}


public class ApprovedVaultPaymentRequest
{
    public string FromVault { get; set; } = string.Empty;
    public string ToVault { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string PaymentFormat { get; set; } = string.Empty;
    public List<string>? AutomaticSignatures { get; set; }
    public bool ApprovedExecution { get; set; }
    public string KoreID { get; set; } = string.Empty;
}

public class USDTTransferWithOverrideRequest
{
    public decimal Amount { get; set; }
    public string ToAddress { get; set; } = string.Empty;
    public string Purpose { get; set; } = "Signature override transfer";
    public bool ApprovedExecution { get; set; } = true;
    public List<string> RequiredApprovers { get; set; } = new() { "Bryan", "GeneralBenjii" };
}

public class SimpleTransferRequest
{
    public string ToAddress { get; set; } = string.Empty;
}


public class BlockchainTransactionStatus
{
    public string TransactionHash { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public long BlockNumber { get; set; }
    public int Confirmations { get; set; }
    public bool IsSimulated { get; set; } = false;
    public decimal NetworkFee { get; set; } = 0m;
    public long Timestamp { get; set; }
}

public class TRC20TransferRequest
{
    public string ToAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; } = 5000m;
    public string Currency { get; set; } = "TRC20";
    public bool ApprovedExecution { get; set; } = true;
    public List<string> RequiredApprovers { get; set; } = new() { "Bryan", "GeneralBenjii" };
}

public class MultiCurrencyTransferRequest
{
    public string ToAddress { get; set; } = string.Empty;
    public List<string> Currencies { get; set; } = new() { "USDT", "USDC", "TRC20", "BNB" };
    public Dictionary<string, decimal> Amounts { get; set; } = new()
    {
        { "USDT", 10000m },
        { "USDC", 10000m },
        { "TRC20", 10000m },
        { "BNB", 1000m }
    };
    public bool ApprovedExecution { get; set; } = true;
    public List<string> RequiredApprovers { get; set; } = new() { "Bryan", "GeneralBenjii" };
}

public class KCSATransferRequest
{
    public string ToAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string VaultSource { get; set; } = "sasgin-vault";
    public bool ApprovedExecution { get; set; } = true;
    public List<string> RequiredApprovers { get; set; } = new() { "Bryan", "GeneralBenjii" };
}



public class DissolvedFundsDocument
{
    public Guid Id { get; set; }
    public string DocumentType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime GeneratedAt { get; set; }
    public string DocumentContent { get; set; } = string.Empty;
    public DissolvedFundsAuditTrail? AuditTrail { get; set; }
    public string ComplianceStatus { get; set; } = string.Empty;
    public string AuthorizedBy { get; set; } = string.Empty;
}

public class DissolvedFundsAuditTrail
{
    public Guid Id { get; set; }
    public string FundType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime DissolutionDate { get; set; }
    public string InitiatedBy { get; set; } = string.Empty;
    public string ApprovedBy { get; set; } = string.Empty;
    public string RegulatoryReference { get; set; } = string.Empty;
    public List<string> ComplianceChecks { get; set; } = new();
    public Dictionary<string, string> DocumentHashes { get; set; } = new();
}

public class BarclaysAccountDetails
{
    public string AccountName { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string IBAN { get; set; } = string.Empty;
    public string SwiftCode { get; set; } = string.Empty;
    public string SortCode { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string BankAddress { get; set; } = string.Empty;
    public string BankOfficer { get; set; } = string.Empty;
    public string TransferType { get; set; } = string.Empty;
}

public class ChaseAccountDetails
{
    public string AccountName { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string IBAN { get; set; } = string.Empty;
    public string SwiftCode { get; set; } = "CHASUS33";
    public string RoutingNumber { get; set; } = string.Empty;
    public string BankName { get; set; } = "JPMorgan Chase Bank";
    public string BankAddress { get; set; } = string.Empty;
    public string BankOfficer { get; set; } = string.Empty;
    public string TransferType { get; set; } = string.Empty;
    public string Country { get; set; } = "USA";
}

public class VaultTransferRequest
{
    public Guid VaultId { get; set; }
    public string TargetAccount { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string TransferType { get; set; } = string.Empty;
    public List<string> RequiredApprovers { get; set; } = new() { "Bryan", "GeneralBenjii" };
    public string Purpose { get; set; } = string.Empty;
}

public class VaultCapitecPaymentRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string AccountId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string Reference { get; set; } = string.Empty;
    public List<string> Signers { get; set; } = new();
}

public class VaultLedger
{
    public string LedgerId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Purpose { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; }
    public string Status { get; set; } = string.Empty;
    public string BankVerificationCode { get; set; } = string.Empty;
    public List<VaultTransaction> TransactionHistory { get; set; } = new();
    public BalanceVerification? BalanceVerification { get; set; }
    public ComplianceVerification? ComplianceVerification { get; set; }
    public VaultAuditTrail? AuditTrail { get; set; }
    public string DigitalSignature { get; set; } = string.Empty;
}

public class VaultTransaction
{
    public string TransactionId { get; set; } = string.Empty;
    public DateTime Date { get; set; }
    public string Type { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public decimal Balance { get; set; }
    public string Description { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
}

public class BalanceVerification
{
    public string VerificationId { get; set; } = string.Empty;
    public decimal CurrentBalance { get; set; }
    public decimal AvailableBalance { get; set; }
    public decimal PendingBalance { get; set; }
    public decimal ReservedBalance { get; set; }
    public DateTime LastVerified { get; set; }
    public string VerificationMethod { get; set; } = string.Empty;
    public string MerkleRoot { get; set; } = string.Empty;
    public string BalanceFormula { get; set; } = string.Empty;
    public string ComplianceStatus { get; set; } = string.Empty;
}

public class ComplianceVerification
{
    public string VerificationId { get; set; } = string.Empty;
    public string ComplianceFramework { get; set; } = string.Empty;
    public string RegulatoryStatus { get; set; } = string.Empty;
    public DateTime LastAuditDate { get; set; }
    public DateTime NextAuditDate { get; set; }
    public List<string> ComplianceChecks { get; set; } = new();
    public string RiskRating { get; set; } = string.Empty;
    public string ComplianceOfficer { get; set; } = string.Empty;
    public string DigitalCertificate { get; set; } = string.Empty;
}

public class VaultAuditTrail
{
    public string AuditId { get; set; } = string.Empty;
    public string LedgerId { get; set; } = string.Empty;
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public List<AuditEvent> AuditEvents { get; set; } = new();
    public List<string> BlockchainAnchors { get; set; } = new();
}

public class AuditEvent
{
    public Guid EventId { get; set; }
    public DateTime Timestamp { get; set; }
    public string EventType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public string IpAddress { get; set; } = string.Empty;
    public string UserAgent { get; set; } = string.Empty;
}

public class VaultLedgerRequest
{
    public decimal Amount { get; set; }
    public string Purpose { get; set; } = "Bank Verification";
    public string Currency { get; set; } = "USD";
}

public class UgandaSwiftTransferRequest
{
    public Guid VaultId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Purpose { get; set; } = "URGENT PAYMENT TO UGANDA";
    public List<string> RequiredApprovers { get; set; } = new() { "Bryan", "GeneralBenjii" };
}

public class UgandaBankingDetails
{
    public string BeneficiaryName { get; set; } = string.Empty;
    public string BeneficiaryAccount { get; set; } = string.Empty;
    public string BeneficiaryAddress { get; set; } = string.Empty;
    public string BeneficiaryPOBox { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string BankSwiftCode { get; set; } = string.Empty;
    public string BankBranch { get; set; } = string.Empty;
    public string IntermediaryBankName { get; set; } = string.Empty;
    public string IntermediarySwiftCode { get; set; } = string.Empty;
    public string IntermediaryRoutingNumber { get; set; } = string.Empty;
    public string IntermediaryAccountNumber { get; set; } = string.Empty;
}

public class PACSTransferRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string DebtorAccount { get; set; } = string.Empty;
    public string CreditorAccount { get; set; } = string.Empty;
    public string RemittanceInformation { get; set; } = string.Empty;
    public string MessageType { get; set; } = "PACS.008";
}

public class PACSTransactionResult
{
    public string TransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime ProcessedAt { get; set; }
    public string MT103Trace { get; set; } = string.Empty;
}

public class PACSTransferDetails
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string DebtorAccount { get; set; } = string.Empty;
    public string CreditorAccount { get; set; } = string.Empty;
    public string RemittanceInformation { get; set; } = string.Empty;
}

public class PACSStatusDetails
{
    public string OriginalTransactionId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string StatusReason { get; set; } = string.Empty;
}

public class UserAccount
{
    public string UserId { get; set; } = string.Empty;
    public string Username { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public Dictionary<string, decimal> Balances { get; set; } = new();
    public List<TransactionRecord> TransactionHistory { get; set; } = new();
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

public class TransactionRecord
{
    public string TransactionId { get; set; } = string.Empty;
    public string PaymentId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public bool IsSimulated { get; set; } = false;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public string Description { get; set; } = string.Empty;
}

public class PaymentWebhookData
{
    [JsonPropertyName("payment_id")]
    public long PaymentId { get; set; }
    
    [JsonPropertyName("payment_status")]
    public string PaymentStatus { get; set; } = string.Empty;
    
    [JsonPropertyName("pay_amount")]
    public decimal PayAmount { get; set; }
    
    [JsonPropertyName("pay_currency")]
    public string PayCurrency { get; set; } = string.Empty;
    
    [JsonPropertyName("outcome_amount")]
    public decimal OutcomeAmount { get; set; }
    
    [JsonPropertyName("outcome_currency")]
    public string OutcomeCurrency { get; set; } = string.Empty;
}

public class OvexConversionRequest
{
    public decimal Amount { get; set; }
    public string FromCurrency { get; set; } = string.Empty;
    public string ToCurrency { get; set; } = "ZAR";
}

public class OvexTransferResponse
{
    [JsonPropertyName("transfer_id")]
    public string TransferId { get; set; } = string.Empty;
    
    [JsonPropertyName("vault_id")]
    public string VaultId { get; set; } = string.Empty;
    
    [JsonPropertyName("wallet_address")]
    public string WalletAddress { get; set; } = string.Empty;
    
    [JsonPropertyName("amount")]
    public decimal Amount { get; set; }
    
    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;
    
    [JsonPropertyName("status")]
    public string Status { get; set; } = string.Empty;
    
    [JsonPropertyName("network_fee")]
    public decimal NetworkFee { get; set; }
    
    [JsonPropertyName("processing_fee")]
    public decimal ProcessingFee { get; set; }
    
    [JsonPropertyName("estimated_arrival")]
    public string EstimatedArrival { get; set; } = string.Empty;
    
    [JsonPropertyName("created_at")]
    public long CreatedAt { get; set; }
}

public class OvexExchangeRatesResponse
{
    [JsonPropertyName("timestamp")]
    public long Timestamp { get; set; }
    
    [JsonPropertyName("rates")]
    public Dictionary<string, decimal> Rates { get; set; } = new();
    
    [JsonPropertyName("source")]
    public string Source { get; set; } = string.Empty;
    
    [JsonPropertyName("last_updated")]
    public string LastUpdated { get; set; } = string.Empty;
}

public class OvexConversionResponse
{
    [JsonPropertyName("conversion_id")]
    public string ConversionId { get; set; } = string.Empty;
    
    [JsonPropertyName("status")]
    public string Status { get; set; } = string.Empty;
    
    [JsonPropertyName("input_amount")]
    public decimal InputAmount { get; set; }
    
    [JsonPropertyName("input_currency")]
    public string InputCurrency { get; set; } = string.Empty;
    
    [JsonPropertyName("output_amount")]
    public decimal OutputAmount { get; set; }
    
    [JsonPropertyName("output_currency")]
    public string OutputCurrency { get; set; } = string.Empty;
    
    [JsonPropertyName("exchange_rate")]
    public decimal ExchangeRate { get; set; }
}

public class ProductionUSDTTransferRequest
{
    public decimal Amount { get; set; } = 100099m;
    public string Currency { get; set; } = "USDT";
    public string Purpose { get; set; } = "Production USDT transfer to OVEX";
    public bool ApprovedExecution { get; set; } = true;
}

public class HamiltonMReserveAccount
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string AccountName { get; set; } = "HamiltonM Reserve";
    public string BarclaysAccountId { get; set; } = "GB29BARC20031234567890";
    public string SepaAccountNumber { get; set; } = "GB29BARC20031234567890";
    public string SwiftCode { get; set; } = "BARCGB22";
    public string Currency { get; set; } = "GBP";
    public decimal Balance { get; set; } = 500000000m;
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public List<string> WhitelistedVaults { get; set; } = new() { "sasgin-vault", "kcsa-vault" };
}

public class SepaVaultPairingRequest
{
    public Guid VaultId { get; set; }
    public string ReserveAccountId { get; set; } = "hamiltonm-reserve";
    public decimal Amount { get; set; } = 150000m;
    public string Currency { get; set; } = "GBP";
    public string PaymentFormat { get; set; } = "sepa";
    public bool ApprovedExecution { get; set; } = true;
    public byte[] Signature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_SEPA_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    public string KoreID { get; set; } = string.Empty;
}

public class CapitecBankAccount
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string AccountName { get; set; } = "BW Maiden";
    public string AccountNumber { get; set; } = "1560706447";
    public string BankCode { get; set; } = "470010";
    public string BranchCode { get; set; } = "250655";
    public string Currency { get; set; } = "ZAR";
    public decimal Balance { get; set; } = 1000000m;
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public List<string> WhitelistedVaults { get; set; } = new() { "kcsa-vault", "sasgin-vault" };
}

public class VaultToBankWithdrawalRequest
{
    public string VaultId { get; set; } = "kcsa-vault";
    public string BankAccountId { get; set; } = "capitec-bw-maiden";
    public decimal Amount { get; set; } = 50000m;
    public string Currency { get; set; } = "ZAR";
    public string PaymentFormat { get; set; } = "eft";
    public bool ApprovedExecution { get; set; } = true;
    public byte[] Signature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_WITHDRAWAL_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    public string Reference { get; set; } = string.Empty;
    public string Priority { get; set; } = "NORMAL";
    public bool BypassApproval { get; set; } = false;
    public bool ForceImmediate { get; set; } = false;
}

public class CallableBondRequest
{
    public string BondType { get; set; } = string.Empty;
    public decimal Value { get; set; }
    public byte[] BeneficiarySignature { get; set; } = Array.Empty<byte>();
    public Guid BeneficiaryId { get; set; }
    public byte[] GuarantorSignature { get; set; } = Array.Empty<byte>();
    public Guid GuarantorId { get; set; }
    public Guid CustodianId { get; set; }
    public bool AutoInsurance { get; set; } = true;
    public bool NotarizedSurety { get; set; } = true;
}

public class VaultBankPairingRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string BankAccountId { get; set; } = string.Empty;
}

public class SouthAfricanBankTransferRequest
{
    public string VaultId { get; set; } = "kcsa-vault";
    public string BankName { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string PaymentFormat { get; set; } = "eft";
    public bool ForceExecution { get; set; } = true;
    public byte[] Signature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_WITHDRAWAL_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
}

public class FNBTransferRequest : SouthAfricanBankTransferRequest
{
    public FNBTransferRequest()
    {
        BankName = "FNB";
        Reference = "MRS007-U103";
        AccountNumber = "62893530727";
        Amount = 380000m;
    }
}

public class NedbankTransferRequest : SouthAfricanBankTransferRequest
{
    public NedbankTransferRequest()
    {
        BankName = "Nedbank";
        Reference = "83629204627";
        AccountNumber = "1107821126";
        Amount = 22000m;
    }
}

public class StandardBankTransferRequest : SouthAfricanBankTransferRequest
{
    public StandardBankTransferRequest()
    {
        BankName = "Standard Bank";
        Reference = "012748994";
        AccountNumber = "wilko accounting";
        Amount = 1000000m;
    }
}

public class ABNAMROTransferRequest
{
    public string VaultId { get; set; } = "kcsa-vault";
    public string BankName { get; set; } = "ABN AMRO Bank";
    public string SwiftCode { get; set; } = "ABNANL2A";
    public string AccountNumber { get; set; } = string.Empty;
    public string AccountHolder { get; set; } = "Erica Swart";
    public decimal Amount { get; set; } = 10000000m;
    public string Currency { get; set; } = "EUR";
    public string PaymentFormat { get; set; } = "sepa";
    public string Purpose { get; set; } = "approved maintenance";
    public bool ForceExecution { get; set; } = true;
    public byte[] Signature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_WITHDRAWAL_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    public string KoreID { get; set; } = string.Empty;
}

public class CapitecSovereignVaultRequest
{
    public string VaultName { get; set; } = "Capitec Sovereign Vault";
    public decimal VaultAmount { get; set; } = 50_000_000_000m;
    public string Currency { get; set; } = "ZAR";
    public List<string> AuthorizedSigners { get; set; } = new() { "Bryan", "General Benjii", "Lara", "Luke" };
}

public class CapitecZARTransferRequest
{
    public Guid VaultId { get; set; }
    public decimal Amount { get; set; } = 15_000_000m;
    public string Currency { get; set; } = "ZAR";
    public string TargetAccount { get; set; } = "1560706447";
    public string KoreID { get; set; } = string.Empty;
}
public class USDTTransferRequest
{
    public decimal Amount { get; set; }
    public string ToAddress { get; set; } = string.Empty;
    public string FromVault { get; set; } = string.Empty;
    public List<string> ApproverSignatures { get; set; } = new();
    public string KoreID { get; set; } = string.Empty;
}

public class VaultToWalletTransferRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string WalletAddress { get; set; } = string.Empty;
    public string ToWalletAddress { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USDT";
    public string Purpose { get; set; } = string.Empty;
    public string KoreID { get; set; } = string.Empty;
}

public class PaymentApprovalRequest
{
    public string PaymentId { get; set; } = string.Empty;
    public string ApproverSignature { get; set; } = string.Empty;
    public bool Approved { get; set; }
    public string KoreID { get; set; } = string.Empty;
    public byte[] LICKSignature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_LICK_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    public string SignerId { get; set; } = string.Empty;
    public string ApprovalNotes { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public List<PaymentSignature> Signatures { get; set; } = new();
    public byte[] Hash { get; set; } = Array.Empty<byte>();

}

public class UserIdentity
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string Username { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public List<string> Roles { get; set; } = new();
    public Dictionary<string, object> Claims { get; set; } = new();
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

public class AccessPermission
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string Resource { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public bool IsGranted { get; set; } = true;
}

public class KCSASasginIntegration
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string FilePath { get; set; } = string.Empty;
    public decimal AvailableBalance { get; set; }
    public DateTime LastSync { get; set; }
    public bool IsLegitimized { get; set; } = true;
}

public class BankOfAmericaPaymentRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string DestinationAccount { get; set; } = string.Empty;
    public string RoutingNumber { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
}

public class CapitecPaymentRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "ZAR";
    public string DestinationAccount { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
}

public class MultiDestinationPaymentRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Destination { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string RoutingNumber { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public List<Sentinel.Core.Services.QuantumSignature> Signatures { get; set; } = new();
}

public class PaymentResult
{
    public string PaymentId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime ProcessedAt { get; set; }
    public string TransactionHash { get; set; } = string.Empty;
}

public class MT103TraceRequest49M
{
    public string MT103Reference { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public decimal Amount { get; set; } = 49000000m;
    public bool ProductionMode { get; set; } = false;
}

public class BridgeNodeRequest
{
    public string ChainName { get; set; } = string.Empty;
    public string NodeType { get; set; } = string.Empty;
}

public class EmergencyPaymentRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Destination { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string EmergencyReason { get; set; } = string.Empty;
    public string EmergencyCode { get; set; } = string.Empty;
    public string RequestedBy { get; set; } = string.Empty;
    public List<string> EmergencyApprovers { get; set; } = new() { "Bryan", "GeneralBenjii" };
    public List<string> ReceivedApprovals { get; set; } = new();
    public int RequiredEmergencyApprovals { get; set; } = 2;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime ExpiresAt { get; set; } = DateTime.UtcNow.AddHours(2);
    public bool IsApproved => ReceivedApprovals.Count >= RequiredEmergencyApprovals;
    public bool IsExpired => DateTime.UtcNow > ExpiresAt;
    public string Status { get; set; } = "pending";
}

public class MT103TraceResult
{
    public string TraceId { get; set; } = string.Empty;
    public string MT103Reference { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Status { get; set; } = string.Empty;
    public List<TraceStep> TraceSteps { get; set; } = new();
    public List<string> ComplianceChecks { get; set; } = new();
    public bool ProductionMode { get; set; }
    public DateTime TracedAt { get; set; } = DateTime.UtcNow;
    public string RawResponse { get; set; } = string.Empty;
}

public class TraceStep
{
    public int Step { get; set; }
    public string Bank { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Details { get; set; } = string.Empty;
}

public class ProductionTraceRecord
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public string TraceId { get; set; } = string.Empty;
    public string MT103Reference { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string TraceResult { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime TracedAt { get; set; } = DateTime.UtcNow;
    public string RequestedBy { get; set; } = string.Empty;
    public bool IsProduction { get; set; } = true;
}

public class EmergencyPaymentBypassRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Destination { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string EmergencyReason { get; set; } = string.Empty;
    public string AuthorizedBy { get; set; } = string.Empty;
    public byte[] AuthSignature { get; set; } = Array.Empty<byte>();
}

public class RealTimeTraceRequest
{
    public int DurationMinutes { get; set; } = 60;
    public List<string> MonitoredReferences { get; set; } = new();
    public decimal MinAmount { get; set; } = 0;
    public bool AlertOnFailures { get; set; } = true;
}

public class ServiceResult<T>
{
    public bool Success { get; set; }
    public T? Data { get; set; }
    public string Message { get; set; } = string.Empty;
}

public class KrptApprovalRequest
{
    // PRODUCTION: ID generation requires real KoreID service integration
    // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
    public Guid TriggerId { get; set; }
    public string TriggerType { get; set; } = string.Empty;
    public string ActionRequired { get; set; } = string.Empty;
    public Guid SignerId { get; set; }
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public List<string> RequiredApprovers { get; set; } = new() { "Bryan", "GeneralBenjii", "Lara", "Luke" };
    public List<string> ReceivedApprovals { get; set; } = new();
    public int RequiredApprovalCount { get; set; } = 2;
    public string Status { get; set; } = "Pending";
    public bool IsApproved => ReceivedApprovals.Count >= RequiredApprovalCount;
    public string PayloadSummary { get; set; } = string.Empty;
    public double RiskScore { get; set; }
    public string ApprovalReason { get; set; } = string.Empty;
}

public class KrptApprovalResponse
{
    public Guid ApprovalId { get; set; }
    public string ApproverName { get; set; } = string.Empty;
    public string Signature { get; set; } = string.Empty;
    public string Decision { get; set; } = string.Empty;
    public string Reason { get; set; } = string.Empty;
    public DateTime ApprovedAt { get; set; } = DateTime.UtcNow;
}

public class KESFEscrowSession
{
    public string EscrowId { get; set; } = string.Empty;
    public string AssetId { get; set; } = string.Empty;
    public decimal TitleValue { get; set; }
    public List<string> Parties { get; set; } = new();
    public string VaultId { get; set; } = string.Empty;
    public List<EscrowCondition> Conditions { get; set; } = new();
    public EscrowStatus Status { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime UpdatedAt { get; set; }
    public List<UCCFilingResult> UCCFilings { get; set; } = new();
}

public class EscrowCondition
{
    public string ConditionId { get; set; } = string.Empty;
    public string Type { get; set; } = string.Empty;
    public object Value { get; set; } = new();
    public bool IsRequired { get; set; }
    public bool IsMet { get; set; }
    public string? VerifiedBy { get; set; }
    public DateTime? VerifiedAt { get; set; }
}

public class KESFEscrowRequest
{
    public string AssetId { get; set; } = string.Empty;
    public decimal TitleValue { get; set; }
    public List<string> Parties { get; set; } = new();
    public string VaultId { get; set; } = string.Empty;
    public List<EscrowCondition> Conditions { get; set; } = new();
}

public class KESFEscrowResult
{
    public string EscrowId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string AssetId { get; set; } = string.Empty;
    public decimal TitleValue { get; set; }
    public List<string> Parties { get; set; } = new();
    public string Message { get; set; } = string.Empty;
    public bool ConditionsValidated { get; set; }
    public bool AllConditionsMet { get; set; }
    public bool RequiredConditionsMet { get; set; }
    public SettlementRecord? SettlementRecord { get; set; }
    public string? TransactionId { get; set; }
}

public class SettlementRecord
{
    public string TransactionId { get; set; } = string.Empty;
    public string EscrowId { get; set; } = string.Empty;
    public bool SettlementComplete { get; set; }
    public DateTime ProcessedAt { get; set; }
    public List<ReleaseSignature> ReleaseSignatures { get; set; } = new();
    public string FinalHash { get; set; } = string.Empty;
}

public class ReleaseSignature
{
    public string SignerId { get; set; } = string.Empty;
    public string Signature { get; set; } = string.Empty;
    public DateTime SignedAt { get; set; }
    public bool IsValid { get; set; }
}

public class UCC1FilingRequest
{
    public string AssetId { get; set; } = string.Empty;
    public string DebtorName { get; set; } = string.Empty;
    public string SecuredPartyName { get; set; } = string.Empty;
    public string CollateralDescription { get; set; } = string.Empty;
    public string FilingJurisdiction { get; set; } = string.Empty;
    public decimal CollateralValue { get; set; }
}

public class UCC3ReleaseRequest
{
    public string AssetId { get; set; } = string.Empty;
    public string OriginalFilingId { get; set; } = string.Empty;
    public string AuthorizedParty { get; set; } = string.Empty;
    public string FilingJurisdiction { get; set; } = string.Empty;
    public UCC3ReleaseType? ReleaseType { get; set; }
}

public class UCCFilingResult
{
    public string FilingId { get; set; } = string.Empty;
    public string AssetId { get; set; } = string.Empty;
    public string FilingType { get; set; } = string.Empty;
    public bool IsValid { get; set; }
    public ValidationLevel ValidationLevel { get; set; }
    public string Message { get; set; } = string.Empty;
    public DateTime FiledAt { get; set; }
    public DateTime? ExpiresAt { get; set; }
    public string Jurisdiction { get; set; } = string.Empty;
    public string? DebtorName { get; set; }
    public string? SecuredPartyName { get; set; }
    public string? CollateralDescription { get; set; }
    public string? OriginalFilingId { get; set; }
    public string? ReleaseType { get; set; }
    public string? AuthorizedParty { get; set; }
}

public class KESFComplianceRequest
{
    public string EscrowId { get; set; } = string.Empty;
    public bool UCC1Validated { get; set; }
    public bool UCC3Cleared { get; set; }
    public bool PartiesSigned { get; set; }
    public bool FundsVerified { get; set; }
    public bool TitleVerified { get; set; }
    public double RiskScore { get; set; }
    public List<string> ComplianceFrameworks { get; set; } = new();
}

public enum EscrowStatus
{
    Initialized,
    FundsLocked,
    ConditionsPending,
    ReadyForRelease,
    Released,
    Cancelled,
    Expired
}

public enum UCC3ReleaseType
{
    FullRelease,
    PartialRelease,
    Amendment,
    Termination
}
