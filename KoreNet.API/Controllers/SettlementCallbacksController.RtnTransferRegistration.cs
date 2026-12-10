using System;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
using KoreNet.API.Models;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// RTN transfer registration — lets bank-agent / member nodes register a
    /// bank-rail crossing before emitting terminal evidence, so the evidence
    /// endpoint can correlate instead of failing closed on an unknown
    /// transfer. Fail-closed: registration never mutates an existing transfer
    /// and never fabricates one — it only inserts on a stable instructionId.
    /// </summary>
    public partial class SettlementCallbacksController
    {
        /// <summary>
        /// Registers (idempotently) a bank-rail transfer keyed on
        /// instructionId. AgentApiKey/Bearer auth via the controller scheme.
        /// </summary>
        [HttpPost("rtn/transfers")]
        public async Task<IActionResult> RegisterRtnTransfer(
            [FromBody] RtnTransferRegistrationRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request?.InstructionId))
                return BadRequest(new { error = "instructionId is required" });
            if (request.Amount is null or <= 0 || request.Amount > 9999999999999999.99m
                || decimal.Round(request.Amount.Value, 2) != request.Amount.Value)
                return BadRequest(new { error = "A positive amount with at most 2 decimals is required" });
            if (request.Currency is null || request.Currency.Length != 3
                || request.Currency.Any(c => c < 'A' || c > 'Z'))
                return BadRequest(new { error = "An ISO 3-letter uppercase currency is required" });

            var instructionId = request.InstructionId.Trim();
            var initiatedBy = User.Identity?.Name ?? "bank-agent";
            var bankCode = string.IsNullOrWhiteSpace(request.BankCode)
                ? null : request.BankCode.Trim();
            var counterparty = string.IsNullOrWhiteSpace(request.CounterpartyBankCode)
                ? null : request.CounterpartyBankCode.Trim();

            var transfer = new TreasuryTransfer
            {
                TransferId = instructionId,
                Uetr = string.IsNullOrWhiteSpace(request.Uetr) ? null : request.Uetr.Trim(),
                Amount = request.Amount!.Value,
                Currency = request.Currency!,
                TransferType = "RTN_BANK_CROSSING",
                MovementStatus = "DISPATCHED",
                Provider = bankCode,
                Method = "RTN",
                FromVaultId = $"RTN:{bankCode ?? "UNKNOWN"}",
                ToRecipientCode = counterparty ?? "UNSPECIFIED",
                DestinationDetails = JsonSerializer.Serialize(new
                {
                    nodeId = request.NodeId,
                    bankId = request.BankId,
                    counterpartyBankCode = counterparty,
                    endToEndId = request.EndToEndId,
                }),
                Metadata = JsonSerializer.Serialize(new
                {
                    koreId = request.KoreId,
                    correlationId = request.CorrelationId,
                    observedAt = request.ObservedAt,
                    source = "rtn-registration",
                }),
                ProviderReference = string.IsNullOrWhiteSpace(request.ProviderReference)
                    ? null : request.ProviderReference.Trim(),
                InitiatedBy = initiatedBy,
                MovementStatus = "DISPATCHED",
            };

            try
            {
                var registered = await _treasuryTransferService
                    .RegisterRtnTransferAsync(transfer, ct);
                await _auditTrail.LogAsync("SettlementCallback_RtnTransferRegistered", new
                {
                    transferId = registered.TransferId,
                    uetr = registered.Uetr,
                    bankCode,
                    nodeId = request.NodeId,
                    correlationId = request.CorrelationId,
                });
                return Ok(new
                {
                    registered = true,
                    transferId = registered.TransferId,
                    uetr = registered.Uetr,
                    movementStatus = registered.MovementStatus,
                    correlationId = request.CorrelationId,
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RTN transfer registration failed for {InstructionId}", instructionId);
                return StatusCode(500, new { error = "Transfer registration failed" });
            }
        }
    }
}
