using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;
using KoreNet.JPM.SimulatorMultiverse.Models;

namespace KoreNet.JPM.SimulatorMultiverse.Services
{
    public class SimulatorMultiverseGrpcService
    {
        private readonly ILogger<SimulatorMultiverseGrpcService> _logger;
        private readonly ISimulatorMultiverseService _simulatorService;
        private readonly ISandboxService _sandboxService;
        private readonly IScenarioService _scenarioService;

        public SimulatorMultiverseGrpcService(
            ILogger<SimulatorMultiverseGrpcService> logger,
            ISimulatorMultiverseService simulatorService,
            ISandboxService sandboxService,
            IScenarioService scenarioService)
        {
            _logger = logger;
            _simulatorService = simulatorService;
            _sandboxService = sandboxService;
            _scenarioService = scenarioService;
        }
    }
}
