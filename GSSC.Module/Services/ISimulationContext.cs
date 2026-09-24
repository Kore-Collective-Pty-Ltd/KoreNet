namespace GSSC.Module.Services;

public interface ISimulationContext
{
    bool IsSimulation { get; }
}

public sealed class ProductionSimulationContext : ISimulationContext
{
    public bool IsSimulation => false;
}
