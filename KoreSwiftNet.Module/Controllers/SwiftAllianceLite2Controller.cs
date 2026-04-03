using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreSwiftNet.Module.Services;

namespace KoreSwiftNet.Module.Controllers;

[ApiController]
[Route("api/swiftalliance")]
[Authorize]
public class SwiftAllianceLite2Controller : ControllerBase
{
    private readonly ILogger<SwiftAllianceLite2Controller> _logger;
    private readonly ISwiftAllianceLite2Service _sal2Service;
    private readonly IStablecoinInteractionService _stablecoinService;

    public SwiftAllianceLite2Controller(
        ILogger<SwiftAllianceLite2Controller> logger,
        ISwiftAllianceLite2Service sal2Service,
        IStablecoinInteractionService stablecoinService)
    {
        _logger = logger;
        _sal2Service = sal2Service;
        _stablecoinService = stablecoinService;
    }

    /// <summary>
    /// Convert Swift To Json.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("convert")]
    [AllowAnonymous]
    [ProducesResponseType(typeof(SwiftAllianceLite2JsonResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ConvertSwiftToJson([FromBody] SwiftConvertRequest request)
    {
        _logger.LogInformation("SAL2 Controller: Convert SWIFT message to JSON");

        if (string.IsNullOrWhiteSpace(request.SwiftMessage))
            return BadRequest(new { error = "SwiftMessage is required" });

        var result = await _sal2Service.ConvertToJsonAsync(request.SwiftMessage);
        return Ok(result);
    }

    /// <summary>
    /// Convert Swift File.
    /// </summary>
    /// <param name="file">The file parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("convert-file")]
    [AllowAnonymous]
    [ProducesResponseType(typeof(SwiftAllianceLite2JsonResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ConvertSwiftFile(IFormFile file)
    {
        _logger.LogInformation("SAL2 Controller: Convert SWIFT file to JSON");

        if (file == null || file.Length == 0)
            return BadRequest(new { error = "File is required" });

        using var stream = file.OpenReadStream();
        var result = await _sal2Service.ConvertFileToJsonAsync(stream, file.FileName);
        return Ok(result);
    }

    /// <summary>
    /// Generate Hash.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("hash")]
    [AllowAnonymous]
    [ProducesResponseType(typeof(HashResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> GenerateHash([FromBody] HashRequest request)
    {
        _logger.LogInformation("SAL2 Controller: Generate hex hash from JSON");

        if (string.IsNullOrWhiteSpace(request.JsonContent))
            return BadRequest(new { error = "JsonContent is required" });

        var hexHash = await _sal2Service.GenerateHexHashAsync(request.JsonContent);
        return Ok(new HashResult
        {
            HexHash = hexHash,
            Algorithm = "SHA-256",
            InputLength = request.JsonContent.Length,
            Timestamp = DateTime.UtcNow
        });
    }

    /// <summary>
    /// Interact Stablecoin.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("interact")]
    [ProducesResponseType(typeof(StablecoinInteractionResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> InteractStablecoin([FromBody] StablecoinInteractionRequest request)
    {
        _logger.LogInformation("SAL2 Controller: Stablecoin interaction - {Token} on {Network}",
            request.Token, request.Network);

        var result = await _stablecoinService.InteractAsync(request);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Broadcast To Endpoint.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("broadcast")]
    [ProducesResponseType(typeof(StablecoinBroadcastResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> BroadcastToEndpoint([FromBody] BroadcastRequest request)
    {
        _logger.LogInformation("SAL2 Controller: Broadcast to endpoint {Endpoint}", request.Endpoint);

        if (string.IsNullOrWhiteSpace(request.Endpoint))
            return BadRequest(new { error = "Endpoint is required" });

        var result = await _stablecoinService.BroadcastToEndpointAsync(request);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Incorporate Wallet.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("incorporate-wallet")]
    [ProducesResponseType(typeof(WalletIncorporationResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> IncorporateWallet([FromBody] WalletIncorporationRequest request)
    {
        _logger.LogInformation("SAL2 Controller: Incorporate wallet {WalletAddress}", request.WalletAddress);

        if (string.IsNullOrWhiteSpace(request.WalletAddress))
            return BadRequest(new { error = "WalletAddress is required" });

        var result = await _stablecoinService.IncorporateWalletAsync(request);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    /// <summary>
    /// Execute Full Pipeline.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("full-pipeline")]
    [ProducesResponseType(typeof(FullPipelineResult), 200)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> ExecuteFullPipeline([FromBody] FullPipelineRequest request)
    {
        _logger.LogInformation("SAL2 Controller: Executing full SWIFT Alliance Lite 2 pipeline");

        if (string.IsNullOrWhiteSpace(request.SwiftMessage))
            return BadRequest(new { error = "SwiftMessage is required" });

        var pipelineResult = new FullPipelineResult();

        pipelineResult.Step1_ConvertedJson = await _sal2Service.ConvertToJsonAsync(request.SwiftMessage);
        pipelineResult.Steps.Add("Step 1: SWIFT to JSON conversion via Alliance Lite 2 - COMPLETE");

        var jsonString = JsonSerializer.Serialize(pipelineResult.Step1_ConvertedJson,
            new JsonSerializerOptions { WriteIndented = false });
        pipelineResult.Step2_HexHash = await _sal2Service.GenerateHexHashAsync(jsonString);
        pipelineResult.Steps.Add($"Step 2: SHA-256 hex hash generated - {pipelineResult.Step2_HexHash}");

        pipelineResult.Step3_AwaitingConfirmation = true;
        pipelineResult.Steps.Add("Step 3: JSON and hash forwarded for confirmation - AWAITING_APPROVAL");

        if (request.AutoInteract && !string.IsNullOrEmpty(request.DestinationAddress))
        {
            var interactionRequest = new StablecoinInteractionRequest
            {
                Token = request.InteractionToken ?? "USDT",
                Network = request.InteractionNetwork ?? "Ethereum",
                Amount = request.InteractionAmount ?? 0,
                DestinationAddress = request.DestinationAddress,
                SwiftReference = pipelineResult.Step1_ConvertedJson.ParsedFields?.TransactionReference,
                JsonHash = pipelineResult.Step2_HexHash,
                KoreId = pipelineResult.Step1_ConvertedJson.ConversionMetadata.KoreId
            };

            pipelineResult.Step4_Interaction = await _stablecoinService.InteractAsync(interactionRequest);
            pipelineResult.Steps.Add($"Step 4: {request.InteractionToken ?? "USDT"} interaction - {pipelineResult.Step4_Interaction.TransactionStatus}");
        }
        else
        {
            pipelineResult.Steps.Add("Step 4: Stablecoin interaction - PENDING (requires confirmation of hash first)");
        }

        if (request.AutoBroadcast && !string.IsNullOrEmpty(request.BroadcastEndpoint))
        {
            var broadcastRequest = new BroadcastRequest
            {
                Endpoint = request.BroadcastEndpoint,
                JsonData = pipelineResult.Step1_ConvertedJson,
                HexHash = pipelineResult.Step2_HexHash,
                KoreId = pipelineResult.Step1_ConvertedJson.ConversionMetadata.KoreId,
                MessageType = pipelineResult.Step1_ConvertedJson.MessageType,
                InteractionToken = request.InteractionToken,
                InteractionNetwork = request.InteractionNetwork
            };

            pipelineResult.Step5_Broadcast = await _stablecoinService.BroadcastToEndpointAsync(broadcastRequest);
            pipelineResult.Steps.Add($"Step 5: Broadcast to endpoint - {(pipelineResult.Step5_Broadcast.Success ? "DELIVERED" : "FAILED")}");
        }
        else
        {
            pipelineResult.Steps.Add("Step 5: Broadcast - PENDING (requires hash confirmation first)");
        }

        if (!string.IsNullOrEmpty(request.SenderWalletAddress))
        {
            var walletRequest = new WalletIncorporationRequest
            {
                WalletAddress = request.SenderWalletAddress,
                Network = request.InteractionNetwork ?? "Ethereum",
                OwnerName = request.SenderName,
                SupportedTokens = new[] { request.InteractionToken ?? "USDT", "USDC" },
                KoreId = pipelineResult.Step1_ConvertedJson.ConversionMetadata.KoreId,
                PairWithVault = true
            };

            pipelineResult.Step6_WalletIncorporation = await _stablecoinService.IncorporateWalletAsync(walletRequest);
            pipelineResult.Steps.Add($"Step 6: Wallet incorporation - {pipelineResult.Step6_WalletIncorporation.Status}");
        }
        else
        {
            pipelineResult.Steps.Add("Step 6: Wallet incorporation - PENDING (sender wallet address required)");
        }

        pipelineResult.PipelineStatus = "PIPELINE_EXECUTED";
        pipelineResult.Timestamp = DateTime.UtcNow;

        return Ok(pipelineResult);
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
        return Ok(new
        {
            service = "SwiftAllianceLite2Pipeline",
            status = "operational",
            version = "77.7.7",
            networkConnection = "alliance_lite2",
            capabilities = new[]
            {
                "SWIFT FIN to JSON conversion",
                "SHA-256 hex hash generation",
                "USDT/USDC stablecoin interaction",
                "Endpoint broadcasting with LICK auth",
                "Wallet incorporation into CryptoHost",
                "Full pipeline orchestration"
            },
            supportedTokens = new[] { "USDT", "USDC" },
            supportedNetworks = new
            {
                USDT = new[] { "Ethereum", "TRON", "BSC" },
                USDC = new[] { "Ethereum", "Solana", "Polygon" }
            },
            timestamp = DateTime.UtcNow
        });
    }
}

public class SwiftConvertRequest
{
    public string SwiftMessage { get; set; } = string.Empty;
}

public class HashRequest
{
    public string JsonContent { get; set; } = string.Empty;
}

public class HashResult
{
    public string HexHash { get; set; } = string.Empty;
    public string Algorithm { get; set; } = "SHA-256";
    public int InputLength { get; set; }
    public DateTime Timestamp { get; set; }
}

public class FullPipelineRequest
{
    public string SwiftMessage { get; set; } = string.Empty;
    public string? InteractionToken { get; set; } = "USDT";
    public string? InteractionNetwork { get; set; } = "Ethereum";
    public decimal? InteractionAmount { get; set; }
    public string? DestinationAddress { get; set; }
    public string? BroadcastEndpoint { get; set; }
    public string? SenderWalletAddress { get; set; }
    public string? SenderName { get; set; }
    public bool AutoInteract { get; set; }
    public bool AutoBroadcast { get; set; }
}

public class FullPipelineResult
{
    public string PipelineStatus { get; set; } = "IN_PROGRESS";
    public SwiftAllianceLite2JsonResult? Step1_ConvertedJson { get; set; }
    public string? Step2_HexHash { get; set; }
    public bool Step3_AwaitingConfirmation { get; set; }
    public StablecoinInteractionResult? Step4_Interaction { get; set; }
    public StablecoinBroadcastResult? Step5_Broadcast { get; set; }
    public WalletIncorporationResult? Step6_WalletIncorporation { get; set; }
    public List<string> Steps { get; set; } = new();
    public DateTime Timestamp { get; set; }
}
