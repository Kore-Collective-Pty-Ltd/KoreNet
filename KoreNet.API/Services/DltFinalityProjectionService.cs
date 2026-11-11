using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.API.Messaging;
using PaymentFinality.Module.Models;
using PaymentFinality.Module.Entities;
using PaymentFinality.Module.Services;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Shared projection of confirmed on-chain transfers into the unified
    /// PaymentFinality boundary. Every DLT value-mover (controller or
    /// service) calls this after obtaining a confirmed txHash so bank and
    /// DLT transfers share the same final-settlement surface.
    ///
    /// Contract:
    /// - koreId is deterministic (DLT-{NET}-{txhash16}) → replays are no-ops.
    /// - Wallet endpoints live in Metadata only — never ISO 20022 creditor fields.
    /// - Destination txHash is required evidence; source-chain finality alone
    ///   never counts.
    /// - Fail-visible: a projection failure publishes
    ///   FINALITY_BOUNDARY_SYNC_FAILED (CRITICAL) to korenet-payment-errors
    ///   and never blocks the confirmed transfer.
    /// </summary>
    public interface IDltFinalityProjectionService
    {
        Task ProjectAsync(
            string network,
            string asset,
            decimal amount,
            string destination,
            string txHash,
            string transactionId,
            string source);
    }

    public class DltFinalityProjectionService : IDltFinalityProjectionService
    {
        private readonly IPaymentFinalityService _paymentFinality;
        private readonly IEventPublisher _eventPublisher;
        private readonly ILogger<DltFinalityProjectionService> _logger;

        public DltFinalityProjectionService(
            IPaymentFinalityService paymentFinality,
            IEventPublisher eventPublisher,
            ILogger<DltFinalityProjectionService> logger)
        {
            _paymentFinality = paymentFinality;
            _eventPublisher = eventPublisher;
            _logger = logger;
        }

        public async Task ProjectAsync(
            string network,
            string asset,
            decimal amount,
            string destination,
            string txHash,
            string transactionId,
            string source)
        {
            var suffix = txHash.StartsWith("0x", StringComparison.OrdinalIgnoreCase)
                ? txHash.Substring(2)
                : txHash;
            var koreId = $"DLT-{network.ToUpperInvariant()}-{suffix.Substring(0, Math.Min(16, suffix.Length)).ToUpperInvariant()}";

            try
            {
                var existing = await _paymentFinality.GetFinalityStatusAsync(koreId);
                var state = existing?.CurrentState;

                if (state == null)
                {
                    await _paymentFinality.InitiatePaymentAsync(new InitiatePaymentRequest
                    {
                        KoreId = koreId,
                        Rail = PaymentRails.CRYPTO,
                        Amount = amount,
                        Currency = asset,
                        SenderInstitution = "KORENET",
                        ReceiverInstitution = $"DLT_{network.ToUpperInvariant()}",
                        CreatedBy = source,
                        Metadata = new Dictionary<string, object>
                        {
                            ["transferId"] = transactionId ?? string.Empty,
                            ["settlementModel"] = "DLT_DIRECT",
                            ["network"] = network,
                            ["txHash"] = txHash,
                            ["walletEndpoint"] = destination ?? string.Empty,
                        },
                    });
                    state = PaymentFinalityStates.INITIATED;
                }

                if (state == PaymentFinalityStates.INITIATED)
                {
                    await _paymentFinality.RecordInstructionAcceptedAsync(koreId, new InstructionAcceptedEvent
                    {
                        ProcessorReference = transactionId ?? txHash,
                        ProcessorName = source,
                        Evidence = new Dictionary<string, object>
                        {
                            ["network"] = network,
                            ["txHash"] = txHash,
                        },
                    });
                    state = PaymentFinalityStates.INSTRUCTION_ACCEPTED;
                }

                if (state == PaymentFinalityStates.INSTRUCTION_ACCEPTED)
                {
                    await _paymentFinality.RecordInterbankSettlementAsync(koreId, new InterbankSettlementEvent
                    {
                        SettlementReference = txHash,
                        SettlementSystem = $"DLT_{network.ToUpperInvariant()}",
                        ArtifactType = "DLT_TX",
                        SettlementAmount = amount,
                        SettlementCurrency = asset,
                        Evidence = new Dictionary<string, object>
                        {
                            ["network"] = network,
                            ["txHash"] = txHash,
                            ["destinationTxHash"] = txHash,
                            ["walletEndpoint"] = destination ?? string.Empty,
                        },
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "FINALITY_BOUNDARY_SYNC_FAILED for {KoreId} (txHash={TxHash}) — transfer confirmed on-chain but could not be projected into PaymentFinality",
                    koreId, txHash);
                try
                {
                    await _eventPublisher.PublishAsync("korenet-payment-errors", new
                    {
                        code = "FINALITY_BOUNDARY_SYNC_FAILED",
                        category = "settlement",
                        severity = "CRITICAL",
                        source,
                        correlationId = koreId,
                        message = $"DLT transfer {koreId} confirmed on-chain ({txHash}) but could not be projected into the PaymentFinality boundary: {ex.Message}",
                        context = new { koreId, txHash, network, transactionId },
                    });
                }
                catch (Exception pubEx)
                {
                    _logger.LogError(pubEx, "Error-event publication itself failed for {KoreId}", koreId);
                }
            }
        }
    }
}
