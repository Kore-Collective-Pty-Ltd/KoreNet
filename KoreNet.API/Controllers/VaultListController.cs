using KoreNet.API.Handlers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Vault list and lookup endpoints.
    /// Provides GET /api/v1/vaults for listing all vaults with optional filtering,
    /// and GET /api/v1/vaults/{vaultId} for individual vault lookup.
    /// </summary>
    [ApiController]
    [Route("api/v1/vaults")]
    public class VaultListController : ControllerBase
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly ILogger<VaultListController> _logger;

        public VaultListController(IVaultHandler vaultHandler, ILogger<VaultListController> logger)
        {
            _vaultHandler = vaultHandler;
            _logger = logger;
        }

        /// <summary>
        /// List all vaults with optional filtering by currency, owner, or type.
        /// </summary>
        [HttpGet]
        [AllowAnonymous]
        [ProducesResponseType(typeof(VaultListResponse), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 500)]
        public async Task<IActionResult> ListVaults(
            [FromQuery] string? currency = null,
            [FromQuery] string? owner = null,
            [FromQuery] string? type = null,
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 100)
        {
            try
            {
                var allVaults = await _vaultHandler.GetAllVaultsAsync();

                if (!string.IsNullOrWhiteSpace(currency))
                    allVaults = allVaults.Where(v => string.Equals(v.Currency, currency, StringComparison.OrdinalIgnoreCase)).ToList();

                if (!string.IsNullOrWhiteSpace(owner))
                    allVaults = allVaults.Where(v => v.Owner != null && v.Owner.Contains(owner, StringComparison.OrdinalIgnoreCase)).ToList();

                if (!string.IsNullOrWhiteSpace(type))
                    allVaults = allVaults.Where(v => v.VaultName != null && v.VaultName.Contains(type, StringComparison.OrdinalIgnoreCase)).ToList();

                var totalCount = allVaults.Count;
                var paged = allVaults
                    .Skip((page - 1) * pageSize)
                    .Take(pageSize)
                    .ToList();

                return Ok(new VaultListResponse
                {
                    TotalCount = totalCount,
                    Page = page,
                    PageSize = pageSize,
                    Vaults = paged
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list vaults");
                return StatusCode(500, new { error = "Failed to retrieve vault list", detail = ex.Message });
            }
        }

        /// <summary>
        /// Get a specific vault by ID.
        /// </summary>
        [HttpGet("{vaultId}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(VaultSummary), 200)]
        [ProducesResponseType(typeof(ErrorResponse), 404)]
        [ProducesResponseType(typeof(ErrorResponse), 500)]
        public async Task<IActionResult> GetVault(string vaultId)
        {
            try
            {
                var allVaults = await _vaultHandler.GetAllVaultsAsync();
                var vault = allVaults.FirstOrDefault(v =>
                    string.Equals(v.VaultId, vaultId, StringComparison.OrdinalIgnoreCase));

                if (vault == null)
                    return NotFound(new { error = $"Vault {vaultId} not found" });

                return Ok(vault);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get vault {VaultId}", vaultId);
                return StatusCode(500, new { error = "Failed to retrieve vault", detail = ex.Message });
            }
        }
    }

    public class VaultListResponse
    {
        public int TotalCount { get; set; }
        public int Page { get; set; }
        public int PageSize { get; set; }
        public List<VaultSummary> Vaults { get; set; } = new();
    }
}
