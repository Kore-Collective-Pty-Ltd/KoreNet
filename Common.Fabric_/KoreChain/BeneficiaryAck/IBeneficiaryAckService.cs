using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.KoreChain.BeneficiaryAck
{
    /// <summary>
    /// Service interface for managing beneficiary acknowledgments on KoreChain.
    /// Handles both normal ACK flows (beneficiary-signed) and forced ACK flows (operator override).
    /// </summary>
    public interface IBeneficiaryAckService
    {
        /// <summary>
        /// Creates a new transaction record on KoreChain with beneficiaryAck=false, ackVisible=false.
        /// Called by orchestrator when a new payment/transaction is created.
        /// </summary>
        Task<BeneficiaryAckResult> CreateTxAsync(CreateTxAckRequest request, CancellationToken ct = default);

        /// <summary>
        /// Sets beneficiary ACK for a transaction (normal flow).
        /// Called when beneficiary responds with signed ACK payload.
        /// Stores evidence, computes hash, and submits on-chain transaction.
        /// </summary>
        Task<BeneficiaryAckResult> SetBeneficiaryAckAsync(SetBeneficiaryAckRequest request, CancellationToken ct = default);

        /// <summary>
        /// Forces beneficiary ACK (operator override flow).
        /// Requires policy engine approval before execution.
        /// Called when beneficiary is unreachable after all retry attempts.
        /// </summary>
        Task<ForceAckResult> ForceBeneficiaryAckAsync(ForceAckRequest request, CancellationToken ct = default);

        /// <summary>
        /// Gets the current ACK status for a transaction.
        /// </summary>
        Task<AckStatusResult> GetAckStatusAsync(string txId, CancellationToken ct = default);

        /// <summary>
        /// Gets the current ACK status by KoreID.
        /// </summary>
        Task<AckStatusResult> GetAckStatusByKoreIdAsync(string koreId, CancellationToken ct = default);

        /// <summary>
        /// Gets the current ACK status by UETR.
        /// </summary>
        Task<AckStatusResult> GetAckStatusByUetrAsync(string uetr, CancellationToken ct = default);

        /// <summary>
        /// Reveals an existing ACK (makes it visible) without changing the ACK itself.
        /// Used when evidence already exists but visibility was deferred.
        /// </summary>
        Task<BeneficiaryAckResult> RevealAckAsync(string txId, string operatorId, CancellationToken ct = default);
    }
}
