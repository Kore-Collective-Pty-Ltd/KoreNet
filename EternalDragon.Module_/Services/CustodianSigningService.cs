using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace EternalDragon.Module.Services;

public interface ICustodianSigningService
{
    Task<string> SignCustodianPayloadAsync(string payload, string custodianId, CancellationToken ct = default);
}

/// <summary>
/// RSA custodian signatures via Azure Key Vault Keys (LICK ILICKKeyService pattern).
/// </summary>
public sealed class CustodianSigningService : ICustodianSigningService
{
    private readonly ILICKKeyService _lickKeyService;
    private readonly IConfiguration _configuration;
    private readonly ILogger<CustodianSigningService> _logger;

    public CustodianSigningService(
        ILICKKeyService lickKeyService,
        IConfiguration configuration,
        ILogger<CustodianSigningService> logger)
    {
        _lickKeyService = lickKeyService;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<string> SignCustodianPayloadAsync(string payload, string custodianId, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(payload);
        ArgumentException.ThrowIfNullOrWhiteSpace(custodianId);

        var keyId = ResolveCustodianKeyId(custodianId);
        var canonical = $"{custodianId}:{payload}";
        var signature = await _lickKeyService.SignWithLICKKeyAsync(keyId, canonical);

        _logger.LogInformation(
            "Custodian RSA signature produced custodianId={CustodianId} keyId={KeyId}",
            custodianId, keyId);

        return signature;
    }

    private string ResolveCustodianKeyId(string custodianId)
    {
        var perCustodian = _configuration[$"EternalDragon:CustodianKeys:{custodianId}"];
        if (!string.IsNullOrWhiteSpace(perCustodian))
            return perCustodian;

        var defaultKey = _configuration["EternalDragon:CustodianKeyId"]
            ?? Environment.GetEnvironmentVariable("ETERNAL_DRAGON_CUSTODIAN_KEY_ID")
            ?? _configuration["Azure:LickCustodianKeyId"]
            ?? throw new InvalidOperationException(
                "Eternal Dragon custodian Key Vault key id is required. " +
                "Set EternalDragon:CustodianKeyId or ETERNAL_DRAGON_CUSTODIAN_KEY_ID.");

        return defaultKey;
    }
}
