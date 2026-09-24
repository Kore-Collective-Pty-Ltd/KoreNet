using System.Text.Json;
using Microsoft.Extensions.Caching.Distributed;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface ISsoAuditLogService
    {
        Task LogAuthenticationEventAsync(
            string email,
            string eventType,
            bool success,
            string? errorMessage = null,
            string? ipAddress = null,
            Dictionary<string, object>? metadata = null);

        Task LogTransactionEventAsync(
            string email,
            string transactionType,
            string transactionId,
            decimal? amount = null,
            string? currency = null,
            Dictionary<string, object>? metadata = null);

        Task<List<SsoAuditLogEntry>> GetUserAuditLogsAsync(string email, int limit = 100);
        Task<List<SsoAuditLogEntry>> GetRecentAuditLogsAsync(int limit = 100);
    }

    public class SsoAuditLogService : ISsoAuditLogService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<SsoAuditLogService> _logger;
        private readonly IDistributedCache _cache;
        private const int MaxEntriesPerBucket = 1000;
        private static readonly DistributedCacheEntryOptions LogTtlOptions = new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(90) };
        private static readonly JsonSerializerOptions _jsonOpts = new() { PropertyNameCaseInsensitive = true };

        public SsoAuditLogService(
            IAuditTrail auditTrail,
            ILogger<SsoAuditLogService> logger,
            IDistributedCache cache)
        {
            _auditTrail = auditTrail;
            _logger = logger;
            _cache = cache;
        }

        public async Task LogAuthenticationEventAsync(
            string email,
            string eventType,
            bool success,
            string? errorMessage = null,
            string? ipAddress = null,
            Dictionary<string, object>? metadata = null)
        {
            try
            {
                var logEntry = new SsoAuditLogEntry
                {
                    Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}",
                    Timestamp = DateTime.UtcNow,
                    Email = email,
                    EventType = eventType,
                    EventCategory = "authentication",
                    Success = success,
                    ErrorMessage = errorMessage,
                    IpAddress = ipAddress ?? "unknown",
                    Metadata = metadata ?? new Dictionary<string, object>()
                };

                await AppendLogEntryAsync(email, logEntry);

                var auditData = new Dictionary<string, object>
                {
                    ["email"] = email,
                    ["eventType"] = eventType,
                    ["success"] = success,
                    ["ipAddress"] = ipAddress ?? "unknown",
                    ["errorMessage"] = errorMessage ?? ""
                };

                if (metadata != null)
                {
                    foreach (var kvp in metadata)
                    {
                        auditData[$"metadata_{kvp.Key}"] = kvp.Value;
                    }
                }

                await _auditTrail.LogAsync($"SSO_{eventType}", auditData);

                var statusEmoji = success ? "✅" : "❌";
                _logger.LogInformation(
                    "{StatusEmoji} SSO Audit: {EventType} for {Email} from {IpAddress} - Success: {Success}",
                    statusEmoji, eventType, email, ipAddress ?? "unknown", success
                );

                if (!success && !string.IsNullOrEmpty(errorMessage))
                {
                    _logger.LogWarning(
                        "SSO Authentication failed for {Email}: {ErrorMessage}",
                        email, errorMessage
                    );
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to log SSO authentication event for {Email}", email);
            }
        }

        public async Task LogTransactionEventAsync(
            string email,
            string transactionType,
            string transactionId,
            decimal? amount = null,
            string? currency = null,
            Dictionary<string, object>? metadata = null)
        {
            try
            {
                var logEntry = new SsoAuditLogEntry
                {
                    Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}",
                    Timestamp = DateTime.UtcNow,
                    Email = email,
                    EventType = transactionType,
                    EventCategory = "transaction",
                    Success = true,
                    TransactionId = transactionId,
                    Amount = amount,
                    Currency = currency,
                    Metadata = metadata ?? new Dictionary<string, object>()
                };

                await AppendLogEntryAsync(email, logEntry);

                var auditData = new Dictionary<string, object>
                {
                    ["email"] = email,
                    ["transactionType"] = transactionType,
                    ["transactionId"] = transactionId,
                    ["amount"] = amount?.ToString("F2") ?? "N/A",
                    ["currency"] = currency ?? "N/A"
                };

                if (metadata != null)
                {
                    foreach (var kvp in metadata)
                    {
                        auditData[$"metadata_{kvp.Key}"] = kvp.Value;
                    }
                }

                await _auditTrail.LogAsync($"SSO_{transactionType}", auditData);

                _logger.LogInformation(
                    "💰 SSO Transaction Audit: {TransactionType} {TransactionId} by {Email} - Amount: {Amount} {Currency}",
                    transactionType, transactionId, email, amount?.ToString("N2") ?? "N/A", currency ?? "N/A"
                );
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, 
                    "Failed to log SSO transaction event for {Email}, Transaction: {TransactionId}", 
                    email, transactionId
                );
            }
        }

        public async Task<List<SsoAuditLogEntry>> GetUserAuditLogsAsync(string email, int limit = 100)
        {
            var json = await _cache.GetStringAsync($"ssoaudit:user:{email}");
            if (json == null) return new List<SsoAuditLogEntry>();
            var entries = JsonSerializer.Deserialize<List<SsoAuditLogEntry>>(json, _jsonOpts) ?? new List<SsoAuditLogEntry>();
            return entries.OrderByDescending(e => e.Timestamp).Take(limit).ToList();
        }

        public async Task<List<SsoAuditLogEntry>> GetRecentAuditLogsAsync(int limit = 100)
        {
            var json = await _cache.GetStringAsync("ssoaudit:recent");
            if (json == null) return new List<SsoAuditLogEntry>();
            var entries = JsonSerializer.Deserialize<List<SsoAuditLogEntry>>(json, _jsonOpts) ?? new List<SsoAuditLogEntry>();
            return entries.OrderByDescending(e => e.Timestamp).Take(limit).ToList();
        }

        private async Task AppendLogEntryAsync(string email, SsoAuditLogEntry entry)
        {
            var userKey = $"ssoaudit:user:{email}";
            var userJson = await _cache.GetStringAsync(userKey);
            var userEntries = userJson != null
                ? JsonSerializer.Deserialize<List<SsoAuditLogEntry>>(userJson, _jsonOpts) ?? new List<SsoAuditLogEntry>()
                : new List<SsoAuditLogEntry>();
            userEntries.Add(entry);
            if (userEntries.Count > MaxEntriesPerBucket)
                userEntries = userEntries.Skip(userEntries.Count - MaxEntriesPerBucket).ToList();
            await _cache.SetStringAsync(userKey, JsonSerializer.Serialize(userEntries), LogTtlOptions);

            const string recentKey = "ssoaudit:recent";
            var recentJson = await _cache.GetStringAsync(recentKey);
            var recentEntries = recentJson != null
                ? JsonSerializer.Deserialize<List<SsoAuditLogEntry>>(recentJson, _jsonOpts) ?? new List<SsoAuditLogEntry>()
                : new List<SsoAuditLogEntry>();
            recentEntries.Add(entry);
            if (recentEntries.Count > MaxEntriesPerBucket)
                recentEntries = recentEntries.Skip(recentEntries.Count - MaxEntriesPerBucket).ToList();
            await _cache.SetStringAsync(recentKey, JsonSerializer.Serialize(recentEntries), LogTtlOptions);
        }
    }

    public class SsoAuditLogEntry
    {
        public string Id { get; set; } = "";
        public DateTime Timestamp { get; set; }
        public string Email { get; set; } = "";
        public string EventType { get; set; } = "";
        public string EventCategory { get; set; } = "";
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string IpAddress { get; set; } = "";
        public string? TransactionId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }
}
