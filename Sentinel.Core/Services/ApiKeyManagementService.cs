using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System.Security.Cryptography;
using System.Text;
using Sentinel.Core.Models;
using Sentinel.Core.Data;

namespace Sentinel.Core.Services;

public interface IApiKeyManagementService
{
    Task<ApiKey> CreateApiKey(string name, string module, List<string> permissions, Guid createdBy);
    Task<ServiceResult<ApiKey>> CreateApiKeyAsync(CreateApiKeyRequest request);
    Task<bool> ValidateApiKey(string keyValue, string module, string permission);
    Task<List<ApiKey>> GetApiKeysForModule(string module);
    Task<bool> RevokeApiKey(Guid keyId);
    Task<bool> RotateApiKey(Guid keyId);
}

public class ApiKeyManagementService : IApiKeyManagementService
{
    private readonly ILogger<ApiKeyManagementService> _logger;
    private readonly SentinelDbContext _dbContext;

    public ApiKeyManagementService(ILogger<ApiKeyManagementService> logger, SentinelDbContext dbContext)
    {
        _logger = logger;
        _dbContext = dbContext;
    }

    public async Task<ApiKey> CreateApiKey(string name, string module, List<string> permissions, Guid createdBy)
    {
        var keyValue = GenerateApiKey();
        var keyHash = HashApiKey(keyValue);

        var apiKey = new ApiKey
        {
            Name = name,
            KeyHash = keyHash,
            Module = module,
            Permissions = permissions,
            CreatedBy_Guid = createdBy,
            ExpiresAt = DateTime.UtcNow.AddYears(1)
        };

        _dbContext.ApiKeys.Add(apiKey);
        await _dbContext.SaveChangesAsync();

        _logger.LogInformation("Created API key {Name} for module {Module}", name, module);
        
        apiKey.KeyHash = keyValue;
        return apiKey;
    }

    public async Task<ServiceResult<ApiKey>> CreateApiKeyAsync(CreateApiKeyRequest request)
    {
        try
        {
            var apiKey = await CreateApiKey(request.Name, request.Module, request.Permissions, request.CreatedBy);
            return new ServiceResult<ApiKey> { Success = true, Data = apiKey };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating API key");
            return new ServiceResult<ApiKey> { Success = false, Message = ex.Message };
        }
    }

    public async Task<bool> ValidateApiKey(string keyValue, string module, string permission)
    {
        var keyHash = HashApiKey(keyValue);
        var apiKey = await _dbContext.ApiKeys
            .FirstOrDefaultAsync(k => k.KeyHash == keyHash && k.Module == module && k.IsActive);

        if (apiKey == null || (apiKey.ExpiresAt.HasValue && apiKey.ExpiresAt < DateTime.UtcNow))
            return false;

        return apiKey.Permissions.Contains(permission) || apiKey.Permissions.Contains("*");
    }

    public async Task<List<ApiKey>> GetApiKeysForModule(string module)
    {
        return await _dbContext.ApiKeys
            .Where(k => k.Module == module && k.IsActive)
            .ToListAsync();
    }

    public async Task<bool> RevokeApiKey(Guid keyId)
    {
        var apiKey = await _dbContext.ApiKeys.FindAsync(keyId);
        if (apiKey != null)
        {
            apiKey.IsActive = false;
            await _dbContext.SaveChangesAsync();
            return true;
        }
        return false;
    }

    public async Task<bool> RotateApiKey(Guid keyId)
    {
        var apiKey = await _dbContext.ApiKeys.FindAsync(keyId);
        if (apiKey != null)
        {
            var newKeyValue = GenerateApiKey();
            apiKey.KeyHash = HashApiKey(newKeyValue);
            await _dbContext.SaveChangesAsync();
            return true;
        }
        return false;
    }

    private string GenerateApiKey()
    {
        using var rng = RandomNumberGenerator.Create();
        var bytes = new byte[32];
        rng.GetBytes(bytes);
        return Convert.ToBase64String(bytes).Replace("+", "-").Replace("/", "_").TrimEnd('=');
    }

    private string HashApiKey(string keyValue)
    {
        using var sha256 = SHA256.Create();
        var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(keyValue));
        return Convert.ToBase64String(hash);
    }
}
