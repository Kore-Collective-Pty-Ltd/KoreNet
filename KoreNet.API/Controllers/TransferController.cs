using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class TransferController : ControllerBase
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly ITransferHandler _transferHandler;

        public TransferController(IVaultHandler vaultHandler, ITransferHandler transferHandler)
        {
            _vaultHandler = vaultHandler;
            _transferHandler = transferHandler;
        }

        [HttpPost("vault-to-vault")]
        public async Task<IActionResult> VaultToVaultTransfer([FromBody] VaultTransferRequest request)
        {
            try
            {
                var result = await _transferHandler.ProcessVaultTransferAsync(
                    request.FromVaultId, 
                    request.ToVaultId, 
                    request.Amount, 
                    request.Signers);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("crypto-transfer")]
        public async Task<IActionResult> ProcessCryptoTransfer([FromBody] CryptoTransferRequestWrapper requestWrapper)
        {
            try
            {
                var result = await _transferHandler.ProcessCryptoTransferAsync(requestWrapper.Request);
                
                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        transferId = result.TransferId,
                        blockchainTxId = result.BlockchainTxId,
                        message = result.Message
                    });
                }
                
                return BadRequest(new { success = false, error = result.Error });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("crypto-transfer-legacy")]
        public async Task<IActionResult> CryptoTransfer([FromBody] CryptoTransferRequest request)
        {
            try
            {
                var result = await _transferHandler.ProcessCryptoTransferAsync(
                    Guid.Parse(request.FromVaultId.ToString()),
                    request.ToAddress,
                    request.Amount,
                    request.Currency,
                    request.Signers);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("fiat-conversion")]
        public async Task<IActionResult> FiatConversion([FromBody] FiatConversionRequest request)
        {
            try
            {
                var result = await _transferHandler.ProcessFiatConversionAsync(
                    request.VaultId,
                    request.Amount,
                    request.FromCurrency,
                    request.ToCurrency,
                    request.Signers);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("lick-extraction")]
        public async Task<IActionResult> LickExtraction([FromBody] LickExtractionRequest request)
        {
            try
            {
                var result = await _transferHandler.ProcessLickExtractionAsync(
                    request.VaultId,
                    request.Amount,
                    request.ExtractionType,
                    request.Signers);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpGet("status/{transferId}")]
        public async Task<IActionResult> GetTransferStatus(string transferId)
        {
            try
            {
                var status = await _transferHandler.GetTransferStatusAsync(transferId);
                return Ok(status);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpGet("test-auth")]
        public async Task<IActionResult> TestAuth()
        {
            return Ok(new { 
                message = "JWT authentication working", 
                user = User.Identity?.Name ?? "anonymous",
                timestamp = DateTime.UtcNow,
                claims = User.Claims.Select(c => new { c.Type, c.Value }).ToArray()
            });
        }

        [HttpPost("test-vault-transfer")]
        [AllowAnonymous]
        public async Task<IActionResult> TestVaultTransfer([FromBody] VaultTransferRequest request)
        {
            try
            {
                var result = await _transferHandler.ProcessVaultTransferAsync(
                    request.FromVaultId, 
                    request.ToVaultId, 
                    request.Amount, 
                    request.Signers);
                return Ok(new { 
                    success = true, 
                    result = result,
                    message = "Test endpoint - authentication bypassed for debugging",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message, timestamp = DateTime.UtcNow });
            }
        }

        [HttpPost("initiate-with-approval")]
        public async Task<IActionResult> InitiateTransferWithApproval([FromBody] KoreNet.API.Models.PaymentInitiationRequest request)
        {
            try
            {
                var userId = User.FindFirst("sub")?.Value;
                if (string.IsNullOrEmpty(userId))
                    return Unauthorized();

                var approvalService = HttpContext.RequestServices.GetService<KoreNet.API.Services.IApprovalWorkflowService>();
                if (approvalService == null)
                    return StatusCode(500, new { success = false, error = "Approval service not available" });

                var approvalRequest = await approvalService.InitiatePaymentApprovalAsync(request, userId);

                return Ok(new
                {
                    success = true,
                    approvalRequestId = approvalRequest.RequestId,
                    paymentId = approvalRequest.PaymentId,
                    status = approvalRequest.Status.ToString(),
                    requiredApprovers = approvalRequest.RequiredApprovers,
                    requiredApprovalCount = approvalRequest.RequiredApprovalCount,
                    expiresAt = approvalRequest.ExpiresAt,
                    message = "Transfer approval request initiated. Approvers have been notified."
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }
    }

    public class VaultTransferRequest
    {
        public Guid FromVaultId { get; set; }
        public Guid ToVaultId { get; set; }
        public double Amount { get; set; }
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class CryptoTransferRequestWrapper
    {
        public KoreNet.API.Handlers.CryptoTransferRequest Request { get; set; } = new();
    }

    public class FiatConversionRequest
    {
        public Guid VaultId { get; set; }
        public double Amount { get; set; }
        public string FromCurrency { get; set; } = string.Empty;
        public string ToCurrency { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class LickExtractionRequest
    {
        public Guid VaultId { get; set; }
        public double Amount { get; set; }
        public string ExtractionType { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
    }
}
