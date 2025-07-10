using System;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class TransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string BlockchainTxId { get; set; } = string.Empty;
        public string ExternalAddress { get; set; } = string.Empty;
        public double ConvertedAmount { get; set; }
        public string ExtractionResult { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class TransferStatus
    {
        public string TransferId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class VaultToBankTransferRequest
    {
        public Guid VaultId { get; set; }
        public string BankAccountId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public string SwiftCode { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
    }

    public class HighValueTransferRequest
    {
        public Guid VaultId { get; set; }
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public string ComplianceReference { get; set; } = string.Empty;
    }

    public class ABSASettlementRequest
    {
        public Guid VaultId { get; set; }
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementType { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
    }

    public class BankAccountPairing
    {
        public string PairingId { get; set; } = string.Empty;
        public Guid VaultId { get; set; }
        public string BankAccountId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public DateTime PairedAt { get; set; }
        public string VaultType { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public int MultiSignatureThreshold { get; set; }
        public string KCSAReference { get; set; } = string.Empty;
    }

    public class CapitecTransferRequest
    {
        public Guid VaultId { get; set; }
        public double Amount { get; set; } = 15000000;
        public string Currency { get; set; } = "ZAR";
        public string Purpose { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public string ComplianceReference { get; set; } = string.Empty;
    }

    public class BitcoinTransferRequest
    {
        public Guid VaultId { get; set; }
        public string ToAddress { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "BTC";
        public string Purpose { get; set; } = string.Empty;
        public string Priority { get; set; } = "Normal";
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class AbsaFromVaultTransferRequest
    {
        public Guid VaultId { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class AbsaVaultToAccountRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Reference { get; set; } = string.Empty;
    }

    public class AbsaTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

}
