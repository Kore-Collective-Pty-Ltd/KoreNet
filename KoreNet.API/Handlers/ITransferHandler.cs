using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using KoreNet.API.Controllers;

using KoreNet.API.Models;

namespace KoreNet.API.Handlers
{
    public interface ITransferHandler
    {
        Task<TransferResult> ProcessVaultTransferAsync(string fromVaultId, string toVaultId, double amount, string[] signers);
        Task<TransferResult> ProcessCryptoTransferAsync(string fromVaultId, string toAddress, double amount, string currency, string[] signers);
        Task<TransferResult> ProcessCryptoTransferAsync(HandlerCryptoTransferRequest request);
        Task<TransferResult> ProcessFiatConversionAsync(string vaultId, double amount, string fromCurrency, string toCurrency, string[] signers);
        Task<TransferResult> ProcessLickExtractionAsync(string vaultId, double amount, string extractionType, string[] signers);
        Task<TransferResult> ProcessLickExtractionAsync(LickExtractionCommand command);
        Task<TransferResult> ProcessFundTreasuryFromVaultAsync(FundTreasuryFromVaultCommand command);
        Task<TransferStatus> GetTransferStatusAsync(string transferId);
        Task<bool> ValidateMultiSignatureAsync(string vaultId, string[] signers, int threshold);
        Task<TransferResult> ProcessVaultToBankTransferAsync(Models.VaultToBankTransferRequest request);
        Task<TransferResult> ProcessWiseBusinessTransferAsync(Models.WiseBusinessTransferRequest request);
        Task<TransferResult> ProcessAbsaFromVaultTransferAsync(Models.AbsaFromVaultTransferRequest request);
        Task<TransferResult> ProcessNedbankFromVaultTransferAsync(Models.NedbankFromVaultTransferRequest request);
        Task<TransferResult> ProcessTymebankFromVaultTransferAsync(Models.TymebankFromVaultTransferRequest request);
        Task<TransferResult> ProcessAfricanBankFromVaultTransferAsync(Models.AfricanBankFromVaultTransferRequest request);
        Task<TransferResult> ProcessIthalaFromVaultTransferAsync(Models.IthalaFromVaultTransferRequest request);
        Task<TransferResult> ProcessFnbFromVaultTransferAsync(Models.FnbFromVaultTransferRequest request);
        Task<TransferResult> ProcessCapitecFromVaultTransferAsync(Models.CapitecFromVaultTransferRequest request);
        Task<Models.WiseBeneficiaryResult> ProcessWiseBusinessTransferAsync(Models.WiseBeneficiaryRequest request);
        Task<TransferResult> ProcessStanlibFromVaultTransferAsync(Models.StanlibFromVaultTransferRequest request);
        Task<string> PairBankAccountAsync(string vaultId, string bankAccountId, string bankName, string swiftCode);
        Task<List<Models.BankAccountPairing>> GetPairedBankAccountsAsync(string vaultId);
        Task<TransferResult> ProcessBitcoinTransferAsync(Models.BitcoinTransferRequest request);
        Task<TransferResult> ExecuteBitcoinTransferAsync(double amount, string destination, string sourceVault);
        Task<TransferResult> ExecuteEthereumTransferAsync(double amount, string destination, string sourceVault);
        Task<Models.NostroTransferResult> ProcessNostroTransferAsync(Models.NostroTransferRequest request);
        Task<TransferResult> ProcessLiquidityBridgeCryptoTransferAsync(string sourceBridge, string toAddress, double amount, string currency, string network, string[] signers, bool approvedExecution);
        Task<TransferResult> ProcessSpectroCoinLiquidityBridgeTransferAsync(TransferRequest request);
        Task<TransferResult> ProcessIbanTransferAsync(Models.IbanTransferRequest request, Models.IbanTransferResponse parcelResult);

    }


    public class HandlerCryptoTransferRequest
    {
        public string FromVaultId { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
        public TransferSignature[] Signatures { get; set; } = Array.Empty<TransferSignature>();
        public string TransferType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class TransferSignature
    {
        public string Signer { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string PublicKey { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }


    public class TransferResult
    {
        public bool Success { get; set; }
        public string Error { get; set; } = string.Empty;
        public string TransferId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string BlockchainTxId { get; set; } = string.Empty;
        public string BlockchainTransactionId { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string ExternalAddress { get; set; } = string.Empty;
        public double ConvertedAmount { get; set; }
        public string ExtractionResult { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Destination { get; set; } = string.Empty;
        public string Source { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string WithdrawalId { get; set; } = string.Empty;
    }

    public class TransferStatus
    {
        public string TransferId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class TransferRequest
    {
        public string Currency { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string[] RequiredSigners { get; set; } = Array.Empty<string>();
        public bool ExecutionApproved { get; set; }
    }
}
