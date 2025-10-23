namespace Kore.ISO20022.Services;

public interface IUetrService
{
    Guid CreateUetr();
    Task<string> TrackUetrAsync(Guid uetr);
}

public class UetrService : IUetrService
{
    public Guid CreateUetr() => Guid.NewGuid();
    
    public Task<string> TrackUetrAsync(Guid uetr)
    {
        return Task.FromResult($"UETR {uetr} tracking not yet implemented");
    }
}
