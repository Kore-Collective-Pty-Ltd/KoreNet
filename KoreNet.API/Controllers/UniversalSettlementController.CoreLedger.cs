using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.LedgerLayers.Interfaces;
using global::Common.Fabric.LedgerLayers.Models;
using Microsoft.AspNetCore.Mvc;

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
                    ["settlementRef"] = request.SettlementRef ?? string.Empty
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

            return Ok(new
            {
                success = true,
                trn = result.KoreId,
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
