#nullable enable
using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Sentinel.Core.Services;

/// <summary>
/// Verifies the HMAC-SHA256 signature on inbound bank financial-message webhooks.
/// The shared secret is sourced from configuration / environment and is NEVER
/// hardcoded. Fail-closed: if the secret is not configured, every message is
/// rejected. Signature scheme matches the fleet convention (X-Signature-SHA256
/// header carrying a lowercase hex HMAC-SHA256 of the raw request body,
/// optionally prefixed with "sha256=").
/// </summary>
public interface IInboundBankMessageAuthenticator
{
    /// <summary>True when a signing secret is configured for this channel.</summary>
    bool IsConfigured { get; }

    /// <summary>Constant-time verification of the raw body against the header signature.</summary>
    bool Verify(string rawBody, string? signatureHeader);
}

public sealed class InboundBankMessageAuthenticator : IInboundBankMessageAuthenticator
{
    private readonly ILogger<InboundBankMessageAuthenticator> _logger;
    private readonly string? _secret;

    public InboundBankMessageAuthenticator(IConfiguration configuration, ILogger<InboundBankMessageAuthenticator> logger)
    {
        _logger = logger;
        _secret = configuration["Sentinel:InboundBankMessageSecret"]
               ?? Environment.GetEnvironmentVariable("SENTINEL_INBOUND_BANK_MESSAGE_SECRET");
    }

    public bool IsConfigured => !string.IsNullOrWhiteSpace(_secret);

    public bool Verify(string rawBody, string? signatureHeader)
    {
        if (string.IsNullOrWhiteSpace(_secret))
        {
            // Fail-closed: refuse to accept a message we cannot authenticate.
            _logger.LogError(
                "Inbound bank-message webhook secret is not configured (Sentinel:InboundBankMessageSecret / SENTINEL_INBOUND_BANK_MESSAGE_SECRET); rejecting.");
            return false;
        }

        if (string.IsNullOrWhiteSpace(signatureHeader) || string.IsNullOrEmpty(rawBody))
            return false;

        var provided = signatureHeader.Trim();
        if (provided.StartsWith("sha256=", StringComparison.OrdinalIgnoreCase))
            provided = provided["sha256=".Length..];
        provided = provided.ToLowerInvariant();

        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_secret));
        var expected = Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(rawBody))).ToLowerInvariant();

        return CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(expected),
            Encoding.UTF8.GetBytes(provided));
    }
}
