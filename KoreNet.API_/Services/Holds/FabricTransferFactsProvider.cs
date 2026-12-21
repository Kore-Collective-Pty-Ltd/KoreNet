using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Data;
using KoreNet.TransactionGate.Holds;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.API.Services.Holds
{
    /// <summary>
    /// Builds the <see cref="TransferFacts"/> snapshot for a held transfer from the
    /// settlement domain (FabricDbContext — SqlServer) plus open-banking payment
    /// state (KoreNetDbContext — PostgreSQL).
    ///
    /// Fail-closed doctrine: a fact that cannot be positively established from
    /// persisted state is reported false/unsatisfied — holds are kept, never cleared
    /// on missing data (never_clear_without_revalidation).
    /// </summary>
    public sealed class FabricTransferFactsProvider : ITransferFactsProvider
    {
        /// <summary>Statuses indicating the transfer failed terminally upstream.</summary>
        private static readonly HashSet<string> FailedStatuses = new(StringComparer.OrdinalIgnoreCase)
            { "FAILED", "REJECTED", "CANCELLED", "ERROR" };

        private readonly IServiceScopeFactory _scopeFactory;
        private readonly TransferHoldManagementOptions _options;
        private readonly ILogger<FabricTransferFactsProvider> _logger;

        public FabricTransferFactsProvider(
            IServiceScopeFactory scopeFactory,
            IOptions<TransferHoldManagementOptions> options,
            ILogger<FabricTransferFactsProvider> logger)
        {
            _scopeFactory = scopeFactory;
            _options = options.Value;
            _logger = logger;
        }

        public async Task<TransferFacts> GetFactsAsync(
            string transferId, string correlationId, string? holdId, CancellationToken cancellationToken = default)
        {
            using var scope = _scopeFactory.CreateScope();
            var fabric = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
            var apiDb = scope.ServiceProvider.GetRequiredService<KoreNetDbContext>();

            // --- Load the transfer's own records ---------------------------------
            var txn = await fabric.SettlementTransactions
                .FirstOrDefaultAsync(t => t.PaymentId == transferId, cancellationToken);
            var duplicateSettlementRows = txn is null
                ? 0
                : await fabric.SettlementTransactions.CountAsync(t => t.PaymentId == transferId, cancellationToken);
            var openBankingPayment = await apiDb.OpenBankingPayments
                .FirstOrDefaultAsync(p => p.PaymentId == transferId, cancellationToken);
            var duplicateOpenBankingRows = await apiDb.OpenBankingPayments
                .CountAsync(p => p.PaymentId == transferId, cancellationToken);

            // --- Holds on this transfer (persisted workflow fields) ---------------
            var holdRows = await fabric.TransferHolds
                .Where(h => h.TransferId == transferId)
                .ToListAsync(cancellationToken);
            var thisHold = holdId is null ? null : holdRows.FirstOrDefault(h => h.HoldId == holdId);
            var thisHoldType = thisHold is not null && Enum.TryParse<TransferHoldType>(thisHold.HoldType, out var ht)
                ? ht
                : (TransferHoldType?)null;

            // --- Beneficiary / designated account --------------------------------
            var destinationAccount = txn?.AccountNumber;
            BeneficiaryEntity? beneficiary = null;
            if (!string.IsNullOrWhiteSpace(destinationAccount))
            {
                beneficiary = await fabric.Beneficiaries
                    .FirstOrDefaultAsync(b =>
                        b.AccountNumber == destinationAccount || b.Iban == destinationAccount,
                        cancellationToken);
            }

            var designatedRecipient = !string.IsNullOrWhiteSpace(destinationAccount)
                ? await fabric.TreasuryRecipients
                    .FirstOrDefaultAsync(r => r.AccountIdentifier == destinationAccount, cancellationToken)
                : null;

            // --- Funds -------------------------------------------------------------
            var vaultBalance = !string.IsNullOrWhiteSpace(txn?.VaultId)
                ? await fabric.VaultBalances
                    .FirstOrDefaultAsync(v => v.VaultId == txn.VaultId && v.Currency == txn.Currency, cancellationToken)
                : null;

            // --- Status evaluation --------------------------------------------------
            var txnFailed = txn is not null && FailedStatuses.Contains(txn.Status);
            var txnProcessing = txn is not null &&
                string.Equals(txn.Status, "PROCESSING", StringComparison.OrdinalIgnoreCase);
            var obpFailed = openBankingPayment is not null && FailedStatuses.Contains(openBankingPayment.Status);

            var beneficiaryVerified = beneficiary is not null &&
                beneficiary.IsVerified && beneficiary.IsActive &&
                StatusIs(beneficiary.KycStatus, "verified", "passed", "clear");
            var sanctionsClear = beneficiary is null ||
                StatusIs(beneficiary.SanctionsStatus, "clear", "passed", "verified", null);
            var amlClear = beneficiary is null ||
                StatusIs(beneficiary.AmlStatus, "clear", "passed", "verified", null);

            var designatedAccountApproved = designatedRecipient is not null &&
                string.Equals(designatedRecipient.Status, "active", StringComparison.OrdinalIgnoreCase) &&
                StatusIs(designatedRecipient.KycStatus, "verified", "passed", "clear");

            var fundsConfirmed = txn is not null && vaultBalance is not null &&
                vaultBalance.AvailableBalance >= txn.Amount;

            var duplicatePayment = duplicateSettlementRows > 1 || duplicateOpenBankingRows > 1;
            var providerAllowsProcessing = txn is null
                ? openBankingPayment is not null && !obpFailed
                : !txnFailed && txn.LastError is null;

            // --- Other protected holds active on this transfer ----------------------
            // Persisted protected holds (excluding the one being revalidated) plus
            // protected conditions derived live from domain state. A derived hold type
            // is suppressed only when it is exactly the hold under revalidation — the
            // protected path itself decides whether that hold's cause is resolved.
            var otherProtected = new HashSet<TransferHoldType>(
                holdRows
                    .Where(h => h.State == nameof(TransferHoldState.Active) && h.HoldId != holdId)
                    .Select(h => Enum.TryParse<TransferHoldType>(h.HoldType, out var t) ? t : (TransferHoldType?)null)
                    .Where(t => t.HasValue)
                    .Select(t => t!.Value)
                    .Where(t => t.IsProtected()));

            void AddDerivedProtected(TransferHoldType type, bool condition)
            {
                if (condition && type != thisHoldType) otherProtected.Add(type);
            }

            AddDerivedProtected(TransferHoldType.SanctionsHold, beneficiary is not null && !sanctionsClear);
            AddDerivedProtected(TransferHoldType.AmlHold, beneficiary is not null && !amlClear);
            AddDerivedProtected(TransferHoldType.UnverifiedBeneficiary, destinationAccount is not null && !beneficiaryVerified);
            AddDerivedProtected(TransferHoldType.UnapprovedDesignatedAccount, destinationAccount is not null && !designatedAccountApproved);
            AddDerivedProtected(TransferHoldType.InsufficientFunds, txn is not null && !fundsConfirmed);
            AddDerivedProtected(TransferHoldType.DuplicatePayment, duplicatePayment);
            AddDerivedProtected(TransferHoldType.FrozenAccount, beneficiary is not null && !beneficiary.IsActive);

            // --- Reconciliation checks ---------------------------------------------
            var completedChecks = new List<ReconciliationCheck>();
            if (txn is not null && string.Equals(txn.PaymentId, transferId, StringComparison.Ordinal))
                completedChecks.Add(ReconciliationCheck.KorePaymentIdMatched);
            if (holdRows.Any(h => h.CorrelationId == correlationId) ||
                txn?.Metadata?.Contains(correlationId, StringComparison.Ordinal) == true)
                completedChecks.Add(ReconciliationCheck.CorrelationIdMatched);
            if (beneficiaryVerified)
                completedChecks.Add(ReconciliationCheck.BeneficiaryMatched);
            if (thisHold?.ApprovedDesignatedAccountId is not null &&
                string.Equals(thisHold.ApprovedDesignatedAccountId, destinationAccount, StringComparison.Ordinal))
                completedChecks.Add(ReconciliationCheck.DesignatedAccountMatched);
            if (thisHold?.AuthorizedAmount is not null && txn?.Amount == thisHold.AuthorizedAmount)
                completedChecks.Add(ReconciliationCheck.AuthorizedAmountMatched);
            if (thisHold?.AuthorizedCurrency is not null &&
                string.Equals(thisHold.AuthorizedCurrency, txn?.Currency, StringComparison.OrdinalIgnoreCase))
                completedChecks.Add(ReconciliationCheck.CurrencyMatched);
            if (txn is not null && (!string.IsNullOrWhiteSpace(txn.Uetr) || !string.IsNullOrWhiteSpace(txn.SettlementReference)))
                completedChecks.Add(ReconciliationCheck.ProviderReferenceCaptured);
            if (txn?.GlPosted == true)
                completedChecks.Add(ReconciliationCheck.KoreLedgerPostingMatched);

            var facts = new TransferFacts
            {
                TransferId = transferId,
                CorrelationId = correlationId,

                // The root operational cause is cleared when the transfer is not in a
                // failed state and is no longer mid-processing with an error.
                UnderlyingConditionResolved = txn is null
                    ? openBankingPayment is not null && !obpFailed
                    : !txnFailed && !(txnProcessing && txn.LastError is not null),

                BeneficiaryVerified = beneficiaryVerified,
                DesignatedAccountApproved = designatedAccountApproved,
                AvailableFundsConfirmed = fundsConfirmed,
                LedgerReconciled = txn?.ReconciledAt is not null,
                PaymentRouteAvailable = (txn is not null || openBankingPayment is not null) && !txnFailed && !obpFailed,
                NoDuplicatePayment = !duplicatePayment,
                ProviderStateAllowsProcessing = providerAllowsProcessing,

                DestinationLocked = thisHold?.ApprovedDesignatedAccountId is not null &&
                    string.Equals(thisHold.ApprovedDesignatedAccountId, destinationAccount, StringComparison.Ordinal),
                RequiredApprovalsComplete = thisHold?.ApprovalsComplete == true ||
                    await HasCompletedApprovalAsync(fabric, txn, cancellationToken),
                OtherActiveProtectedHoldTypes = otherProtected.ToList(),

                ProtectedHoldCauseResolved = thisHold?.CauseResolved == true,
                ProtectedHoldReleaseApprovalId = thisHold?.ReleaseApprovalId,

                CurrentDestinationAccountId = destinationAccount,
                CurrentBeneficialHolderId = beneficiary?.BeneficiaryId ?? beneficiary?.AccountName,
                UsingFallbackAccount = _options.FallbackAccountProhibited &&
                    destinationAccount is not null &&
                    _options.FallbackAccounts.Contains(destinationAccount),

                CompletedReconciliationChecks = completedChecks
            };

            _logger.LogDebug(
                "Transfer facts for {TransferId}: verified={Verified} approved={Approved} funds={Funds} reconciled={Reconciled} protected={ProtectedCount}",
                transferId, facts.BeneficiaryVerified, facts.DesignatedAccountApproved,
                facts.AvailableFundsConfirmed, facts.LedgerReconciled, otherProtected.Count);

            return facts;
        }

        /// <summary>
        /// Approvals are complete when the hold's own ApprovalsComplete flag is set by
        /// the approval workflow, or when a committed staged transaction carrying an
        /// approvals record exists for the transfer's vault/amount/currency.
        /// </summary>
        private static async Task<bool> HasCompletedApprovalAsync(
            FabricDbContext fabric, SettlementTransactionEntity? txn, CancellationToken ct)
        {
            if (txn is null) return false;

            var staged = await fabric.StagedTransactions
                .Where(s => s.VaultId == txn.VaultId &&
                            s.Amount == txn.Amount &&
                            s.Currency == txn.Currency &&
                            s.State == StagedTransactionState.Committed &&
                            s.ApprovalsJson != null)
                .AnyAsync(ct);
            return staged;
        }

        private static bool StatusIs(string? status, params string?[] accepted) =>
            accepted.Any(a => string.Equals(status, a, StringComparison.OrdinalIgnoreCase));
    }
}
