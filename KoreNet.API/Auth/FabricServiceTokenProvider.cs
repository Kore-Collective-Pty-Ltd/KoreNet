using System.Net.Http.Headers;
using KoreNet.Common.Security;

namespace KoreNet.API.Auth;

/// <summary>
/// Service tokens for calls from this API into the Fabric host. Two identities keep
/// least privilege: only withdrawal submission carries the relay send role; status and
/// readiness probes authenticate without it. Tokens are attached per request, never to a
/// shared client, so they are not sent to KoreChain, Ethereum or other hosts that the
/// same HttpClient also calls.
/// </summary>
public sealed class FabricServiceTokenProvider
{
    private readonly ServiceTokenIssuer _relaySender;
    private readonly ServiceTokenIssuer _reader;

    public FabricServiceTokenProvider(IConfiguration configuration)
    {
        _relaySender = new ServiceTokenIssuer(
            configuration,
            "korenet-api-vault-withdrawal",
            new[] { FabricServiceRoles.CryptoRelaySender });
        _reader = new ServiceTokenIssuer(
            configuration,
            "korenet-api-crypto-readiness",
            Array.Empty<string>());
    }

    /// <summary>Bearer header for submitting a crypto withdrawal to the Fabric relay.</summary>
    public AuthenticationHeaderValue RelaySenderHeader() => new("Bearer", _relaySender.GetToken());

    /// <summary>Bearer header for read-only Fabric calls (status, readiness).</summary>
    public AuthenticationHeaderValue ReaderHeader() => new("Bearer", _reader.GetToken());
}
