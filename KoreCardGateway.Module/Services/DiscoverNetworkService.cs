using KoreCardGateway.Module.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreCardGateway.Module.Services;

public class DiscoverNetworkService : BaseCardNetworkService
{
    public override string NetworkName => "Discover";

    public DiscoverNetworkService(
        HttpClient httpClient,
        ILogger<DiscoverNetworkService> logger,
        IOptions<CardNetworkOptions> options)
        : base(httpClient, logger, options.Value.Discover)
    {
    }
}
