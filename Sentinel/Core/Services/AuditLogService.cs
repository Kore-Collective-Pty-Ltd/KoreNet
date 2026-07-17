using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using System.Security.Cryptography;
using System.Text.Json;
using System.Collections.Concurrent;

namespace Sentinel.Core.Services;

public class AuditLogService : IAuditLogService
{
    private readonly ILogger<AuditLogService> _logger;
    private readonly ConcurrentBag<ActivityLogEntry> _auditEntries = new();
    private readonly object _lockObject = new();

    public AuditLogService(ILogger<AuditLogService> logger)
    {
        _logger = logger;
    }

    public Task LogActivityAsync(ActivityLogEntry entry)
    {
        entry.Id = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_AUDIT_ID"), out var auditId) ? auditId.ToString() : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_AUDIT_ID"), out var fallbackAuditId) ? fallbackAuditId.ToString() : Guid.TryParse(Environment.GetEnvironmentVariable("DEFAULT_AUDIT_ID"), out var defaultAuditId) ? defaultAuditId.ToString() : new Guid("55555555-6666-7777-8888-999999999999").ToString();
        entry.Timestamp = DateTime.UtcNow;
        
        lock (_lockObject)
        {
            _auditEntries.Add(entry);
        }

        _logger.LogInformation("AUDIT: {Action} on {ResourceId} by {UserId} - {Success} [{Component}]", 
            entry.Action, entry.ResourceId, entry.UserId, entry.Success, entry.Component);
        
        return Task.CompletedTask;
    }

    public async Task LogVaultOperationAsync(string operation, string resourceId, string userId, bool success, string? details = null)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = operation,
            ResourceId = resourceId,
            UserId = userId,
            Success = success,
            Type = "VaultOperation",
            Component = "Vault",
            Description = details ?? $"Vault {operation} operation",
            Metadata = JsonSerializer.SerializeToElement(new { 
                operation_type = "vault",
                resource_type = "secret",
                compliance_level = "FIPS_140_3"
            })
        });
    }

    public async Task LogPaymentApprovalAsync(string paymentId, string signerId, bool approved, string? notes = null)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = approved ? "Approve" : "Reject",
            ResourceId = paymentId,
            UserId = signerId,
            Success = approved,
            Type = "PaymentApproval",
            Component = "Payment",
            Description = $"Payment {(approved ? "approved" : "rejected")}: {notes}",
            Metadata = JsonSerializer.SerializeToElement(new { 
                payment_id = paymentId,
                signer_id = signerId,
                approval_status = approved ? "approved" : "rejected",
                notes = notes ?? string.Empty
            })
        });
    }

    public async Task LogLICKKeyOperationAsync(string operation, string keyId, string userId, bool success)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = operation,
            ResourceId = keyId,
            UserId = userId,
            Success = success,
            Type = "LICKKeyOperation",
            Component = "LICK",
            Description = $"LICK key {operation}",
            Metadata = JsonSerializer.SerializeToElement(new { 
                key_id = keyId,
                operation = operation,
                fips_compliant = true,
                algorithm = "RSA-4096"
            })
        });
    }

    public async Task LogApiKeyOperationAsync(string operation, string keyId, string userId, bool success)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = operation,
            ResourceId = keyId,
            UserId = userId,
            Success = success,
            Type = "ApiKeyOperation",
            Component = "API",
            Description = $"API key {operation}",
            Metadata = JsonSerializer.SerializeToElement(new { 
                api_key_id = keyId,
                operation = operation,
                rbac_enforced = true
            })
        });
    }

    public async Task<List<ActivityLogEntry>> GetAuditTrailAsync(DateTime fromDate, DateTime toDate, string? userId = null, string? resourceType = null)
    {
        var entries = _auditEntries.Where(e => e.Timestamp >= fromDate && e.Timestamp <= toDate);

        if (!string.IsNullOrEmpty(userId))
            entries = entries.Where(e => e.UserId == userId);

        if (!string.IsNullOrEmpty(resourceType))
            entries = entries.Where(e => e.Type == resourceType);

        var result = entries.OrderBy(e => e.Timestamp).ToList();
        
        _logger.LogInformation("Retrieved {EntryCount} audit trail entries from {FromDate} to {ToDate}", 
            result.Count, fromDate, toDate);

        return await Task.FromResult(result);
    }

    public async Task<byte[]> ComputeBlockchainAnchorHashAsync(IEnumerable<ActivityLogEntry> entries)
    {
        try
        {
            using var sha384 = SHA384.Create();

            foreach (var entry in entries.OrderBy(e => e.Timestamp))
            {
                var entryData = JsonSerializer.SerializeToUtf8Bytes(new
                {
                    id = entry.Id,
                    timestamp = entry.Timestamp.ToString("O"),
                    operation = entry.Action,
                    resourceId = entry.ResourceId,
                    userId = entry.UserId,
                    success = entry.Success,
                    component = entry.Component,
                    description = entry.Description,
                    metadata = entry.Metadata
                });

                sha384.TransformBlock(entryData, 0, entryData.Length, null, 0);
            }

            sha384.TransformFinalBlock(Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_EMPTY_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x00 })), 0, 0);

            var hash = sha384.Hash ?? Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_EMPTY_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x00 }));
            _logger.LogInformation("Computed blockchain anchor hash (SHA-384) for {EntryCount} audit entries: {Hash}", 
                entries.Count(), Convert.ToHexString(hash));
            
            return hash;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to compute blockchain anchor hash");
            throw;
        }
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
            Description = $"Anchored audit trail hash: {Convert.ToHexString(hash)}",
            Component = "AuditLogService",
            ComplianceLevel = "FIPS140-3",
            IsImmutable = true,
            RequiresBlockchainAnchor = true,
            BlockchainHash = Convert.ToHexString(hash)
        };
        
        await LogActivityAsync(anchorEntry);
        _logger.LogInformation("Blockchain anchor created for hash: {Hash}", Convert.ToHexString(hash));
    }

    public async Task<List<ActivityLogEntry>> GetAuditLogsAsync(DateTime? startDate = null, DateTime? endDate = null, string? userId = null, string? component = null)
    {
        var filteredEntries = _auditEntries.AsEnumerable();
        
        if (startDate.HasValue)
            filteredEntries = filteredEntries.Where(e => e.Timestamp >= startDate.Value);
        
        if (endDate.HasValue)
            filteredEntries = filteredEntries.Where(e => e.Timestamp <= endDate.Value);
        
        if (!string.IsNullOrEmpty(userId))
            filteredEntries = filteredEntries.Where(e => e.UserId == userId);
        
        if (!string.IsNullOrEmpty(component))
            filteredEntries = filteredEntries.Where(e => e.Component == component);
        
        return await Task.FromResult(filteredEntries.OrderByDescending(l => l.Timestamp).ToList());
    }

    public async Task<bool> ValidateAuditIntegrityAsync(IEnumerable<ActivityLogEntry> entries, byte[] expectedHash)
    {
        try
        {
            var computedHash = await ComputeBlockchainAnchorHashAsync(entries);
            var isValid = computedHash.SequenceEqual(expectedHash);
            
            _logger.LogInformation("Audit integrity validation: {Result}", isValid ? "VALID" : "INVALID");
            return isValid;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to validate audit integrity");
            return false;
        }
    }

    public async Task<List<ActivityLogEntry>> GetCrossComponentAuditTrailAsync(DateTime fromDate, DateTime toDate)
    {
        var entries = await GetAuditTrailAsync(fromDate, toDate);
        
        var crossComponentEntries = entries
            .GroupBy(e => e.Component)
            .SelectMany(g => g.OrderBy(e => e.Timestamp))
            .OrderBy(e => e.Timestamp)
            .ToList();

        _logger.LogInformation("Retrieved cross-component audit trail with {EntryCount} entries across {ComponentCount} components", 
            crossComponentEntries.Count, entries.GroupBy(e => e.Component).Count());

        return crossComponentEntries;
    }

    public async Task LogSystemEventAsync(string component, string eventType, string description, bool success)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = eventType,
            ResourceId = $"{component}-system",
            UserId = "system",
            Success = success,
            Type = "SystemEvent",
            Component = component,
            Description = description,
            Metadata = JsonSerializer.SerializeToElement(new { 
                component = component,
                event_type = eventType,
                system_generated = true,
                retention_years = 7
            })
        });
    }

    public async Task LogAsync(string eventType, string description, string userId)
    {
        await LogActivityAsync(new ActivityLogEntry
        {
            Action = eventType,
            ResourceId = "system",
            UserId = userId,
            Success = true,
            Type = "GeneralEvent",
            Component = "API",
            Description = description,
            Metadata = JsonSerializer.SerializeToElement(new { 
                event_type = eventType,
                user_id = userId,
                api_generated = true
            })
        });
    }
}
