using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using System.Text.Json;

namespace SentinelDesktop.Services;

public class DesktopAuditLogService : IAuditLogService
{
    private readonly ILogger<DesktopAuditLogService> _logger;
    private readonly List<ActivityLogEntry> _auditLogs = new();

    public DesktopAuditLogService(ILogger<DesktopAuditLogService> logger)
    {
        _logger = logger;
    }

    public async Task LogActivityAsync(ActivityLogEntry entry)
    {
        entry.Component = "SentinelDesktop";
        entry.ComplianceLevel = "FIPS140-3";
        entry.IsImmutable = true;
        entry.RequiresBlockchainAnchor = true;
        entry.AuditCategory = "DesktopOperation";
        
        _auditLogs.Add(entry);
        _logger.LogInformation("Desktop audit log entry created: {Action} - {Description}", entry.Action, entry.Description);
    }

    public async Task<List<ActivityLogEntry>> GetAuditLogsAsync(DateTime? startDate = null, DateTime? endDate = null, string? userId = null, string? component = null)
    {
        var filteredLogs = _auditLogs.AsQueryable();
        
        if (startDate.HasValue)
            filteredLogs = filteredLogs.Where(l => l.Timestamp >= startDate.Value);
        
        if (endDate.HasValue)
            filteredLogs = filteredLogs.Where(l => l.Timestamp <= endDate.Value);
        
        if (!string.IsNullOrEmpty(userId))
            filteredLogs = filteredLogs.Where(l => l.UserId == userId);
        
        if (!string.IsNullOrEmpty(component))
            filteredLogs = filteredLogs.Where(l => l.Component == component);
        
        return await Task.FromResult(filteredLogs.OrderByDescending(l => l.Timestamp).ToList());
    }

    public async Task<byte[]> ComputeBlockchainAnchorHashAsync(IEnumerable<ActivityLogEntry> entries)
    {
        using var sha384 = System.Security.Cryptography.SHA384.Create();
        var sortedEntries = entries.OrderBy(e => e.Timestamp).ToList();
        
        foreach (var entry in sortedEntries)
        {
            var entryJson = JsonSerializer.Serialize(entry, new JsonSerializerOptions { WriteIndented = false });
            var entryBytes = System.Text.Encoding.UTF8.GetBytes(entryJson);
            sha384.TransformBlock(entryBytes, 0, entryBytes.Length, null, 0);
        }
        
        sha384.TransformFinalBlock(Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_EMPTY_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x00 })), 0, 0);
        return sha384.Hash ?? Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_EMPTY_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x00 }));
    }

    public async Task AnchorToBlockchainAsync(byte[] hash)
    {
        var anchorEntry = new ActivityLogEntry
        {
            Action = "BlockchainAnchor",
            ResourceId = Convert.ToHexString(hash),
            UserId = "system",
            Success = true,
            Type = "BlockchainOperation",
            Description = $"Anchored desktop audit trail hash: {Convert.ToHexString(hash)}",
            Component = "SentinelDesktop",
            ComplianceLevel = "FIPS140-3",
            IsImmutable = true,
            RequiresBlockchainAnchor = false,
            AuditCategory = "BlockchainOperation"
        };
        
        await LogActivityAsync(anchorEntry);
        _logger.LogInformation("Desktop blockchain anchor created for hash: {Hash}", Convert.ToHexString(hash));
    }

    public async Task LogVaultOperationAsync(string operation, string resourceId, string userId, bool success, string? details = null)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = operation,
            Type = "VaultOperation",
            ResourceId = resourceId,
            UserId = userId,
            Success = success,
            Description = details ?? $"Vault operation: {operation}",
            Component = "SentinelDesktop",
            ComplianceLevel = "FIPS140-3",
            IsImmutable = true,
            RequiresBlockchainAnchor = true,
            AuditCategory = "VaultOperation",
            RiskLevel = "High"
        });
    }

    public async Task LogPaymentApprovalAsync(string paymentId, string signerId, bool approved, string? notes = null)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = approved ? "PaymentApproved" : "PaymentRejected",
            Type = "PaymentApproval",
            ResourceId = paymentId,
            UserId = signerId,
            Success = approved,
            Description = notes ?? $"Payment {(approved ? "approved" : "rejected")}: {paymentId}",
            Component = "SentinelDesktop",
            ComplianceLevel = "FIPS140-3",
            IsImmutable = true,
            RequiresBlockchainAnchor = true,
            AuditCategory = "PaymentApproval",
            RiskLevel = "Critical"
        });
    }

    public async Task LogLICKKeyOperationAsync(string operation, string keyId, string userId, bool success)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = operation,
            Type = "LICKKeyOperation",
            ResourceId = keyId,
            UserId = userId,
            Success = success,
            Description = $"LICK key operation: {operation}",
            Component = "SentinelDesktop",
            ComplianceLevel = "FIPS140-3",
            IsImmutable = true,
            RequiresBlockchainAnchor = true,
            AuditCategory = "LICKKeyOperation",
            RiskLevel = "Critical"
        });
    }

    public async Task LogApiKeyOperationAsync(string operation, string keyId, string userId, bool success)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = operation,
            Type = "ApiKeyOperation",
            ResourceId = keyId,
            UserId = userId,
            Success = success,
            Description = $"API key operation: {operation}",
            Component = "SentinelDesktop",
            ComplianceLevel = "FIPS140-3",
            IsImmutable = true,
            RequiresBlockchainAnchor = true,
            AuditCategory = "ApiKeyOperation",
            RiskLevel = "High"
        });
    }

    public async Task<List<ActivityLogEntry>> GetAuditTrailAsync(DateTime fromDate, DateTime toDate, string? userId = null, string? resourceType = null)
    {
        var filteredLogs = _auditLogs.AsQueryable();
        
        filteredLogs = filteredLogs.Where(l => l.Timestamp >= fromDate && l.Timestamp <= toDate);
        
        if (!string.IsNullOrEmpty(userId))
            filteredLogs = filteredLogs.Where(l => l.UserId == userId);
        
        if (!string.IsNullOrEmpty(resourceType))
            filteredLogs = filteredLogs.Where(l => l.Type == resourceType);
        
        return await Task.FromResult(filteredLogs.OrderByDescending(l => l.Timestamp).ToList());
    }

    public async Task<bool> ValidateAuditIntegrityAsync(IEnumerable<ActivityLogEntry> entries, byte[] expectedHash)
    {
        var computedHash = await ComputeBlockchainAnchorHashAsync(entries);
        return computedHash.SequenceEqual(expectedHash);
    }

    public async Task<List<ActivityLogEntry>> GetCrossComponentAuditTrailAsync(DateTime fromDate, DateTime toDate)
    {
        return await GetAuditTrailAsync(fromDate, toDate);
    }

    public async Task LogSystemEventAsync(string component, string eventType, string description, bool success)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = eventType,
            Type = "SystemEvent",
            ResourceId = component,
            UserId = "system",
            Success = success,
            Description = description,
            Component = component,
            ComplianceLevel = "FIPS140-3",
            IsImmutable = true,
            RequiresBlockchainAnchor = false,
            AuditCategory = "SystemEvent",
            RiskLevel = "Medium"
        });
    }

    public async Task LogAsync(string eventType, string description, string userId)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = eventType,
            Type = "GeneralEvent",
            ResourceId = "DesktopApplication",
            UserId = userId,
            Success = true,
            Description = description,
            Component = "SentinelDesktop",
            ComplianceLevel = "FIPS140-3",
            IsImmutable = true,
            RequiresBlockchainAnchor = false,
            AuditCategory = "GeneralEvent",
            RiskLevel = "Low"
        });
    }
}
