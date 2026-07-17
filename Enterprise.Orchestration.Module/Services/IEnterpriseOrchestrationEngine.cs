using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace Enterprise.Orchestration.Module.Services
{
    public interface IEnterpriseOrchestrationEngine
    {
        Task<OrchestrationResult> OrchestrateModulesAsync(
            List<string> moduleNames,
            CancellationToken cancellationToken = default);
    }
}
