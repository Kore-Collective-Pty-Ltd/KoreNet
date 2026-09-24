using KoreNet.VisibilityEngine.SA.Core.Entities;
using KoreNet.VisibilityEngine.SA.Core.Enums;

namespace KoreNet.VisibilityEngine.SA.Core.Interfaces;

public interface IApoVisibilityRepository
{
    Task<ApoVisibility?> GetByUetrAsync(string uetr, CancellationToken ct = default);
    Task<ApoVisibility?> GetByTransactionAsync(Guid transactionId, CancellationToken ct = default);
    Task<IReadOnlyList<ApoVisibility>> GetByStateAsync(ApoState state, int limit = 200, CancellationToken ct = default);
    Task<IReadOnlyList<ApoVisibility>> GetStuckAsync(ApoState state, TimeSpan olderThan, int limit = 200, CancellationToken ct = default);
    Task AddAsync(ApoVisibility entity, CancellationToken ct = default);
    Task UpdateAsync(ApoVisibility entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IPasaNodeDeskCrossingRepository
{
    Task AddAsync(PasaNodeDeskCrossing entity, CancellationToken ct = default);
    Task<IReadOnlyList<PasaNodeDeskCrossing>> GetByUetrAsync(string uetr, CancellationToken ct = default);
    Task<PasaNodeDeskCrossing?> GetMostRecentAsync(string uetr, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}
