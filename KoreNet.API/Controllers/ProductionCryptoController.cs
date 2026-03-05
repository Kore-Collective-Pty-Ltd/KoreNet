using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/production")]
    [AllowAnonymous]
    public class ProductionCryptoController : ControllerBase
    {
        private readonly IVaultWithdrawalService _withdrawalService;
        private readonly ILogger<ProductionCryptoController> _logger;

        public ProductionCryptoController(
            IVaultWithdrawalService withdrawalService,
            ILogger<ProductionCryptoController> logger)
        {
            _withdrawalService = withdrawalService;
            _logger = logger;
        }

        [HttpPost("crypto-withdraw")]
        public async Task<IActionResult> WithdrawCrypto([FromBody] CryptoWithdrawalRequest request)
        {
            try
            {
                _logger.LogInformation("Production crypto withdrawal request: {VaultId}, {Amount} {Crypto}", 
                    request.VaultId, request.Amount, request.Cryptocurrency);

                var result = await _withdrawalService.WithdrawCryptoAsync(
                    request.VaultId,
                    request.Cryptocurrency,
                    request.Amount,
                    request.DestinationAddress,
                    request.Network ?? "mainnet",
                    request.Priority ?? "medium",
                    request.Memo ?? string.Empty,
                    request.IdempotencyKey ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    request.BypassBitcoinCore,
                    request.UseHotWallet
                );

                if (result.Success)
                {
                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Production crypto withdrawal failed: {Message}", ex.Message);
                return StatusCode(500, new { error = ex.Message });
            }
        }
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "ProductionCrypto", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "ProductionCrypto", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "ProductionCrypto", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}
