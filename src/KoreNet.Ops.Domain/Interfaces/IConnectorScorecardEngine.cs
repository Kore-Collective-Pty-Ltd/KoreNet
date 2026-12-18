namespace KoreNet.Ops.Domain.Interfaces;

using KoreNet.Ops.Domain.Models;

public interface IConnectorScorecardEngine
{
    Task<ScorecardResult> ComputeAsync(string connectorId, CancellationToken ct = default);
}
