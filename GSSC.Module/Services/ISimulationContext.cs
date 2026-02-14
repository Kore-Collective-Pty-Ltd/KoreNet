namespace GSSC.Module.Services;

public interface ISimulationContext
{
    bool IsSimulation { get; }
    void EnterSimulation();
    void ExitSimulation();
}

public sealed class SimulationContext : ISimulationContext
{
    public bool IsSimulation { get; private set; }
    public void EnterSimulation() => IsSimulation = true;
    public void ExitSimulation() => IsSimulation = false;
}
