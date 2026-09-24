using Common.Fabric.Audit;
using KoreNet.API.Authorization;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/vault-transfers")]
[Authorize(Policy = NostroAuthorization.ManagePolicy)]
public sealed class AtomicVaultTransferController : ControllerBase
{
    private readonly IAtomicVaultTransferService _transferService;
    private readonly IAuditTrail _auditTrail;

    public AtomicVaultTransferController(
        IAtomicVaultTransferService transferService,
        IAuditTrail auditTrail)
    {
        _transferService = transferService;
        _auditTrail = auditTrail;
    }

    [HttpPost("atomic")]
    public async Task<IActionResult> Transfer(
        [FromBody] AtomicVaultTransferRequest request,
        CancellationToken cancellationToken)
    {
        try
        {
            var result = await _transferService.TransferAsync(
                request,
                User.FindFirst("oid")?.Value
                    ?? User.FindFirst("preferred_username")?.Value
                    ?? User.Identity?.Name
                    ?? "authenticated-operator",
                cancellationToken);

            await _auditTrail.LogAsync("AtomicVaultTransferCompleted", new
            {
                result.TransferId,
                result.SourceVaultId,
                result.DestinationVaultId,
                result.Amount,
                result.Currency,
                request.Reference,
                result.SourceBalance,
                result.DestinationBalance,
                result.AlreadyCompleted
            });

            return Ok(result);
        }
        catch (ArgumentException exception)
        {
            return BadRequest(new { message = exception.Message });
        }
        catch (InvalidOperationException exception)
        {
            return Conflict(new { message = exception.Message });
        }
    }
}