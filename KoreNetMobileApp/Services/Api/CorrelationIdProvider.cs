using System.Security.Cryptography;

namespace KoreNetMobileApp.Services.Api;

/// <summary>
/// Generates request-scoped correlation IDs. Every outbound call carries one so
/// a mobile action can be traced through the API gateway, orchestrators,
/// EventBus and audit. Format: KR-MOB-YYYYMMDD-&lt;12 hex&gt;.
/// </summary>
public interface ICorrelationIdProvider
{
    string NewCorrelationId();
}

public sealed class CorrelationIdProvider : ICorrelationIdProvider
{
    public string NewCorrelationId()
    {
        Span<byte> bytes = stackalloc byte[8];
        RandomNumberGenerator.Fill(bytes);
        return $"KR-MOB-{DateTimeOffset.UtcNow:yyyyMMdd}-{Convert.ToHexString(bytes)}";
    }
}
