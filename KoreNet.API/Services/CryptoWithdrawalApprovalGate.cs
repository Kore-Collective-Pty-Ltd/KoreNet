using global::Common.Fabric.Audit;
using KoreNet.API.Messaging;
using KoreNet.API.Models;
using KoreNet.API.Utilities;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Maker-checker gate in front of every crypto withdrawal that reaches the Fabric relay or a
    /// chain. A withdrawal is broadcast only against an Approved, unconsumed approval of type
    /// <see cref="PaymentType"/> whose vault, asset, amount and destination match the request
    /// exactly, and whose approving votes come from someone other than the maker. The approval is
    /// consumed before the broadcast, so one approval can never authorise two sends.
    /// </summary>
    public interface ICryptoWithdrawalApprovalGate
    {
        Task<CryptoWithdrawalApprovalDecision> AuthorizeAndConsumeAsync(
            CryptoWithdrawalApprovalClaim claim,
            CancellationToken cancellationToken = default);
    }

    public sealed record CryptoWithdrawalApprovalClaim(
        string? ApprovalRequestId,
        string VaultId,
        string Cryptocurrency,
        decimal Amount,
        string DestinationAddress,
        string TransactionId);

    public sealed record CryptoWithdrawalApprovalDecision(
        bool Authorized,
        string Code,
        string Reason,
        string? ApprovalRequestId,
        string? MakerId)
    {
        public static CryptoWithdrawalApprovalDecision Deny(string code, string reason, string? approvalRequestId) =>
            new(false, code, reason, approvalRequestId, null);
    }

    public sealed class CryptoWithdrawalApprovalGate : ICryptoWithdrawalApprovalGate
    {
        public const string PaymentType = "crypto_withdrawal";
        public const string ErrorTopic = "korenet-payment-errors";

        // Striped locks serialise concurrent consumption of the same approval inside a pod
        // without an unbounded per-id dictionary.
        private static readonly SemaphoreSlim[] Stripes =
            Enumerable.Range(0, 64).Select(_ => new SemaphoreSlim(1, 1)).ToArray();

        private readonly IApprovalWorkflowService _approvals;
        private readonly IAuditTrail _auditTrail;
        private readonly IEventPublisher _events;
        private readonly ILogger<CryptoWithdrawalApprovalGate> _logger;

        public CryptoWithdrawalApprovalGate(
            IApprovalWorkflowService approvals,
            IAuditTrail auditTrail,
            IEventPublisher events,
            ILogger<CryptoWithdrawalApprovalGate> logger)
        {
            _approvals = approvals;
            _auditTrail = auditTrail;
            _events = events;
            _logger = logger;
        }

        public static string NormalizeAsset(string? asset) =>
            (asset ?? string.Empty).Trim().ToUpperInvariant() switch
            {
                "BITCOIN" => "BTC",
                "ETHEREUM" => "ETH",
                var other => other
            };

        public async Task<CryptoWithdrawalApprovalDecision> AuthorizeAndConsumeAsync(
            CryptoWithdrawalApprovalClaim claim,
            CancellationToken cancellationToken = default)
        {
            ArgumentNullException.ThrowIfNull(claim);

            var approvalId = claim.ApprovalRequestId?.Trim();
            if (string.IsNullOrEmpty(approvalId))
            {
                return await DenyAsync(claim, CryptoWithdrawalApprovalDecision.Deny(
                    "APPROVAL_REQUIRED",
                    "A crypto withdrawal requires an approved maker-checker request (approvalRequestId).",
                    null), cancellationToken);
            }

            var stripe = Stripes[(int)((uint)StringComparer.Ordinal.GetHashCode(approvalId) % (uint)Stripes.Length)];
            await stripe.WaitAsync(cancellationToken);
            try
            {
                ApprovalRequest approval;
                try
                {
                    approval = await _approvals.GetApprovalRequestAsync(approvalId);
                }
                catch (KeyNotFoundException)
                {
                    return await DenyAsync(claim, CryptoWithdrawalApprovalDecision.Deny(
                        "APPROVAL_NOT_FOUND", "No approval request exists with this id.", approvalId), cancellationToken);
                }

                var decision = Evaluate(approval, claim, approvalId);
                if (!decision.Authorized)
                {
                    return await DenyAsync(claim, decision, cancellationToken);
                }

                // Consume before broadcasting: a failed broadcast costs a fresh approval, but a
                // single approval can never authorise a second send.
                if (!await _approvals.MarkApprovalExecutedAsync(approvalId, cancellationToken))
                {
                    return await DenyAsync(claim, CryptoWithdrawalApprovalDecision.Deny(
                        "APPROVAL_CONSUME_FAILED", "The approval could not be consumed; the withdrawal was not sent.", approvalId),
                        cancellationToken);
                }

                await _auditTrail.LogAsync("CryptoWithdrawalApprovalConsumed", new
                {
                    transactionId = claim.TransactionId,
                    approvalRequestId = approvalId,
                    paymentId = approval.PaymentId,
                    maker = approval.InitiatedBy,
                    checkers = approval.Votes
                        .Where(v => v.Decision == VoteDecision.Approve)
                        .Select(v => v.VoterId)
                        .ToArray(),
                    vaultId = LogSanitizer.MaskVaultId(claim.VaultId),
                    asset = NormalizeAsset(claim.Cryptocurrency),
                    amount = claim.Amount,
                    destinationAddress = LogSanitizer.MaskAddress(claim.DestinationAddress),
                    timestampUtc = DateTime.UtcNow
                });

                return decision;
            }
            finally
            {
                stripe.Release();
            }
        }

        internal static CryptoWithdrawalApprovalDecision Evaluate(
            ApprovalRequest approval,
            CryptoWithdrawalApprovalClaim claim,
            string approvalId)
        {
            if (!string.Equals(approval.PaymentType, PaymentType, StringComparison.Ordinal))
            {
                return CryptoWithdrawalApprovalDecision.Deny(
                    "APPROVAL_TYPE_MISMATCH",
                    $"Approval is for '{approval.PaymentType}', not a crypto withdrawal.",
                    approvalId);
            }

            if (approval.Status == ApprovalStatus.Executed)
            {
                return CryptoWithdrawalApprovalDecision.Deny(
                    "APPROVAL_ALREADY_CONSUMED", "This approval has already authorised a withdrawal.", approvalId);
            }

            if (approval.Status != ApprovalStatus.Approved)
            {
                return CryptoWithdrawalApprovalDecision.Deny(
                    "APPROVAL_NOT_GRANTED", $"Approval is '{approval.Status}', not 'Approved'.", approvalId);
            }

            if (approval.Amount != claim.Amount ||
                !string.Equals(NormalizeAsset(approval.Currency), NormalizeAsset(claim.Cryptocurrency), StringComparison.Ordinal) ||
                !string.Equals(approval.FromVaultId, claim.VaultId, StringComparison.Ordinal) ||
                !string.Equals(approval.ToAddress, claim.DestinationAddress, StringComparison.Ordinal))
            {
                return CryptoWithdrawalApprovalDecision.Deny(
                    "APPROVAL_MISMATCH",
                    "The approval does not match this withdrawal's vault, asset, amount or destination.",
                    approvalId);
            }

            var maker = approval.InitiatedBy?.Trim();
            if (string.IsNullOrEmpty(maker))
            {
                return CryptoWithdrawalApprovalDecision.Deny(
                    "APPROVAL_MAKER_UNKNOWN", "The approval does not record its maker.", approvalId);
            }

            var independentApprovals = approval.Votes
                .Where(v => v.Decision == VoteDecision.Approve &&
                            !string.IsNullOrWhiteSpace(v.VoterId) &&
                            !string.Equals(v.VoterId.Trim(), maker, StringComparison.OrdinalIgnoreCase))
                .Select(v => v.VoterId.Trim())
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .Count();
            var required = Math.Max(1, approval.RequiredApprovalCount);
            if (independentApprovals < required)
            {
                return CryptoWithdrawalApprovalDecision.Deny(
                    "APPROVAL_CHECKER_MISSING",
                    $"The approval has {independentApprovals} approving checker(s) independent of the maker; {required} required.",
                    approvalId);
            }

            return new CryptoWithdrawalApprovalDecision(true, "APPROVED", "Maker-checker approval verified.", approvalId, maker);
        }

        private async Task<CryptoWithdrawalApprovalDecision> DenyAsync(
            CryptoWithdrawalApprovalClaim claim,
            CryptoWithdrawalApprovalDecision decision,
            CancellationToken cancellationToken)
        {
            var timestamp = DateTime.UtcNow;
            _logger.LogWarning(
                "Crypto withdrawal {TransactionId} refused by maker-checker gate: {Code}",
                claim.TransactionId, decision.Code);

            await _auditTrail.LogAsync("CryptoWithdrawalApprovalDenied", new
            {
                transactionId = claim.TransactionId,
                approvalRequestId = decision.ApprovalRequestId,
                code = decision.Code,
                reason = decision.Reason,
                vaultId = LogSanitizer.MaskVaultId(claim.VaultId),
                asset = NormalizeAsset(claim.Cryptocurrency),
                amount = claim.Amount,
                destinationAddress = LogSanitizer.MaskAddress(claim.DestinationAddress),
                timestampUtc = timestamp
            });

            try
            {
                await _events.PublishAsync(ErrorTopic, new
                {
                    eventType = "crypto.withdrawal.approval.refused",
                    correlationId = claim.TransactionId,
                    causationId = decision.ApprovalRequestId ?? claim.TransactionId,
                    timestampUtc = timestamp,
                    source = "korenet-api.crypto-withdrawal-approval-gate",
                    severity = "HIGH",
                    error = new { code = decision.Code, message = decision.Reason, category = "payment" },
                    context = new
                    {
                        asset = NormalizeAsset(claim.Cryptocurrency),
                        vaultId = LogSanitizer.MaskVaultId(claim.VaultId)
                    },
                    fundsMoved = false
                }, cancellationToken);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                // The refusal stands regardless; a bus outage must not turn a denial into a send.
                _logger.LogError(ex, "Failed to publish crypto withdrawal refusal {TransactionId} to {Topic}",
                    claim.TransactionId, ErrorTopic);
            }

            return decision;
        }
    }
}
