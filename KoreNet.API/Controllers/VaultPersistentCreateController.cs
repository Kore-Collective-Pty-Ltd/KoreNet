using KoreNet.API.Authorization;
using KoreNet.API.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

public partial class VaultController
{
    [HttpPost("create-persistent")]
    [Authorize(Policy = NostroAuthorization.AccessPolicy)]
    public async Task<IActionResult> CreatePersistentVault([FromBody] CreateVaultGenericRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.VaultName))
        {
            return BadRequest(new { error = "VaultName is required" });
        }

        if (!string.Equals(request.Currency, "ZAR", StringComparison.OrdinalIgnoreCase))
        {
            return BadRequest(new { error = "Only ZAR is supported by this operational workflow" });
        }

        if (!string.Equals(request.VaultType, "OPERATIONAL", StringComparison.OrdinalIgnoreCase))
        {
            return BadRequest(new { error = "VaultType must be OPERATIONAL" });
        }

        if (request.Capacity != 0)
        {
            return BadRequest(new { error = "Initial balance must be zero; fund the vault through an audited deposit" });
        }

        var ownerId = User.FindFirst("oid")?.Value
            ?? User.FindFirst("preferred_username")?.Value
            ?? User.Identity?.Name;
        if (string.IsNullOrWhiteSpace(ownerId))
        {
            return Unauthorized();
        }

        var result = await _vaultHandler.CreateVaultAsync(request, ownerId);
        return Ok(new
        {
            success = true,
            vaultId = result.VaultId,
            vaultName = request.VaultName,
            currency = "ZAR",
            vaultType = "OPERATIONAL",
            initialBalance = 0,
            alreadyExisted = result.AlreadyExisted
        });
    }
}