using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreNet.Fabric.Services
{
    public sealed class KoreFabricService : KoreFabric.KoreFabricBase
    {
        private readonly ILogger<KoreFabricService> _logger;
        public KoreFabricService(ILogger<KoreFabricService> logger) { _logger = logger; }

        public override Task<HealthReply> Health(HealthRequest request, ServerCallContext context)
        {
            _logger.LogInformation("Health check called");
            return Task.FromResult(new HealthReply { Status = "OK" }); // Production: sync result wrapped
        }
    }
}
