using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Sentinel.Core.Models;
using Sentinel.Core.Data;

namespace Sentinel.Core.Services;

public interface IIdentityManagementService
{
    Task<UserIdentity> CreateUser(string username, string email, List<string> roles);
    Task<bool> ValidateUserPermission(Guid userId, string resource, string action);
    Task<List<AccessPermission>> GetPermissionsForRole(string role);
    Task<bool> GrantPermission(string role, string resource, string action);
    Task<bool> RevokePermission(string role, string resource, string action);
}

public class IdentityManagementService : IIdentityManagementService
{
    private readonly ILogger<IdentityManagementService> _logger;
    private readonly SentinelDbContext _dbContext;

    public IdentityManagementService(ILogger<IdentityManagementService> logger, SentinelDbContext dbContext)
    {
        _logger = logger;
        _dbContext = dbContext;
    }

    public async Task<UserIdentity> CreateUser(string username, string email, List<string> roles)
    {
        var user = new UserIdentity
        {
            Username = username,
            Email = email,
            Roles = roles
        };

        _dbContext.UserIdentities.Add(user);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Created user {Username} with roles {Roles}", username, string.Join(",", roles));
        return user;
    }

    public async Task<bool> ValidateUserPermission(Guid userId, string resource, string action)
    {
        var user = await _dbContext.UserIdentities.FindAsync(userId);
        if (user == null || !user.IsActive) return false;

        foreach (var role in user.Roles)
        {
            var hasPermission = await _dbContext.AccessPermissions
                .AnyAsync(p => p.Role == role && p.Resource == resource && p.Action == action && p.IsGranted);
            
            if (hasPermission) return true;
        }

        return false;
    }

    public async Task<List<AccessPermission>> GetPermissionsForRole(string role)
    {
        return await _dbContext.AccessPermissions
            .Where(p => p.Role == role && p.IsGranted)
            .ToListAsync();
    }

    public async Task<bool> GrantPermission(string role, string resource, string action)
    {
        var existing = await _dbContext.AccessPermissions
            .FirstOrDefaultAsync(p => p.Role == role && p.Resource == resource && p.Action == action);

        if (existing != null)
        {
            existing.IsGranted = true;
        }
        else
        {
            _dbContext.AccessPermissions.Add(new AccessPermission
            {
                Role = role,
                Resource = resource,
                Action = action,
                IsGranted = true
            });
        }

        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<bool> RevokePermission(string role, string resource, string action)
    {
        var permission = await _dbContext.AccessPermissions
            .FirstOrDefaultAsync(p => p.Role == role && p.Resource == resource && p.Action == action);

        if (permission != null)
        {
            permission.IsGranted = false;
            await _dbContext.SaveChangesAsync();
            return true;
        }

        return false;
    }
}
