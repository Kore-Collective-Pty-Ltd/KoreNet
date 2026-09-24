using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface ISimulationService
{
    Task<SimulationResult> RunScenarioAsync(SimulationScenario scenario);
    Task<List<SimulationResult>> RunAllMandatoryScenariosAsync();
    List<SimulationScenario> GetMandatoryScenarios();
}
