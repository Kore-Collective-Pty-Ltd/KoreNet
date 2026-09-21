using KoreNet.API.Handlers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
public sealed class VaultBalanceController : ControllerBase
{
    private readonly IVaultHandler _vaultHandler;

    public VaultBalanceController(IVaultHandler vaultHandler)
    {
        _vaultHandler = vaultHandler;
    }

    [HttpGet("/api/v1/vaults/{vaultId}/balance")]
    [HttpGet("/api/v1/vault/{vaultId}/balance")]
    [HttpGet("/v1/vaults/{vaultId}/balance")]
    public async Task<IActionResult> GetVaultBalance(string vaultId)
    {
        try
        {
            var balance = await _vaultHandler.GetBalanceAsync(vaultId);
            return Ok(new
            {
                success = true,
                vaultId,
                balance,
                source = "fabric-vault",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }
        catch (KeyNotFoundException)
        {
            return NotFound(new
            {
                success = false,
                vaultId,
                status = "NOT_FOUND",
                timestampUtc = DateTimeOffset.UtcNow
            });
        }
    }
}