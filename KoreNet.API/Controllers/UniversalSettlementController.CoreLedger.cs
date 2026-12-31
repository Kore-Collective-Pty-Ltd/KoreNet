using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.LedgerLayers.Interfaces;
using Fabric.Data.Gates;
using global::Common.Fabric.LedgerLayers.Models;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Core-ledger write surface. Owner instruction 2026-12-03: settlement writes must
    /// land in the core ledger, which creates the TRN and fans out — ULL broadcast with
    /// bank filter plus Service Bus publication (core-ledger-entries topic, consumed by
    /// universal-settlement as oracle and by per-bank subscribers). Before this endpoint
    /// existed nothing in production could reach PostToAllLayersAsync at all.
    /// </summary>
    public partial class UniversalSettlementController
    {
        public sealed class CoreLedgerPostRequest
        {
            public string TransactionId { get; set; } = string.Empty;
            public decimal Amount { get; set; }
            public string Currency { get; set; } = string.Empty;
            public string DebitAccountId { get; set; } = string.Empty;
            public string CreditAccountId { get; set; } = string.Empty;
            public string VaultId { get; set; } = string.Empty;
            public string DebtorBank { get; set; } = string.Empty;
            public string CreditorBank { get; set; } = string.Empty;
            public string Rail { get; set; } = string.Empty;
            public string SettlementRef { get; set; } = string.Empty;
            public string Description { get; set; } = string.Empty;
            public string RequestedBy { get; set; } = string.Empty;
            public string KoreId { get; set; } = string.Empty;
            public string DebtorBic { get; set; } = string.Empty;
            public string CreditorBic { get; set; } = string.Empty;
            public string BeneficiaryName { get; set; } = string.Empty;
            public string BeneficiaryAccount { get; set; } = string.Empty;
            public string RemittanceInfo { get; set; } = string.Empty;
            public string PurposeCode { get; set; } = string.Empty;
        }

        /// <summary>
        /// Write a settlement posting into the core ledger. Creates the TRN (KoreId),
        /// posts across SLT/DLT/BEL layers, and broadcasts the TRN envelope onto the
        /// core-ledger-entries Service Bus topic with bank-filter fields. Fail-closed:
        /// any layer failure returns non-success — callers must not treat the posting
        /// as written.
        /// </summary>
        [HttpPost("ledger/post")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(502)]
        public async Task<IActionResult> PostToCoreLedger(
            [FromBody] CoreLedgerPostRequest request,
            [FromServices] ILedgerLayerOrchestrator ledgerOrchestrator,
            [FromServices] global::Fabric.Data.Data.FabricDbContext fabricDb,
            CancellationToken ct = default)
        {
            if (request == null || request.Amount <= 0)
                return BadRequest(new { success = false, error = "amount must be greater than zero" });
            if (string.IsNullOrWhiteSpace(request.Currency))
                return BadRequest(new { success = false, error = "currency is required" });
            if (string.IsNullOrWhiteSpace(request.DebitAccountId) || string.IsNullOrWhiteSpace(request.CreditAccountId))
                return BadRequest(new { success = false, error = "debitAccountId and creditAccountId are required" });
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                request.TransactionId = $"TXN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var posting = new LedgerPostingRequest
            {
                TransactionId = request.TransactionId,
                KoreId = request.KoreId ?? string.Empty,
                DebitAccountId = request.DebitAccountId,
                CreditAccountId = request.CreditAccountId,
                VaultId = request.VaultId ?? string.Empty,
                Amount = request.Amount,
                Currency = request.Currency,
                Description = request.Description ?? string.Empty,
                RequestedBy = string.IsNullOrWhiteSpace(request.RequestedBy) ? "core-ledger-write-path" : request.RequestedBy,
                RequireAllLayers = true,
                Metadata =
                {
                    ["debtorBank"] = request.DebtorBank ?? string.Empty,
                    ["creditorBank"] = request.CreditorBank ?? string.Empty,
                    ["rail"] = request.Rail ?? string.Empty,
                    ["settlementRef"] = request.SettlementRef ?? string.Empty,
                    ["debtorBic"] = request.DebtorBic ?? string.Empty,
                    ["creditorBic"] = request.CreditorBic ?? string.Empty,
                    ["beneficiaryName"] = request.BeneficiaryName ?? string.Empty,
                    ["beneficiaryAccount"] = request.BeneficiaryAccount ?? string.Empty,
                    ["remittanceInfo"] = request.RemittanceInfo ?? string.Empty,
                    ["purposeCode"] = request.PurposeCode ?? string.Empty
                }
            };

            var result = await ledgerOrchestrator.PostToAllLayersAsync(posting, ct);
            if (!result.Success)
            {
                return StatusCode(Microsoft.AspNetCore.Http.StatusCodes.Status502BadGateway, new
                {
                    success = false,
                    error = "core ledger posting incomplete — one or more layers refused",
                    errors = result.Errors,
                    transactionId = request.TransactionId
                });
            }

            // Owner instruction 2026-12-03: every payment must also be registered in
            // universal-settlement's transfer store. Registered truthfully as PENDING —
            // nothing here claims dispatch; the oracle/proxy chain advances it. Idempotent
            // on the TRN so a retried write never double-registers.
            try
            {
                var transferId = result.KoreId;
                var sourceVaultId = string.IsNullOrWhiteSpace(request.VaultId)
                    ? request.DebitAccountId
                    : request.VaultId;
                var beneficiaryName = string.IsNullOrWhiteSpace(request.BeneficiaryName) ? null : request.BeneficiaryName.Trim();
                var beneficiaryAccount = string.IsNullOrWhiteSpace(request.BeneficiaryAccount) ? null : request.BeneficiaryAccount.Trim();

                if (!string.IsNullOrWhiteSpace(beneficiaryName) && !string.IsNullOrWhiteSpace(beneficiaryAccount))
                {
                    var recipient = await fabricDb.TreasuryRecipients
                        .FirstOrDefaultAsync(r => r.RecipientCode == request.CreditAccountId, ct);
                    if (recipient is null)
                    {
                        fabricDb.TreasuryRecipients.Add(new global::Fabric.Data.Data.Models.TreasuryRecipient
                        {
                            RecipientId = $"RCP-{Guid.NewGuid():N}",
                            RecipientCode = request.CreditAccountId,
                            RecipientType = "BANK_ACCOUNT",
                            Name = beneficiaryName,
                            ExternalReference = beneficiaryAccount,
                            Provider = string.IsNullOrWhiteSpace(request.CreditorBank) ? null : request.CreditorBank,
                            AccountIdentifier = beneficiaryAccount,
                            KycStatus = "pending",
                            Status = "active",
                            Metadata = System.Text.Json.JsonSerializer.Serialize(new
                            {
                                source = "core-ledger-write-path",
                                trn = transferId,
                                creditorBank = request.CreditorBank,
                                creditorBic = request.CreditorBic,
                                beneficiaryAccount,
                                beneficiaryName
                            }),
                            CreatedAt = DateTime.UtcNow,
                            CreatedBy = string.IsNullOrWhiteSpace(request.RequestedBy) ? "core-ledger-write-path" : request.RequestedBy
                        });
                    }
                    else
                    {
                        if (string.IsNullOrWhiteSpace(recipient.AccountIdentifier))
                            recipient.AccountIdentifier = beneficiaryAccount;
                        if (string.IsNullOrWhiteSpace(recipient.Name))
                            recipient.Name = beneficiaryName;
                        recipient.UpdatedAt = DateTime.UtcNow;
                    }
                }

                var existing = await fabricDb.TreasuryTransfers
                    .AsNoTracking()
                    .AnyAsync(t => t.TransferId == transferId, ct);
                if (!existing)
                {
                    await AutonomyLatch.RequireAutonomyAsync(fabricDb, "core_ledger_transfer_registration", ct);
                    fabricDb.TreasuryTransfers.Add(new global::Fabric.Data.Data.Models.TreasuryTransfer
                    {
                        TransferId = transferId,
                        FromVaultId = sourceVaultId,
                        ToRecipientCode = request.CreditAccountId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        TransferType = "CORE_LEDGER_POSTING",
                        Status = global::Fabric.Data.Data.Models.TransferStatus.Pending,
                        MovementStatus = "PENDING",
                        Provider = request.DebtorBank,
                        Method = request.Rail,
                        ProviderReference = request.SettlementRef,
                        DestinationDetails = System.Text.Json.JsonSerializer.Serialize(new
                        {
                            bic = request.CreditorBic,
                            bankBic = request.CreditorBic,
                            beneficiaryBic = request.CreditorBic,
                            creditorBank = request.CreditorBank,
                            beneficiaryName,
                            beneficiaryAccount,
                            remittanceInfo = request.RemittanceInfo,
                            purposeCode = request.PurposeCode
                        }),
                        InitiatedBy = string.IsNullOrWhiteSpace(request.RequestedBy) ? "core-ledger-write-path" : request.RequestedBy,
                        CreatedAt = DateTime.UtcNow,
                        Metadata = System.Text.Json.JsonSerializer.Serialize(new
                        {
                            koreId = result.KoreId,
                            trn = result.KoreId,
                            transactionId = request.TransactionId,
                            orchestrationId = result.OrchestrationId,
                            debtorBank = request.DebtorBank,
                            creditorBank = request.CreditorBank,
                            rail = request.Rail,
                            settlementRef = request.SettlementRef,
                            consolidatedHash = result.ConsolidatedHash,
                            source = "core-ledger-write-path"
                        })
                    });
                }
                await fabricDb.SaveChangesAsync(ct);
            }
            catch (Exception regEx)
            {
                // Registration failure must not unsay the ledger write — but it is never
                // silent: the response carries it so the caller knows the transfer store
                // does not hold this payment.
                return Ok(new
                {
                    success = true,
                    trn = result.KoreId,
                    transferRegistered = false,
                    transferRegistrationError = regEx.Message,
                    transactionId = request.TransactionId,
                    orchestrationId = result.OrchestrationId
                });
            }

            return Ok(new
            {
                success = true,
                trn = result.KoreId,
                transferRegistered = true,
                koreId = result.KoreId,
                transactionId = request.TransactionId,
                orchestrationId = result.OrchestrationId,
                consolidatedHash = result.ConsolidatedHash,
                lickSignature = result.LickSignature,
                reconciled = result.IsFullyReconciled,
                broadcastTopic = global::Common.Fabric.LedgerLayers.Orchestrator.LedgerLayerOrchestrator.CoreLedgerEntriesTopic,
                postedAt = result.CompletedAt
            });
        }
    }
}
