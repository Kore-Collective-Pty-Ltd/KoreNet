using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.KoreChain.BeneficiaryAck
{
    /// <summary>
    /// Policy engine interface for managing force ACK approvals.
    /// Enforces multi-sig or threshold-based approvals before forced ACK execution.
    /// </summary>
    public interface IAckPolicyEngine
    {
        /// <summary>
        /// Starts a new force ACK request and initiates approval workflow.
        /// </summary>
        Task<ForceAckPolicyRequest> StartForceAckRequestAsync(
            string txId,
            string koreId,
            string operatorId,
            string reason,
            string evidenceUri,
            string evidenceHash,
            CancellationToken ct = default);

        /// <summary>
        /// Records an approval for a force ACK request.
        /// </summary>
        Task<ApprovalResult> ApproveForceAckAsync(
            string requestId,
            string approverId,
            string signature,
            CancellationToken ct = default);

        /// <summary>
        /// Validates whether a force ACK request has met approval requirements.
        /// </summary>
        Task<ForceAckValidationResult> ValidateForceAckAsync(
            ForceAckPolicyRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Gets the current status of a force ACK request.
        /// </summary>
        Task<ForceAckPolicyRequest> GetForceAckRequestAsync(
            string requestId,
            CancellationToken ct = default);

        /// <summary>
        /// Gets all pending force ACK requests for an approver.
        /// </summary>
        Task<List<ForceAckPolicyRequest>> GetPendingRequestsForApproverAsync(
            string approverId,
            CancellationToken ct = default);

        /// <summary>
        /// Marks a force ACK request as executed after successful on-chain transaction.
        /// </summary>
        Task<bool> MarkRequestExecutedAsync(
            string requestId,
            string transactionHash,
            CancellationToken ct = default);

        /// <summary>
        /// Rejects a force ACK request.
        /// </summary>
        Task<bool> RejectForceAckRequestAsync(
            string requestId,
            string rejectedBy,
            string reason,
            CancellationToken ct = default);
    }

    public class ApprovalResult
    {
        public bool Success { get; set; }
        public string RequestId { get; set; } = string.Empty;
        public string ApproverId { get; set; } = string.Empty;
        public int CurrentApprovals { get; set; }
        public int RequiredApprovals { get; set; }
        public bool ThresholdMet { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ForceAckValidationResult
    {
        public bool IsApproved { get; set; }
        public string RequestId { get; set; } = string.Empty;
        public int CurrentApprovals { get; set; }
        public int RequiredApprovals { get; set; }
        public List<string> ApprovedBy { get; set; } = new();
        public List<string> PendingApprovers { get; set; } = new();
        public string DenialReason { get; set; } = string.Empty;
    }
}
