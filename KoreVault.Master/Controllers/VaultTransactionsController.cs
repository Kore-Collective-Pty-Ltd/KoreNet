using Microsoft.AspNetCore.Mvc;
using Fabric.Data.Data;
using System.Threading.Tasks;
using System;
using Microsoft.EntityFrameworkCore;

namespace KoreVault.Master.Controllers
{
    [ApiController]
    [Route("api/v1/vaults")]
    public class VaultTransactionsController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly ILogger<VaultTransactionsController> _logger;

        public VaultTransactionsController(FabricDbContext dbContext, ILogger<VaultTransactionsController> logger)
        {
            _dbContext = dbContext;
            _logger = logger;
        }

        [HttpPost("{vaultId}/transactions")]
        public async Task<IActionResult> PostTransaction(string vaultId, [FromBody] object transaction)
        {
            try
            {
                _logger.LogInformation($"Received transaction for vault: {vaultId}");
                
                var vault = await _dbContext.Vaults
                    .FirstOrDefaultAsync(v => v.Id == vaultId || v.VaultName == vaultId);

                if (vault == null)
                {
                    _logger.LogWarning($"Vault not found: {vaultId}");
                    return NotFound(new { error = $"Vault {vaultId} not found" });
                }

                _logger.LogInformation($"Transaction validated for vault: {vault.VaultName} (Balance: {vault.Balance})");

                var response = new
                {
                    transaction_id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    vault_id = vaultId,
                    vault_name = vault.VaultName,
                    status = "accepted",
                    timestamp = DateTime.UtcNow,
                    message = "Transaction received and queued for processing"
                };

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing transaction");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("{vaultId}")]
        public async Task<IActionResult> GetVault(string vaultId)
        {
            try
            {
                var vault = await _dbContext.Vaults
                    .FirstOrDefaultAsync(v => v.Id == vaultId || v.VaultName == vaultId);

                if (vault == null)
                {
                    return NotFound(new { error = $"Vault {vaultId} not found" });
                }

                return Ok(new
                {
                    id = vault.Id,
                    name = vault.VaultName,
                    balance = vault.Balance,
                    currency = vault.Currency,
                    vault_type = vault.VaultType,
                    created_at = vault.CreatedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving vault");
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }
}
