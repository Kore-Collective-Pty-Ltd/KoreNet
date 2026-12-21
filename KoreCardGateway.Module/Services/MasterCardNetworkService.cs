using KoreCardGateway.Module.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreCardGateway.Module.Services;

public class MasterCardNetworkService : BaseCardNetworkService
{
    public override string NetworkName => "MasterCard";

    public MasterCardNetworkService(
        HttpClient httpClient,
        ILogger<MasterCardNetworkService> logger,
        IOptions<CardNetworkOptions> options)
        : base(httpClient, logger, options.Value.MasterCard)
    {
    }
}
