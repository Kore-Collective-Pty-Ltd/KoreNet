namespace KoreNet.Sovereign.Core.Services;

public sealed class DigitalAssetControlContextProvider
{
    private readonly IConfiguration _configuration;
    private readonly TimeProvider _timeProvider;

    public DigitalAssetControlContextProvider(IConfiguration configuration, TimeProvider timeProvider)
    {
        _configuration = configuration;
        _timeProvider = timeProvider;
    }

    public DigitalAssetControlContext Create(string correlationId, string causationId)
    {
        var authorities = _configuration.GetSection("DigitalAssetFreeze:TrustedLegalAuthorityIds")
            .Get<string[]>() ?? [];
        var keys = _configuration.GetSection("DigitalAssetFreeze:ApproverPublicKeysPem")
            .Get<Dictionary<string, string>>() ?? new Dictionary<string, string>(StringComparer.Ordinal);
        var roles = _configuration.GetSection("DigitalAssetFreeze:ApproverRoles")
            .Get<Dictionary<string, string>>() ?? new Dictionary<string, string>(StringComparer.Ordinal);
        return new DigitalAssetControlContext
        {
            CorrelationId = correlationId,
            CausationId = causationId,
            EvaluatedAtUtc = _timeProvider.GetUtcNow().UtcDateTime,
            TrustedLegalAuthorityIds = authorities.ToHashSet(StringComparer.Ordinal),
            ApproverPublicKeysPem = keys,
            ApproverRoles = roles,
            ActiveFreezeOrderId = _configuration["DigitalAssetFreeze:ActiveFreezeOrderId"]
        };
    }
}