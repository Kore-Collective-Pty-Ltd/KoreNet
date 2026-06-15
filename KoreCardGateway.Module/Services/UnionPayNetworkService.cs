using KoreCardGateway.Module.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreCardGateway.Module.Services;

public class UnionPayNetworkService : BaseCardNetworkService
{
    public override string NetworkName => "UnionPay";

    public UnionPayNetworkService(
        HttpClient httpClient,
        ILogger<UnionPayNetworkService> logger,
        IOptions<CardNetworkOptions> options)
        : base(httpClient, logger, options.Value.UnionPay)
    {
    }
}
