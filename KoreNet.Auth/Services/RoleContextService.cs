using KoreNet.Auth.Models;
using KoreNet.Common.Enums;

namespace KoreNet.Auth.Services;

/// <summary>
/// Role context service for managing current user role in the application
/// </summary>
public class RoleContextService : IRoleContextService
{
    private KoreNetRole _currentRole = KoreNetRole.Viewer;
    private KoreNetUser? _currentUser;
    
    public KoreNetRole CurrentRole => _currentRole;
    public KoreNetUser? CurrentUser => _currentUser;
    
    public void SetRole(KoreNetRole role)
    {
        _currentRole = role;
        
        // Update user role if user exists
        if (_currentUser != null)
        {
            _currentUser.Role = role;
        }
    }
    
    public void SetUser(KoreNetUser user)
    {
        _currentUser = user;
        _currentRole = user.Role;
    }
    
    public bool HasPermission(string permission)
    {
        if (_currentUser == null)
        {
            // Default permissions based on role
            return _currentRole switch
            {
                KoreNetRole.Admin => true,
                KoreNetRole.Sovereign => true,
                KoreNetRole.Regulator => permission.StartsWith("view") || permission.StartsWith("audit"),
                KoreNetRole.BankOps => permission.StartsWith("view") || permission.StartsWith("process"),
                KoreNetRole.Operator => permission.StartsWith("view") || permission.StartsWith("operate"),
                KoreNetRole.Auditor => permission.StartsWith("view") || permission.StartsWith("audit"),
                _ => permission.StartsWith("view")
            };
        }
        
        // Admin and Sovereign have all permissions
        if (_currentUser.Role == KoreNetRole.Admin || _currentUser.Role == KoreNetRole.Sovereign)
            return true;
            
        return _currentUser.Permissions.Contains(permission) || 
               _currentUser.Permissions.Contains("*");
    }
    
    public bool HasVaultAccess(string vaultId)
    {
        if (_currentUser == null)
        {
            // Default vault access based on role
            return _currentRole switch
            {
                KoreNetRole.Admin => true,
                KoreNetRole.Sovereign => true,
                KoreNetRole.Regulator => true, // Regulators can view all vaults
                _ => false
            };
        }
        
        // Admin and Sovereign have access to all vaults
        if (_currentUser.Role == KoreNetRole.Admin || _currentUser.Role == KoreNetRole.Sovereign)
            return true;
            
        // Regulators can view all vaults
        if (_currentUser.Role == KoreNetRole.Regulator)
            return true;
            
        return _currentUser.VaultAccess.Contains(vaultId) || 
               _currentUser.VaultAccess.Contains("*");
    }
}
