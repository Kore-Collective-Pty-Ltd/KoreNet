using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreBridge.Module.Services;
using Common.Fabric.Services;
using System;
using System.Threading.Tasks;

namespace KoreBridge.Module.Controllers
{
    [ApiController]
    [Route("api/bridge/btc-fiat")]
    [Authorize]
    public class BitcoinFiatBridgeController : ControllerBase
    {
        private readonly IBitcoinFiatBridgeRelayService _bridgeRelay;
        private readonly IIso20022MessageMapper _iso20022Mapper;
        private readonly IUtxoAccountReconciliationService _utxoReconciliation;
        private readonly IDualLayerValidatorService _dualValidator;
        private readonly IUnifiedAuditTrailService _unifiedAudit;

        public BitcoinFiatBridgeController(
            IBitcoinFiatBridgeRelayService bridgeRelay,
            IIso20022MessageMapper iso20022Mapper,
            IUtxoAccountReconciliationService utxoReconciliation,
            IDualLayerValidatorService dualValidator,
            IUnifiedAuditTrailService unifiedAudit)
        {
            _bridgeRelay = bridgeRelay;
            _iso20022Mapper = iso20022Mapper;
            _utxoReconciliation = utxoReconciliation;
            _dualValidator = dualValidator;
            _unifiedAudit = unifiedAudit;
        }

        [HttpPost("transfer")]
        public async Task<IActionResult> InitiateBridgeTransfer([FromBody] BitcoinFiatBridgeTransferRequest request)
        {
            try
            {
                var result = await _bridgeRelay.InitiateBridgeTransferAsync(request);
                
                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        transferId = result.TransferId,
                        uetr = result.Uetr,
                        iso20022MessageId = result.Iso20022MessageId,
                        message = result.Message,
                        processingTimeMs = result.ProcessingTimeMs
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        message = result.Message
                    });
                }
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }

        [HttpGet("transfer/{transferId}/status")]
        public async Task<IActionResult> GetTransferStatus(string transferId)
        {
            try
            {
                var status = await _bridgeRelay.GetTransferStatusAsync(transferId);
                
                if (status == null)
                {
                    return NotFound(new
                    {
                        success = false,
                        message = "Transfer not found"
                    });
                }

                return Ok(new
                {
                    success = true,
                    transferId = status.TransferId,
                    bitcoinTxId = status.BitcoinTxId,
                    uetr = status.Uetr,
                    swiftReference = status.SwiftReference,
                    amount = status.Amount,
                    currency = status.Currency,
                    direction = status.Direction,
                    status = status.Status.ToString(),
                    bitcoinConfirmations = status.BitcoinConfirmations,
                    swiftAcknowledged = status.SwiftAcknowledged,
                    createdAt = status.CreatedAt,
                    lastUpdated = status.LastUpdated,
                    completedAt = status.CompletedAt,
                    errorMessage = status.ErrorMessage
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }

        [HttpGet("transfers/pending")]
        public async Task<IActionResult> GetPendingTransfers()
        {
            try
            {
                var transfers = await _bridgeRelay.GetPendingTransfersAsync();
                
                return Ok(new
                {
                    success = true,
                    count = transfers.Count,
                    transfers = transfers
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }

        [HttpPost("iso20022/generate")]
        public async Task<IActionResult> GenerateIso20022Message([FromBody] BitcoinFiatBridgeRequest request)
        {
            try
            {
                var iso20022Message = await _iso20022Mapper.MapBitcoinToIso20022Async(request);
                var xml = await _iso20022Mapper.GeneratePacs008XmlAsync(iso20022Message);
                
                return Ok(new
                {
                    success = true,
                    messageId = iso20022Message.MessageId,
                    uetr = iso20022Message.Uetr,
                    endToEndId = iso20022Message.EndToEndId,
                    xml = xml
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }

        [HttpPost("validate/dual-layer")]
        public async Task<IActionResult> ValidateDualLayer([FromBody] DualValidationRequest request)
        {
            try
            {
                var result = await _dualValidator.ValidateBothLayersAsync(request);
                
                return Ok(new
                {
                    success = result.IsValid,
                    validationId = result.ValidationId,
                    state = result.State.ToString(),
                    bitcoinValid = result.BitcoinResult?.IsValid ?? false,
                    bitcoinConfirmations = result.BitcoinResult?.Confirmations ?? 0,
                    swiftValid = result.SwiftResult?.IsValid ?? false,
                    swiftStatus = result.SwiftResult?.Status ?? string.Empty,
                    sharedLedgerEntryId = result.SharedLedgerEntry?.LedgerEntryId ?? string.Empty,
                    message = result.Message,
                    processingTimeMs = result.ProcessingTimeMs
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }

        [HttpPost("reconcile/utxo-to-account")]
        public async Task<IActionResult> ReconcileUtxoToAccount([FromBody] UtxoReconciliationRequest request)
        {
            try
            {
                var result = await _utxoReconciliation.ReconcileUtxoToAccountAsync(request);
                
                return Ok(new
                {
                    success = result.Success,
                    reconciliationId = result.ReconciliationId,
                    status = result.Status.ToString(),
                    message = result.Message,
                    utxoSpent = result.UtxoState?.IsSpent ?? false,
                    accountBalance = result.AccountState?.Balance ?? 0,
                    processingTimeMs = result.ProcessingTimeMs
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }

        [HttpPost("audit/create")]
        public async Task<IActionResult> CreateAuditEntry([FromBody] UnifiedAuditRequest request)
        {
            try
            {
                var entry = await _unifiedAudit.CreateAuditEntryAsync(request);
                
                return Ok(new
                {
                    success = true,
                    auditId = entry.AuditId,
                    unifiedHash = entry.UnifiedHash,
                    chainHash = entry.ChainHash,
                    timestamp = entry.Timestamp
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }

        [HttpGet("audit/txid/{txid}")]
        public async Task<IActionResult> GetAuditByTxid(string txid)
        {
            try
            {
                var entry = await _unifiedAudit.GetAuditEntryByTxidAsync(txid);
                
                if (entry == null)
                {
                    return NotFound(new
                    {
                        success = false,
                        message = "Audit entry not found"
                    });
                }

                return Ok(new
                {
                    success = true,
                    entry = entry
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }

        [HttpGet("audit/uetr/{uetr}")]
        public async Task<IActionResult> GetAuditByUetr(string uetr)
        {
            try
            {
                var entry = await _unifiedAudit.GetAuditEntryByUetrAsync(uetr);
                
                if (entry == null)
                {
                    return NotFound(new
                    {
                        success = false,
                        message = "Audit entry not found"
                    });
                }

                return Ok(new
                {
                    success = true,
                    entry = entry
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }

        [HttpPost("audit/verify-chain")]
        public async Task<IActionResult> VerifyAuditChain()
        {
            try
            {
                var result = await _unifiedAudit.VerifyAuditChainAsync();
                
                return Ok(new
                {
                    success = result.IsValid,
                    totalEntries = result.TotalEntries,
                    validEntries = result.ValidEntries,
                    invalidEntries = result.InvalidEntries,
                    processingTimeMs = result.ProcessingTimeMs
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new
                {
                    success = false,
                    message = $"Internal server error: {ex.Message}"
                });
            }
        }
    }
}
