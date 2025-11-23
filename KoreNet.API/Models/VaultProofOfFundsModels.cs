using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class VaultProofOfFundsPackRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string OperationKoreId { get; set; } = string.Empty;
        public bool IncludeSystemLedger { get; set; }
        public bool IncludeBankStatement { get; set; }
        public bool IncludeVaultCertificateBofA { get; set; }
        public bool IncludeVaultCertificateKoreNet { get; set; }
        public bool IncludeVaultSummary { get; set; }
        public bool IncludeBlackScreen { get; set; }
        public bool IncludeEscrowDetails { get; set; }
        public bool IncludePairingDetails { get; set; }
        public bool IncludeMT103 { get; set; }
        public bool IncludePACS008 { get; set; }
        public bool IncludeDeepTraces { get; set; }
        public bool IncludeComplianceCertificates { get; set; }
        public bool IncludeAMLInfo { get; set; }
        public bool IncludeDigitalNotarization { get; set; }
        public List<string> Signatories { get; set; } = new();
        public Dictionary<string, object> BankDetails { get; set; } = new();
        public Dictionary<string, object> EscrowDetails { get; set; } = new();
    }

    public class VaultProofOfFundsPackResult
    {
        public bool Success { get; set; }
        public string PackageId { get; set; } = string.Empty;
        public List<GeneratedDocument> Documents { get; set; } = new();
        public string PdfPath { get; set; } = string.Empty;
        public int DocumentCount { get; set; }
        public long FileSizeBytes { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class GeneratedDocument
    {
        public string DocumentType { get; set; } = string.Empty;
        public string DocumentName { get; set; } = string.Empty;
        public string FilePath { get; set; } = string.Empty;
        public long FileSizeBytes { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class VaultSyncInitializeRequest
    {
        public bool EnableEscrow { get; set; }
        public bool EnableSTP { get; set; }
        public bool EnableLedgerSync { get; set; }
        public bool EnablePrimaryFunding { get; set; }
        public bool EnableQuantumInfra { get; set; }
        public bool EnableQuestLayer { get; set; }
        public bool EnableOmniversalIntegration { get; set; }
        public bool EnableKESFEscrow { get; set; }
        public bool EnableKoreRouter { get; set; }
        public bool EnableKoreOrchestrator { get; set; }
        public bool EnablePassport { get; set; }
        public bool EnableSymbolic { get; set; }
        public decimal EscrowAmount { get; set; }
        public bool BroadcastToULL { get; set; }
        public bool BroadcastToBALKC { get; set; }
        public bool BroadcastToKoreNetwork { get; set; }
        public bool BroadcastToKorePulse { get; set; }
        public bool BroadcastToKoreGuard { get; set; }
        public bool BroadcastToKoreRouter { get; set; }
        public bool BroadcastToKoreSettlement { get; set; }
    }

    public class VaultSyncInitializeResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public List<string> FeaturesEnabled { get; set; } = new();
        public Dictionary<string, string> BroadcastStatus { get; set; } = new();
        public DateTime SyncedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class BridgeConfigurationRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string Subdomain { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public bool IsPrimaryFundingSource { get; set; }
        public bool LimitScopeToBankOfAmerica { get; set; }
        public List<string> AllowedRails { get; set; } = new();
        public bool EnableMTLS { get; set; }
        public bool EnableLICKAuth { get; set; }
    }

    public class BridgeConfigurationResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string Subdomain { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public bool IsPrimaryFundingSource { get; set; }
        public List<string> AllowedRails { get; set; } = new();
        public DateTime ConfiguredAt { get; set; }
        public string BridgeUrl { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }
}
