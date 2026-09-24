using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class CallableSuretyBondRequest
    {
        [Required]
        public string BeneficiaryName { get; set; } = string.Empty;
        
        [Required]
        public string CounterpartyName { get; set; } = string.Empty;
        
        [Required]
        [Range(1000000, 100000000)]
        public decimal BondAmount { get; set; } = 25000000m;
        
        [Required]
        public string Currency { get; set; } = "USD";
        
        [Required]
        public string Purpose { get; set; } = string.Empty;
        
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        
        public int MultiSignatureThreshold { get; set; } = 2;
        
        public DrawdownSchedule DrawdownSchedule { get; set; } = new();
        
        public string DisputeResolutionMechanism { get; set; } = "independent_international_assayer";
        
        public bool EnableBinanceRegistry { get; set; } = true;
        
        public bool EnableLloydsInsurance { get; set; } = true;
    }

    public class PromissoryBondRequest
    {
        [Required]
        public string BeneficiaryName { get; set; } = string.Empty;
        
        [Required]
        public string CounterpartyName { get; set; } = string.Empty;
        
        [Required]
        [Range(1000000, 100000000)]
        public decimal BondAmount { get; set; } = 25000000m;
        
        [Required]
        public string Currency { get; set; } = "USD";
        
        [Required]
        public string Purpose { get; set; } = string.Empty;
        
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        
        public int MultiSignatureThreshold { get; set; } = 2;
        
        public DrawdownSchedule DrawdownSchedule { get; set; } = new();
        
        public string DisputeResolutionMechanism { get; set; } = "independent_international_assayer";
        
        public bool EnableBinanceRegistry { get; set; } = true;
        
        public bool EnableLloydsInsurance { get; set; } = true;
        
        public DateTime MaturityDate { get; set; }
        
        public decimal InterestRate { get; set; } = 0m;
        
        public string PaymentTerms { get; set; } = "upon_completion_and_registration";
    }

    public class DrawdownSchedule
    {
        public DrawdownStage PreTransferDrawdown { get; set; } = new()
        {
            Amount = 2500000m,
            Currency = "USD",
            Conditions = "Deposits, professional fees, guarantee-related expenses"
        };
        
        public DrawdownStage PostCompletionBalance { get; set; } = new()
        {
            Amount = 22500000m,
            Currency = "USD", 
            Conditions = "Upon successful property transfer, registration, and completion of contracted services"
        };
    }

    public class DrawdownStage
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Conditions { get; set; } = string.Empty;
        public DateTime? ExecutionDate { get; set; }
        public string Status { get; set; } = "pending";
    }

    public class CallableSuretyBond
    {
        public string BondId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string CounterpartyName { get; set; } = string.Empty;
        public decimal BondAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Purpose { get; set; } = string.Empty;
        public string BondType { get; set; } = "callable_surety_bond";
        public DateTime IssuedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public int MultiSignatureThreshold { get; set; }
        public DrawdownSchedule DrawdownSchedule { get; set; } = new();
        public string DisputeResolutionMechanism { get; set; } = string.Empty;
        public string Status { get; set; } = "active";
        public string NotarisedBy { get; set; } = "KoreNet-Sovereign-Authority";
        public BinanceRegistryRecord? BinanceRegistry { get; set; }
        public LloydsInsurancePolicy? LloydsInsurance { get; set; }
    }

    public class PromissoryBond
    {
        public string BondId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string CounterpartyName { get; set; } = string.Empty;
        public decimal BondAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Purpose { get; set; } = string.Empty;
        public string BondType { get; set; } = "promissory_bond";
        public DateTime IssuedAt { get; set; }
        public DateTime MaturityDate { get; set; }
        public decimal InterestRate { get; set; }
        public string PaymentTerms { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public int MultiSignatureThreshold { get; set; }
        public DrawdownSchedule DrawdownSchedule { get; set; } = new();
        public string DisputeResolutionMechanism { get; set; } = string.Empty;
        public string Status { get; set; } = "active";
        public string NotarisedBy { get; set; } = "KoreNet-Sovereign-Authority";
        public BinanceRegistryRecord? BinanceRegistry { get; set; }
        public LloydsInsurancePolicy? LloydsInsurance { get; set; }
    }

    public class BinanceRegistryRecord
    {
        public string RegistryId { get; set; } = string.Empty;
        public string AssetId { get; set; } = string.Empty;
        public string BlockchainNetwork { get; set; } = "Binance_Smart_Chain";
        public string ContractAddress { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public DateTime RecordedAt { get; set; }
        public string Status { get; set; } = "recorded";
        public string ImmutableProof { get; set; } = string.Empty;
        public string CertificateStatus { get; set; } = "✅ Issued and active";
    }

    public class LloydsInsurancePolicy
    {
        public string PolicyId { get; set; } = string.Empty;
        public string SyndicateNumber { get; set; } = "4472";
        public decimal CoverageAmount { get; set; }
        public decimal CoveragePercentage { get; set; } = 200m;
        public string PolicyType { get; set; } = "callable_bond_comprehensive";
        public DateTime IssuedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string Underwriter { get; set; } = "Lloyd's of London";
        public string Status { get; set; } = "active";
        public string ComplianceEndorsement { get; set; } = "✅ APPROVED";
        public string PolicyDraft { get; set; } = string.Empty;
        public string ContactName { get; set; } = "James Whitmore";
        public string ContactEmail { get; set; } = "claims@lloyds.com";
        public string ContactPhone { get; set; } = "+44 20 7327 1000";
        public string Currency { get; set; } = "USD";
    }

    public class BondCreationResult
    {
        public bool Success { get; set; }
        public string BondId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string CertificateContent { get; set; } = string.Empty;
        public BinanceRegistryRecord? BinanceRegistry { get; set; }
        public LloydsInsurancePolicy? LloydsInsurance { get; set; }
        public DrawdownSchedule? DrawdownSchedule { get; set; }
    }

    public class DisputeResolutionRequest
    {
        [Required]
        public string BondId { get; set; } = string.Empty;
        
        [Required]
        public string DisputeType { get; set; } = string.Empty;
        
        [Required]
        public string DisputeDescription { get; set; } = string.Empty;
        
        public string RequestedAssayer { get; set; } = string.Empty;
        
        public string[] SupportingDocuments { get; set; } = Array.Empty<string>();
    }

    public class AssayerResolution
    {
        public string ResolutionId { get; set; } = string.Empty;
        public string BondId { get; set; } = string.Empty;
        public string AssayerName { get; set; } = string.Empty;
        public string AssayerCredentials { get; set; } = string.Empty;
        public DateTime ResolutionDate { get; set; }
        public string Resolution { get; set; } = string.Empty;
        public string Status { get; set; } = "pending";
        public bool IsBinding { get; set; } = true;
    }
}
