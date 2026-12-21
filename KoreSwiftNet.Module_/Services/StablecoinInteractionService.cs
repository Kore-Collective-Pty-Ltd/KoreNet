using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreSwiftNet.Module.Services;

public interface IStablecoinInteractionService
{
    Task<StablecoinInteractionResult> InteractAsync(StablecoinInteractionRequest request);
    Task<StablecoinBroadcastResult> BroadcastToEndpointAsync(BroadcastRequest request);
    Task<WalletIncorporationResult> IncorporateWalletAsync(WalletIncorporationRequest request);
}

public class StablecoinInteractionService : IStablecoinInteractionService
{
    private readonly ILogger<StablecoinInteractionService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;

    private static readonly Dictionary<string, string[]> SupportedNetworks = new()
    {
        ["USDT"] = new[] { "Ethereum", "TRON", "BSC" },
        ["USDC"] = new[] { "Ethereum", "Solana", "Polygon" }
    };

    public StablecoinInteractionService(
        ILogger<StablecoinInteractionService> logger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
    }

    public async Task<StablecoinInteractionResult> InteractAsync(StablecoinInteractionRequest request)
    {
        _logger.LogInformation(
            "SAL2: Initiating stablecoin interaction - {Token} on {Network}, Amount={Amount}",
            request.Token, request.Network, request.Amount);

        ValidateRequest(request);

        var liquidityBridgeEndpoint = Environment.GetEnvironmentVariable("KORENET_LIQUIDITY_BRIDGE_URL")
            ?? _configuration["LiquidityBridge:Endpoint"]
            ?? "https://api.korenet.cloud/api/liquidity/transfer-crypto";

        var client = _httpClientFactory.CreateClient("SwiftNet");
        var bearerToken = Environment.GetEnvironmentVariable("KORENET_PROD_TOKEN")
            ?? _configuration["Auth:BearerToken"];

        if (!string.IsNullOrEmpty(bearerToken))
            client.DefaultRequestHeaders.Authorization =
                new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", bearerToken);

        var payload = new
        {
            token = request.Token,
            network = request.Network,
            amount = request.Amount,
            destinationAddress = request.DestinationAddress,
            sourceType = "liquidity_bridge",
            productionMode = true,
            swiftReference = request.SwiftReference,
            jsonHash = request.JsonHash,
            koreId = request.KoreId,
            multiSigAuth = new
            {
                primaryAuthority = "General Benjii",
                secondaryAuthority = "BW Maiden",
                systemAuthority = "settlement.executor@korenet.vip"
            }
        };

        var jsonPayload = JsonSerializer.Serialize(payload, new JsonSerializerOptions { WriteIndented = false });
        var content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

        try
        {
            var response = await client.PostAsync(liquidityBridgeEndpoint, content);
            var responseBody = await response.Content.ReadAsStringAsync();

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("SAL2: Stablecoin interaction successful via liquidity bridge");
                return new StablecoinInteractionResult
                {
                    Success = true,
                    Token = request.Token,
                    Network = request.Network,
                    Amount = request.Amount,
                    DestinationAddress = request.DestinationAddress,
                    TransactionStatus = "SUBMITTED",
                    LiquidityBridgeResponse = responseBody,
                    Timestamp = DateTime.UtcNow
                };
            }

            _logger.LogWarning("SAL2: Liquidity bridge returned {StatusCode}: {Body}",
                response.StatusCode, responseBody);

            return new StablecoinInteractionResult
            {
                Success = false,
                Token = request.Token,
                Network = request.Network,
                Amount = request.Amount,
                DestinationAddress = request.DestinationAddress,
                TransactionStatus = "PENDING_BRIDGE_CONFIRMATION",
                ErrorMessage = $"Liquidity bridge returned {response.StatusCode}",
                Timestamp = DateTime.UtcNow
            };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "SAL2: Failed to reach liquidity bridge endpoint");
            return new StablecoinInteractionResult
            {
                Success = false,
                Token = request.Token,
                Network = request.Network,
                Amount = request.Amount,
                DestinationAddress = request.DestinationAddress,
                TransactionStatus = "BRIDGE_UNREACHABLE",
                ErrorMessage = $"Liquidity bridge unavailable: {ex.Message}",
                Timestamp = DateTime.UtcNow
            };
        }
    }

    public async Task<StablecoinBroadcastResult> BroadcastToEndpointAsync(BroadcastRequest request)
    {
        _logger.LogInformation("SAL2: Broadcasting to endpoint {Endpoint}", request.Endpoint);

        var client = _httpClientFactory.CreateClient("SwiftNet");

        var broadcastPayload = new
        {
            jsonData = request.JsonData,
            hexHash = request.HexHash,
            koreId = request.KoreId,
            messageType = request.MessageType,
            interactionToken = request.InteractionToken,
            interactionNetwork = request.InteractionNetwork,
            broadcastTargets = new[]
            {
                "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
                "KoreSettlement", "MasterVault", "BALKC", "ULL-GLOBAL-NETWORK"
            },
            apoState = "VISIBLE",
            timestamp = DateTime.UtcNow
        };

        var jsonPayload = JsonSerializer.Serialize(broadcastPayload, new JsonSerializerOptions { WriteIndented = false });

        var httpRequest = new HttpRequestMessage(HttpMethod.Post, request.Endpoint)
        {
            Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json")
        };

        var bearerToken = Environment.GetEnvironmentVariable("KORENET_PROD_TOKEN")
            ?? _configuration["Auth:BearerToken"];
        if (!string.IsNullOrEmpty(bearerToken))
            httpRequest.Headers.Authorization =
                new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", bearerToken);

        var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        httpRequest.Headers.Add("x-lick-ts", lickTimestamp);
        httpRequest.Headers.Add("x-lick-variant", "any");
        httpRequest.Headers.Add("x-sentinel-trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
        httpRequest.Headers.Add("x-krpt-route", "sal2-broadcast");

        try
        {
            var response = await client.SendAsync(httpRequest);
            var responseBody = await response.Content.ReadAsStringAsync();

            _logger.LogInformation("SAL2: Broadcast response: {StatusCode}", response.StatusCode);

            return new StablecoinBroadcastResult
            {
                Success = response.IsSuccessStatusCode,
                Endpoint = request.Endpoint,
                StatusCode = (int)response.StatusCode,
                ResponseBody = responseBody,
                BroadcastTimestamp = DateTime.UtcNow,
                ApoState = "VISIBLE"
            };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "SAL2: Broadcast failed to {Endpoint}", request.Endpoint);
            return new StablecoinBroadcastResult
            {
                Success = false,
                Endpoint = request.Endpoint,
                StatusCode = 0,
                ErrorMessage = $"Broadcast failed: {ex.Message}",
                BroadcastTimestamp = DateTime.UtcNow
            };
        }
    }

    public async Task<WalletIncorporationResult> IncorporateWalletAsync(WalletIncorporationRequest request)
    {
        _logger.LogInformation("SAL2: Incorporating wallet {WalletAddress} into CryptoHost", request.WalletAddress);

        var cryptoHostEndpoint = Environment.GetEnvironmentVariable("KORENET_CRYPTOHOST_URL")
            ?? _configuration["CryptoHost:Endpoint"]
            ?? "https://cryptohost.korenet.cloud/api/korehost";

        var client = _httpClientFactory.CreateClient("SwiftNet");
        var bearerToken = Environment.GetEnvironmentVariable("KORENET_PROD_TOKEN")
            ?? _configuration["Auth:BearerToken"];

        if (!string.IsNullOrEmpty(bearerToken))
            client.DefaultRequestHeaders.Authorization =
                new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", bearerToken);

        var incorporationPayload = new
        {
            walletAddress = request.WalletAddress,
            network = request.Network,
            ownerName = request.OwnerName,
            supportedTokens = request.SupportedTokens ?? new[] { "USDT", "USDC" },
            koreId = request.KoreId,
            incorporationType = "sender_wallet",
            pairWithVault = request.PairWithVault
        };

        var jsonPayload = JsonSerializer.Serialize(incorporationPayload, new JsonSerializerOptions { WriteIndented = false });
        var content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

        try
        {
            var response = await client.PostAsync($"{cryptoHostEndpoint}/incorporate-wallet", content);
            var responseBody = await response.Content.ReadAsStringAsync();

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("SAL2: Wallet incorporated successfully into CryptoHost");
                return new WalletIncorporationResult
                {
                    Success = true,
                    WalletAddress = request.WalletAddress,
                    Network = request.Network,
                    Status = "INCORPORATED",
                    CryptoHostResponse = responseBody,
                    Timestamp = DateTime.UtcNow
                };
            }

            _logger.LogWarning("SAL2: CryptoHost returned {StatusCode}: {Body}",
                response.StatusCode, responseBody);

            return new WalletIncorporationResult
            {
                Success = false,
                WalletAddress = request.WalletAddress,
                Network = request.Network,
                Status = "PENDING_INCORPORATION",
                ErrorMessage = $"CryptoHost returned {response.StatusCode}",
                Timestamp = DateTime.UtcNow
            };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "SAL2: Failed to reach CryptoHost endpoint");
            return new WalletIncorporationResult
            {
                Success = false,
                WalletAddress = request.WalletAddress,
                Network = request.Network,
                Status = "CRYPTOHOST_UNREACHABLE",
                ErrorMessage = $"CryptoHost unavailable: {ex.Message}",
                Timestamp = DateTime.UtcNow
            };
        }
    }

    private void ValidateRequest(StablecoinInteractionRequest request)
    {
        if (request.Token != "USDT" && request.Token != "USDC")
            throw new ArgumentException($"Unsupported token: {request.Token}. Only USDT and USDC are supported.");

        if (!SupportedNetworks.TryGetValue(request.Token, out var networks))
            throw new ArgumentException($"No networks configured for {request.Token}");

        if (!networks.Contains(request.Network))
            throw new ArgumentException(
                $"Network {request.Network} not supported for {request.Token}. " +
                $"Supported: {string.Join(", ", networks)}");

        if (request.Amount <= 0)
            throw new ArgumentException("Amount must be greater than zero");

        if (string.IsNullOrEmpty(request.DestinationAddress))
            throw new ArgumentException("Destination address is required");
    }
}

public class StablecoinInteractionRequest
{
    public string Token { get; set; } = "USDT";
    public string Network { get; set; } = "Ethereum";
    public decimal Amount { get; set; }
    public string DestinationAddress { get; set; } = string.Empty;
    public string? SwiftReference { get; set; }
    public string? JsonHash { get; set; }
    public string? KoreId { get; set; }
}

public class StablecoinInteractionResult
{
    public bool Success { get; set; }
    public string Token { get; set; } = string.Empty;
    public string Network { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string DestinationAddress { get; set; } = string.Empty;
    public string TransactionStatus { get; set; } = string.Empty;
    public string? LiquidityBridgeResponse { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTime Timestamp { get; set; }
}

public class BroadcastRequest
{
    public string Endpoint { get; set; } = string.Empty;
    public object? JsonData { get; set; }
    public string? HexHash { get; set; }
    public string? KoreId { get; set; }
    public string? MessageType { get; set; }
    public string? InteractionToken { get; set; }
    public string? InteractionNetwork { get; set; }
}

public class StablecoinBroadcastResult
{
    public bool Success { get; set; }
    public string Endpoint { get; set; } = string.Empty;
    public int StatusCode { get; set; }
    public string? ResponseBody { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTime BroadcastTimestamp { get; set; }
    public string ApoState { get; set; } = "VISIBLE";
}

public class WalletIncorporationRequest
{
    public string WalletAddress { get; set; } = string.Empty;
    public string Network { get; set; } = "Ethereum";
    public string? OwnerName { get; set; }
    public string[]? SupportedTokens { get; set; }
    public string? KoreId { get; set; }
    public bool PairWithVault { get; set; } = true;
}

public class WalletIncorporationResult
{
    public bool Success { get; set; }
    public string WalletAddress { get; set; } = string.Empty;
    public string Network { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string? CryptoHostResponse { get; set; }
    public string? ErrorMessage { get; set; }
    public DateTime Timestamp { get; set; }
}
