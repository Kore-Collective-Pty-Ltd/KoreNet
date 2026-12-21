using KoreCardGateway.Module.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreCardGateway.Module.Services;

public class AmexNetworkService : BaseCardNetworkService
{
    public override string NetworkName => "Amex";

    public AmexNetworkService(
        HttpClient httpClient,
        ILogger<AmexNetworkService> logger,
        IOptions<CardNetworkOptions> options)
        : base(httpClient, logger, options.Value.Amex)
    {
    }
}
