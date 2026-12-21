using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>
    /// Interface for bank treasury connectors.
    /// Provides pluggable abstraction for different bank integrations.
    /// </summary>
    public interface IBankTreasuryConnector
    {
        /// <summary>
        /// Gets the bank identifier this connector supports.
        /// </summary>
        string BankIdentifier { get; }

        /// <summary>
        /// Gets the bank BIC/SWIFT code.
        /// </summary>
        string BankBic { get; }

        /// <summary>
        /// Gets whether this connector supports API-based execution.
        /// </summary>
        bool SupportsApiExecution { get; }

        /// <summary>
        /// Validates the transfer instruction before execution.
        /// </summary>
        Task<BankConnectorValidationResult> ValidateInstructionAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default);

        /// <summary>
        /// Confirms beneficiary account details.
        /// </summary>
        Task<BeneficiaryConfirmationResult> ConfirmBeneficiaryAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default);

        /// <summary>
        /// Executes an intrabank (book) transfer.
        /// </summary>
        Task<BankConnectorResult> ExecuteIntrabankAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default);

        /// <summary>
        /// Executes a domestic clearing transfer (RTGS, ACH, etc.).
        /// </summary>
        Task<BankConnectorResult> ExecuteDomesticAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default);

        /// <summary>
        /// Executes a SWIFT MT103 international transfer.
        /// </summary>
        Task<BankConnectorResult> ExecuteSwiftMt103Async(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default);

        /// <summary>
        /// Queries the status of a transfer.
        /// </summary>
        Task<BankConnectorStatusResult> QueryStatusAsync(
            string bankReference,
            string? uetr = null,
            CancellationToken ct = default);

        /// <summary>
        /// Generates a Bank Ops Note for manual execution fallback.
        /// </summary>
        Task<BankOpsNote> GenerateOpsNoteAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Validation result from bank connector.
    /// </summary>
    public class BankConnectorValidationResult
    {
        public bool IsValid { get; set; }
        public string? ValidationReference { get; set; }
        public System.Collections.Generic.List<string> Errors { get; set; } = new();
        public System.Collections.Generic.List<string> Warnings { get; set; } = new();
        public bool AccountExists { get; set; }
        public bool SufficientFunds { get; set; }
        public decimal? AvailableBalance { get; set; }
        public System.DateTime ValidatedAt { get; set; } = System.DateTime.UtcNow;
    }

    /// <summary>
    /// Status result from bank connector query.
    /// </summary>
    public class BankConnectorStatusResult
    {
        public bool Success { get; set; }
        public string? BankReference { get; set; }
        public string? UETR { get; set; }
        public string Status { get; set; } = string.Empty;
        public string StatusDescription { get; set; } = string.Empty;
        public bool IsCompleted { get; set; }
        public bool IsFailed { get; set; }
        public bool IsPending { get; set; }
        public System.DateTime? CompletedAt { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
    }
}
