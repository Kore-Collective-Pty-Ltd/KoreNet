using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class BarclaysController : ControllerBase
{
    private readonly IBarclaysQuantumService _barclaysService;
    private readonly QuantumBarclaysService _quantumBarclaysService;
    private readonly ILogger<BarclaysController> _logger;
    private readonly IKoreIDValidationService _koreIDValidation;

    public BarclaysController(
        IBarclaysQuantumService barclaysService,
        QuantumBarclaysService quantumBarclaysService,
        ILogger<BarclaysController> logger,
        IKoreIDValidationService koreIDValidation)
    {
        _barclaysService = barclaysService;
        _quantumBarclaysService = quantumBarclaysService;
        _logger = logger;
        _koreIDValidation = koreIDValidation;
    }

    /// <summary>
    /// Get Vault Pairings.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("vault-pairings")]
    public async Task<ActionResult<List<BarclaysVaultPairing>>> GetVaultPairings()
    {
        try
        {
            var pairings = await _barclaysService.GetAllVaultPairings();
            return Ok(pairings);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get vault pairings");
            return BadRequest(new { error = ex.Message });
        }
    }

    /// <summary>
    /// Create Vault Pairing.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("vault-pairings")]
    public async Task<ActionResult<BarclaysVaultPairing>> CreateVaultPairing([FromBody] CreateVaultPairingRequest request)
    {
        try
        {
            var pairing = await _barclaysService.CreateVaultPairing(
                request.VaultId, 
                request.BarclaysAccountId, 
                request.WalletAddress);
            
            return Ok(pairing);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create vault pairing");
            return BadRequest(new { error = ex.Message });
        }
    }

    /// <summary>
    /// Quantum Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("quantum-transfer")]
    public async Task<IActionResult> QuantumTransfer([FromBody] QuantumTransferRequest request)
    {
        try
        {
            var field52KoreID = await _koreIDValidation.GenerateField52KoreIDAsync();
            var field50KoreID = await _koreIDValidation.GenerateField50KoreIDAsync();
            
            var field52Value = $"52A:MESSAGE-KOREID: {field52KoreID}";
            var field50Value = $":50K:/VAULT-KOREID: {field50KoreID}";
            
            if (!await _koreIDValidation.ValidateField52FormatAsync(field52Value))
            {
                return BadRequest(new { error = "❌ INVALID KOREID FORMAT\nField 52 is incorrectly formatted.\nExpected: \"52A:MESSAGE-KOREID: MMDDYYYY/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX\"\nFound: \"" + field52Value + "\"\nPlease correct and resubmit." });
            }
            
            if (!await _koreIDValidation.ValidateField50FormatAsync(field50Value))
            {
                return BadRequest(new { error = "❌ INVALID KOREID FORMAT\nField 50 is incorrectly formatted.\nExpected: \":50K:/VAULT-KOREID: MMDDYYYY/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX\"\nFound: \"" + field50Value + "\"\nPlease correct and resubmit." });
            }

            var result = await _quantumBarclaysService.ExecuteQuantumTransferAsync(
                request.Amount,
                request.FromVault,
                request.ToAccount
            );
            
            return Ok(new {
                Success = true,
                TransferId = result,
                Status = "Completed",
                Timestamp = DateTime.UtcNow,
                Field52 = field52Value,
                Field50 = field50Value
            });
        }
        catch (Exception ex)
        {
            return BadRequest(new { Error = ex.Message });
        }
    }
    
    /// <summary>
    /// Pair Vault.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("pair-vault")]
    public async Task<IActionResult> PairVault([FromBody] VaultPairingRequest request)
    {
        try
        {
            var result = await _quantumBarclaysService.PairVaultWithAccountAsync(
                request.VaultId,
                request.BarclaysAccount,
                request.QuantumKey
            );
            
            return Ok(new {
                Success = true,
                PairingId = result.PairingId,
                Status = result.Status,
                Timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            return BadRequest(new { Error = ex.Message });
        }
    }

    /// <summary>
    /// Trace MT103.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("mt103/trace")]
    public async Task<ActionResult<MT103TraceResult>> TraceMT103([FromBody] MT103TraceRequest request)
    {
        try
        {
            var traceResult = await _barclaysService.TraceMT103Transaction(
                request.MT103Reference, 
                request.TransactionId);
            
            return Ok(traceResult);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trace MT103 transaction");
            return BadRequest(new { error = ex.Message });
        }
    }

    /// <summary>
    /// Process Quantum Payment.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("payments/quantum")]
    public async Task<ActionResult<QuantumPaymentResult>> ProcessQuantumPayment([FromBody] QuantumPaymentRequest request)
    {
        try
        {
            if (request.Amount > 500000000)
            {
                return BadRequest(new { error = "Payment amount exceeds weekly limit of 500M" });
            }

            if (request.Signatures.Count < 2)
            {
                return BadRequest(new { error = "Minimum 2 signatures required" });
            }

            var authorizedSigners = new[] { "Bryan", "General_Benjii", "Lara", "Luke" };
            var validSigners = request.Signatures.All(s => authorizedSigners.Contains(s.Signer));
            
            if (!validSigners)
            {
                return BadRequest(new { error = "Invalid signers. Only Bryan, General Benjii, Lara, or Luke can authorize payments" });
            }

            var result = await _barclaysService.ProcessQuantumPayment(request);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to process quantum payment");
            return BadRequest(new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get Vault Balance.
    /// </summary>
    /// <param name="vaultId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("vaults/{vaultId}/balance")]
    public async Task<ActionResult<VaultBalance>> GetVaultBalance(string vaultId)
    {
        try
        {
            var balance = await _barclaysService.GetVaultBalance(vaultId);
            return Ok(balance);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get vault balance");
            return BadRequest(new { error = ex.Message });
        }
    }

    /// <summary>
    /// Validate Signatures.
    /// </summary>
    /// <param name="signatures">The signatures parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("signatures/validate")]
    public async Task<ActionResult<bool>> ValidateSignatures([FromBody] List<QuantumSignature> signatures)
    {
        try
        {
            var isValid = await _barclaysService.ValidateQuantumSignatures(signatures);
            return Ok(new { isValid });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to validate signatures");
            return BadRequest(new { error = ex.Message });
        }
    }
}

public class QuantumTransferRequest
{
    public string FromVault { get; set; } = string.Empty;
    public string ToAccount { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
}

public class VaultPairingRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string BarclaysAccount { get; set; } = string.Empty;
    public string QuantumKey { get; set; } = string.Empty;
}

public class CreateVaultPairingRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string BarclaysAccountId { get; set; } = string.Empty;
    public string WalletAddress { get; set; } = string.Empty;
}

public class MT103TraceRequest
{
    public string MT103Reference { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
}
