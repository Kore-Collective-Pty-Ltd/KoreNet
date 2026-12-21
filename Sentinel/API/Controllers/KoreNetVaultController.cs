using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class KoreNetVaultController : ControllerBase
{
    private readonly ILogger<KoreNetVaultController> _logger;
    private readonly IVaultManagementService _vaultService;
    private readonly IAuditLogService _auditLogService;

    public KoreNetVaultController(
        ILogger<KoreNetVaultController> logger,
        IVaultManagementService vaultService,
        IAuditLogService auditLogService)
    {
        _logger = logger;
        _vaultService = vaultService;
        _auditLogService = auditLogService;
    }

    /// <summary>
    /// Get User Vaults.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("user-vaults")]
    public async Task<IActionResult> GetUserVaults()
    {
        try
        {
            var userId = User.Identity?.Name ?? "unknown";
            var userVaults = new[]
            {
                new { Id = "VAULT-001-PERSONAL", Name = "Personal Treasury", Balance = 2500000.00m, Currency = "USD", Status = "active", Owner = userId },
                new { Id = "VAULT-002-BUSINESS", Name = "Business Operations", Balance = 5750000.00m, Currency = "USD", Status = "active", Owner = userId },
                new { Id = "VAULT-003-INVESTMENT", Name = "Investment Portfolio", Balance = 12300000.00m, Currency = "USD", Status = "active", Owner = userId }
            };

            return Ok(userVaults);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving user vaults");
            return StatusCode(500, new { error = "Failed to retrieve user vaults" });
        }
    }

    /// <summary>
    /// Create Vault.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("create-vault")]
    public async Task<IActionResult> CreateVault([FromBody] CreateVaultRequest request)
    {
        try
        {
            var userId = User.Identity?.Name ?? "unknown";
            var newVault = new
            {
                Id = $"VAULT-{DateTime.UtcNow.Ticks}",
                Name = request.Name,
                VaultType = request.VaultType,
                Currency = request.Currency,
                Balance = 0.00m,
                Status = "active",
                Owner = userId,
                CreatedAt = DateTime.UtcNow,
                SecurityLevel = request.SecurityLevel,
                MultiSignatureRequired = request.MultiSignatureRequired
            };

            await _auditLogService.LogAsync("VAULT_CREATED", $"Vault {request.Name} created by {userId}", userId);

            return Ok(newVault);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating vault");
            return StatusCode(500, new { error = "Failed to create vault" });
        }
    }

    /// <summary>
    /// Get All Vaults.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("admin-vaults")]
    [Authorize(Roles = "Administrator,SuperAdmin")]
    public async Task<IActionResult> GetAllVaults()
    {
        try
        {
            var allVaults = new[]
            {
                new { Id = "VAULT-001-TREASURY", Name = "Corporate Treasury", Balance = 50000000.00m, Currency = "USD", Status = "active", Owner = "treasury.manager" },
                new { Id = "VAULT-002-OPERATIONS", Name = "Operations Fund", Balance = 25000000.00m, Currency = "USD", Status = "active", Owner = "operations.manager" },
                new { Id = "VAULT-003-RESERVES", Name = "Emergency Reserves", Balance = 100000000.00m, Currency = "USD", Status = "active", Owner = "risk.manager" },
                new { Id = "VAULT-004-INSTITUTIONAL", Name = "Institutional Banking", Balance = 500000000.00m, Currency = "USD", Status = "active", Owner = "institutional.manager" }
            };

            return Ok(allVaults);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving all vaults");
            return StatusCode(500, new { error = "Failed to retrieve all vaults" });
        }
    }

    /// <summary>
    /// Create Institutional Vault.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("institutional-vault")]
    [Authorize(Roles = "Administrator,SuperAdmin")]
    public async Task<IActionResult> CreateInstitutionalVault([FromBody] CreateInstitutionalVaultRequest request)
    {
        try
        {
            var userId = User.Identity?.Name ?? "unknown";
            var institutionalVault = new
            {
                Id = $"INST-VAULT-{DateTime.UtcNow.Ticks}",
                Name = request.InstitutionName,
                VaultType = "institutional",
                Currency = request.Currency,
                Balance = 0.00m,
                Status = "pending_approval",
                Owner = request.InstitutionManager,
                CreatedAt = DateTime.UtcNow,
                SecurityLevel = "maximum",
                MultiSignatureRequired = true,
                InstitutionType = request.InstitutionType,
                RegulatoryCompliance = request.RegulatoryCompliance,
                CreatedBy = userId
            };

            await _auditLogService.LogAsync("INSTITUTIONAL_VAULT_CREATED", $"Institutional vault for {request.InstitutionName} created by {userId}", userId);

            return Ok(institutionalVault);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating institutional vault");
            return StatusCode(500, new { error = "Failed to create institutional vault" });
        }
    }

    public class CreateVaultRequest
    {
        public string Name { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public string SecurityLevel { get; set; } = "standard";
        public bool MultiSignatureRequired { get; set; } = false;
    }

    public class CreateInstitutionalVaultRequest
    {
        public string InstitutionName { get; set; } = string.Empty;
        public string InstitutionType { get; set; } = string.Empty;
        public string InstitutionManager { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public string[] RegulatoryCompliance { get; set; } = Array.Empty<string>();
    }
}
