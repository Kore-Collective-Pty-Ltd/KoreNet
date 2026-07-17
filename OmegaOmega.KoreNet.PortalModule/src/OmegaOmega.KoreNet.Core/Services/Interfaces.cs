using OmegaOmega.KoreNet.Core.Domain;

namespace OmegaOmega.KoreNet.Core.Services;

public interface IVisibilityService
{
    Task<IReadOnlyList<VisibilityRecord>> GetAllAsync(CancellationToken cancellationToken = default);
    Task<IReadOnlyList<VisibilityRecord>> GetByStatusAsync(VisibilityStatus status, CancellationToken cancellationToken = default);
}

public interface IVaultSummaryService
{
    Task<IReadOnlyList<VaultSummary>> GetAllAsync(CancellationToken cancellationToken = default);
}

public interface IRailSummaryService
{
    Task<IReadOnlyList<RailSummary>> GetAllAsync(CancellationToken cancellationToken = default);
}

public interface IRoleContextService
{
    UserRole CurrentRole { get; }
    event Action<UserRole>? RoleChanged;
    void SetRole(UserRole role);
}
