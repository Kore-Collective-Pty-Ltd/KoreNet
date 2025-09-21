using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class BankOfCommonwealthConfig
    {
        public string BankName { get; set; } = "Bank of Commonwealth";
        public string Domicile { get; set; } = "Montserrat, British West Indies";
        public string Registration { get; set; } = "L0004/2018";
        public List<CorrespondentAccount> CorrespondentAccounts { get; set; } = new();
        public KoreIdBinding KoreIdBinding { get; set; } = new();
        public SystemsActivated SystemsActivated { get; set; } = new();
        public List<string> PaymentSystemsIntegrated { get; set; } = new();
        public List<string> ExchangesSynced { get; set; } = new();
        public CurrencyConversionConfig CurrencyConversion { get; set; } = new();
        public LedgerOperationsConfig LedgerOperations { get; set; } = new();
        public SecurityValidationConfig SecurityValidation { get; set; } = new();
    }

    public class CorrespondentAccount
    {
        [Required]
        public string Currency { get; set; } = string.Empty;
<<<<<<< HEAD

        [Required]
        public string Swift { get; set; } = string.Empty;

        [Required]
        public string Bank { get; set; } = string.Empty;

=======
        
        [Required]
        public string Swift { get; set; } = string.Empty;
        
        [Required]
        public string Bank { get; set; } = string.Empty;
        
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        public string? IntermediaryBank { get; set; }
        public string? IntermediaryAccount { get; set; }
        public List<AccountDetail> Accounts { get; set; } = new();
        public string? Account { get; set; }
        public string? Iban { get; set; }
<<<<<<< HEAD

        [Required]
        public string LedgerMap { get; set; } = string.Empty;

=======
        
        [Required]
        public string LedgerMap { get; set; } = string.Empty;
        
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        public string? LedgerPrefix { get; set; }
        public IntermediaryDetails? Intermediary { get; set; }
    }

    public class AccountDetail
    {
        public string Iban { get; set; } = string.Empty;
        public string LedgerMap { get; set; } = string.Empty;
    }

    public class IntermediaryDetails
    {
        public string Bank { get; set; } = string.Empty;
        public string? Iban { get; set; }
        public string? Account { get; set; }
    }

    public class KoreIdBinding
    {
        public string Entity { get; set; } = "Bank of Commonwealth";
<<<<<<< HEAD
        public string KoreId { get; set; } = "150125a1/b231f4e5-3487-0a1b-03e8-001540009abc";
=======
        public string KoreId { get; set; } = "KORE-ID:COMMBANK-UK-MT";
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        public string VaultId { get; set; } = "KOREVAULT-MT-13";
    }

    public class SystemsActivated
    {
        public bool KoreSat { get; set; } = true;
        public bool KoreDoctor { get; set; } = true;
        public bool RumbleTPS { get; set; } = true;
        public bool SuperSonik { get; set; } = true;
        public bool LICK_AI { get; set; } = true;
        public bool InvisibleHandSystem { get; set; } = true;
    }

    public class CurrencyConversionConfig
    {
        public List<string> Engines { get; set; } = new()
        {
            "KoreNow FXCore",
<<<<<<< HEAD
            "Livinci Conversion Gateway",
=======
            "Livinci Conversion Gateway", 
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
            "SuperSonik QuantumFX"
        };
        public string SupportedPairs { get; set; } = "ALL major + exotic pairs including crypto/fiat";
    }

    public class LedgerOperationsConfig
    {
        public bool CreditEnabled { get; set; } = true;
        public bool DebitEnabled { get; set; } = true;
        public bool DepositTracking { get; set; } = true;
        public bool AutoReconciliation { get; set; } = true;
        public bool TokenizedAssetSupport { get; set; } = true;
        public bool RealWorldAssetPairing { get; set; } = true;
    }

    public class SecurityValidationConfig
    {
        public bool BiometricKoreIdRequired { get; set; } = true;
        public bool SovereignAssetSync { get; set; } = true;
        public string InvisibleHandAudit { get; set; } = "Active";
        public string LivinciCodexHash { get; set; } = "ACTIVE-777-PATCH";
    }
}
