using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Text.Json;

namespace UFG.Module.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class TransferController : ControllerBase
{
    private readonly ILogger<TransferController> _logger;

    public TransferController(ILogger<TransferController> logger)
    {
        _logger = logger;
    }

    /// <summary>
    /// Crypto External.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("crypto-external")]
    [AllowAnonymous]
    public async Task<IActionResult> CryptoExternal([FromBody] CryptoExternalTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Processing crypto-external transfer: {Currency} {Amount} from {Source} to {Destination}",
                request.Currency, request.Amount, request.Source, request.Destination);

            var transactionId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
            var timestamp = DateTime.UtcNow;

            _logger.LogInformation("Transfer Details - TxID: {TxId}, Route: {Source} -> {Via} -> {Destination}",
                transactionId, request.Source, request.Via, request.Destination);

            var result = new
            {
                transactionId = transactionId,
                status = "INITIATED",
                currency = request.Currency,
                amount = request.Amount,
                source = request.Source,
                destination = request.Destination,
                destinationEmail = request.DestinationEmail,
                via = request.Via,
                network = request.Network,
                traceId = request.TraceId,
                signers = request.Signers,
                mode = request.Mode,
                timestamp = timestamp,
                route = $"{request.Source} -> {request.Via} -> {request.Destination}",
                executionMethod = "SERVER_SIDE_UFG_CONTROLLER",
                note = "Transfer initiated through UFG Gateway. Production execution requires Vale bridge integration.",
                nextSteps = new[]
                {
                    "Connect to Vale multi-bank bridge (Citibank/Capitec/JP Morgan/BOC)",
                    $"Route {request.Amount} {request.Currency} through OVEX",
                    $"Forward to Binance account: {request.DestinationEmail}",
                    "Generate blockchain transaction",
                    "Provide transaction hash confirmation"
                }
            };

            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing crypto-external transfer");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        return Ok(new { status = "healthy", service = "UFG Transfer Controller", timestamp = DateTime.UtcNow });
    }
}

public record CryptoExternalTransferRequest(
    string Source,
    string Destination,
    string DestinationEmail,
    string Via,
    string Currency,
    decimal Amount,
    string Network,
    string[] Signers,
    string Mode,
    bool AutoApprove,
    bool FlashSettle,
    string? TraceId = null
);
