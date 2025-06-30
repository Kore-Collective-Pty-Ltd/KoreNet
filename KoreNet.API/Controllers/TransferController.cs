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
        public async Task<IActionResult> CryptoTransfer([FromBody] CryptoTransferRequest request)
        {
            try
            {
                var result = await _transferHandler.ProcessCryptoTransferAsync(
                    request.FromVaultId,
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
    }

    public class VaultTransferRequest
    {
        public Guid FromVaultId { get; set; }
        public Guid ToVaultId { get; set; }
        public double Amount { get; set; }
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class CryptoTransferRequest
    {
        public Guid FromVaultId { get; set; }
        public string ToAddress { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string[] Signers { get; set; } = Array.Empty<string>();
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
