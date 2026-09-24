using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.DLT.Models;

namespace Common.Fabric.DLT
{
    public interface ISABankDLTService
    {
        Task<DLTAnchorResult> AnchorBankTransactionAsync(
            string koreId,
            string uetr,
            string pid,
            string sourceBankSwiftCode,
            string destinationBankSwiftCode,
            decimal amount,
            string currency,
            SASettlementRail settlementRail,
            BankRailEvidence evidence,
            CancellationToken ct = default);

        Task<DLTAnchorResult> AnchorWithArtifactsAsync(
            string koreId,
            string uetr,
            string pid,
            IReadOnlyList<DLTArtifact> artifacts,
            CancellationToken ct = default);

        Task BroadcastTransactionAsync(
            string koreId,
            string uetr,
            string pid,
            string anchorHash,
            CancellationToken ct = default);

        Task<DLTAnchorResult?> GetAnchorResultAsync(
            string koreId,
            CancellationToken ct = default);

        Task<IReadOnlyList<DLTAnchorResult>> GetAnchorHistoryAsync(
            string bankSwiftCode,
            DateTimeOffset from,
            DateTimeOffset to,
            int limit = 100,
            CancellationToken ct = default);

        Task<bool> ValidateAnchorAsync(
            string anchorHash,
            CancellationToken ct = default);

        Task<string> GenerateComplianceCertificateAsync(
            string koreId,
            string bankSwiftCode,
            decimal amount,
            string currency,
            CancellationToken ct = default);
    }

    public interface ISASWITCHClient
    {
        Task<SASWITCHTransactionResult> InitiateTransactionAsync(
            SASWITCHTransactionRequest request,
            CancellationToken ct = default);

        Task<SASWITCHTransactionResult> GetTransactionStatusAsync(
            string switchReference,
            CancellationToken ct = default);

        Task<SASWITCHTransactionResult> AcknowledgeTransactionAsync(
            string switchReference,
            string acknowledgmentCode,
            CancellationToken ct = default);

        Task<bool> ValidateParticipantAsync(
            string participantId,
            CancellationToken ct = default);

        Task<IReadOnlyList<SASWITCHTransactionResult>> GetPendingTransactionsAsync(
            string participantId,
            CancellationToken ct = default);
    }

    public interface IBankRailAdapter
    {
        string BankId { get; }
        string SwiftCode { get; }
        
        Task<BankRailEvidence> ExecuteTransferAsync(
            string sourceAccount,
            string destinationAccount,
            decimal amount,
            string currency,
            string reference,
            string koreId,
            CancellationToken ct = default);

        Task<BankRailEvidence> CaptureEvidenceAsync(
            string transactionId,
            CancellationToken ct = default);

        Task<string> GenerateMT103Async(
            string sourceAccount,
            string destinationAccount,
            decimal amount,
            string currency,
            string reference,
            string koreId,
            string uetr,
            CancellationToken ct = default);

        Task<string> GeneratePACS008Async(
            string sourceAccount,
            string destinationAccount,
            decimal amount,
            string currency,
            string reference,
            string koreId,
            string uetr,
            CancellationToken ct = default);

        Task<bool> ValidateAccountAsync(
            string accountNumber,
            CancellationToken ct = default);
    }
}
