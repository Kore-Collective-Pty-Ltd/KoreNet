using System.Text.Json;
using Common.Fabric.Audit;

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
        private static readonly List<SsoAuditLogEntry> _inMemoryLogs = new();
        private static readonly object _lockObject = new();

        public SsoAuditLogService(
            IAuditTrail auditTrail,
            ILogger<SsoAuditLogService> logger)
        {
            _auditTrail = auditTrail;
            _logger = logger;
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
                    Id = Guid.NewGuid().ToString(),
                    Timestamp = DateTime.UtcNow,
                    Email = email,
                    EventType = eventType,
                    EventCategory = "authentication",
                    Success = success,
                    ErrorMessage = errorMessage,
                    IpAddress = ipAddress ?? "unknown",
                    Metadata = metadata ?? new Dictionary<string, object>()
                };

                lock (_lockObject)
                {
                    _inMemoryLogs.Add(logEntry);
                    if (_inMemoryLogs.Count > 10000)
                    {
                        _inMemoryLogs.RemoveRange(0, 1000);
                    }
                }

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

                await _auditTrail.RecordAsync(
                    operation: $"SSO_{eventType}",
                    entityType: "AzureAdAuthentication",
                    entityId: email,
                    actor: email,
                    data: auditData
                );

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
                    Id = Guid.NewGuid().ToString(),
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

                lock (_lockObject)
                {
                    _inMemoryLogs.Add(logEntry);
                    if (_inMemoryLogs.Count > 10000)
                    {
                        _inMemoryLogs.RemoveRange(0, 1000);
                    }
                }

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

                await _auditTrail.RecordAsync(
                    operation: $"SSO_{transactionType}",
                    entityType: "Transaction",
                    entityId: transactionId,
                    actor: email,
                    data: auditData
                );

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

        public Task<List<SsoAuditLogEntry>> GetUserAuditLogsAsync(string email, int limit = 100)
        {
            lock (_lockObject)
            {
                var logs = _inMemoryLogs
                    .Where(log => log.Email.Equals(email, StringComparison.OrdinalIgnoreCase))
                    .OrderByDescending(log => log.Timestamp)
                    .Take(limit)
                    .ToList();

                return Task.FromResult(logs);
            }
        }

        public Task<List<SsoAuditLogEntry>> GetRecentAuditLogsAsync(int limit = 100)
        {
            lock (_lockObject)
            {
                var logs = _inMemoryLogs
                    .OrderByDescending(log => log.Timestamp)
                    .Take(limit)
                    .ToList();

                return Task.FromResult(logs);
            }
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
