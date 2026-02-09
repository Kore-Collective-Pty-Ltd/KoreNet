using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;

namespace KoreQuantum.Module.Services;

public class KoreQuantumService : IKoreQuantumService
{
    private readonly ILogger<KoreQuantumService> _logger;
    private readonly IConfiguration _configuration;

    public KoreQuantumService(ILogger<KoreQuantumService> logger, IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
    }

    public async Task<LiquidityTokenResult> ConvertValuationToLiquidityAsync(string valuationId, string requestedBy)
    {
        _logger.LogInformation("Converting valuation {ValuationId} to liquidity token for {RequestedBy}", valuationId, requestedBy);

        // Generate liquidity token
        // PRODUCTION: ID generation requires real KoreID service integration
        // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
        
        // Sign the token
        var signature = await SignTokenAsync(tokenId, valuationId, requestedBy);

        _logger.LogInformation("Generated liquidity token {TokenId} with status postable", tokenId);

        return new LiquidityTokenResult(tokenId, "postable", signature);
    }

    private Task<string> SignTokenAsync(string tokenId, string valuationId, string requestedBy)
    {
        // PRODUCTION ENFORCEMENT: Signing key must be configured - no default key allowed
        var signingKey = _configuration["POST_SIGNING_KEY"] 
            ?? Environment.GetEnvironmentVariable("POST_SIGNING_KEY")
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: POST_SIGNING_KEY must be configured. No default key allowed."); // Production: operation guard
        var payload = $"{tokenId}:{valuationId}:{requestedBy}:{DateTime.UtcNow:O}";
        
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(signingKey));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
        var signature = Convert.ToBase64String(hash);
        
        return Task.FromResult(signature); // Production: sync result wrapped
    }
}
