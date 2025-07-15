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
    public class VaultController : ControllerBase
    {
        private readonly IVaultHandler _vaultHandler;

        public VaultController(IVaultHandler vaultHandler)
        {
            _vaultHandler = vaultHandler;
        }

        [HttpGet("{vaultId}/balance")]
        public async Task<IActionResult> GetBalance(Guid vaultId)
        {
            try
            {
                var balance = await _vaultHandler.GetBalanceAsync(vaultId);
                return Ok(new { vaultId, balance });
            }
            catch (KeyNotFoundException)
            {
                return NotFound();
            }
        }

        [HttpPost("{vaultId}/update")]
        public async Task<IActionResult> UpdateBalance(Guid vaultId, [FromBody] UpdateBalanceRequest request)
        {
            try
            {
                await _vaultHandler.UpdateBalanceAsync(vaultId, request.Delta);
                return Ok(new { success = true });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("paylockx")]
        public async Task<IActionResult> CreatePayLockXVault([FromBody] CreatePayLockXVaultRequest request)
        {
            try
            {
                var vaultId = await _vaultHandler.CreatePayLockXVaultAsync(request.OwnerId, request.InitialBalance);
                return Ok(new { vaultId });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("{vaultId}/validate-multisig")]
        public async Task<IActionResult> ValidateMultiSignature(Guid vaultId, [FromBody] ValidateMultiSigRequest request)
        {
            try
            {
                var isValid = await _vaultHandler.ValidateMultiSignatureAsync(vaultId, request.Signers, request.Threshold);
                return Ok(new { isValid });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpGet("all-by-type")]
        public async Task<IActionResult> GetAllVaultsByType([FromQuery] string ownerId)
        {
            try
            {
                var vaultGroups = await _vaultHandler.GetAllVaultsByTypeAsync(ownerId);
                return Ok(new { success = true, vaultGroups });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }
    }

    public class UpdateBalanceRequest
    {
        public double Delta { get; set; }
    }

    public class CreatePayLockXVaultRequest
    {
        public string OwnerId { get; set; } = string.Empty;
        public double InitialBalance { get; set; }
    }

    public class ValidateMultiSigRequest
    {
        public string[] Signers { get; set; } = Array.Empty<string>();
        public int Threshold { get; set; }
    }
}
