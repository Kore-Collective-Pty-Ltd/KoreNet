using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Core.Services;

namespace OmegaOmega.KoreNet.Infrastructure.Services;

public sealed class RoleContextService : IRoleContextService
{
    private UserRole _currentRole;

    public RoleContextService(UserRole defaultRole = UserRole.Admin)
    {
        _currentRole = defaultRole;
    }

    public UserRole CurrentRole => _currentRole;

    public event Action<UserRole>? RoleChanged;

    public void SetRole(UserRole role)
    {
        if (_currentRole == role) return;
        _currentRole = role;
        RoleChanged?.Invoke(role);
    }
}
