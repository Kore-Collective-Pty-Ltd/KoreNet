using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using System.Security.Cryptography;

namespace KoreNet.JPM.VisibilityGodMode.Services
{
    public interface IAlertService
    {
        Task<Alert> CreateAlertAsync(CreateAlertRequest request, CancellationToken ct = default);
        Task<Alert?> GetAlertAsync(string alertId, CancellationToken ct = default);
        Task<List<Alert>> GetActiveAlertsAsync(string? userId = null, CancellationToken ct = default);
        Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy, CancellationToken ct = default);
        Task<bool> ResolveAlertAsync(string alertId, string resolution, string resolvedBy, CancellationToken ct = default);
    }

    public class AlertService : IAlertService
    {
        private readonly IConnectionMultiplexer _redis;
        private readonly ILogger<AlertService> _logger;
        private readonly IDatabase _db;

        public AlertService(IConnectionMultiplexer redis, ILogger<AlertService> logger)
        {
            _redis = redis;
            _logger = logger;
            _db = redis.GetDatabase();
        }

        public async Task<Alert> CreateAlertAsync(CreateAlertRequest request, CancellationToken ct = default)
        {
            try
            {
                var alertId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();
                _logger.LogInformation("Creating alert {AlertId} of type {AlertType}", alertId, request.AlertType);
                
                var alert = new Alert
                {
                    AlertId = alertId,
                    AlertType = request.AlertType,
                    Severity = request.Severity,
                    Title = request.Title,
                    Message = request.Message,
                    TransactionId = request.TransactionId,
                    CreatedAt = DateTime.UtcNow,
                    Status = "ACTIVE"
                };

                var key = $"alert:{alertId}";
                await _db.StringSetAsync(key, JsonSerializer.Serialize(alert), TimeSpan.FromDays(30));
                
                // Add to active alerts list
                var activeKey = "alerts:active";
                await _db.ListLeftPushAsync(activeKey, alertId);

                return alert;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create alert");
                return new Alert
                {
                    AlertType = request.AlertType,
                    Status = "FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<Alert?> GetAlertAsync(string alertId, CancellationToken ct = default)
        {
            try
            {
                var key = $"alert:{alertId}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                    return null;

                return JsonSerializer.Deserialize<Alert>(data!);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get alert {AlertId}", alertId);
                return null;
            }
        }

        public async Task<List<Alert>> GetActiveAlertsAsync(string? userId = null, CancellationToken ct = default)
        {
            try
            {
                var activeKey = "alerts:active";
                var alertIds = await _db.ListRangeAsync(activeKey, 0, 100);
                var alerts = new List<Alert>();

                foreach (var id in alertIds)
                {
                    var alert = await GetAlertAsync(id.ToString(), ct);
                    if (alert != null && alert.Status == "ACTIVE")
                    {
                        alerts.Add(alert);
                    }
                }

                return alerts;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get active alerts");
                return new List<Alert>(); // Production: empty list return
            }
        }

        public async Task<bool> AcknowledgeAlertAsync(string alertId, string acknowledgedBy, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Acknowledging alert {AlertId} by {AcknowledgedBy}", alertId, acknowledgedBy);
                
                var alert = await GetAlertAsync(alertId, ct);
                if (alert == null)
                    return false;

                alert.Status = "ACKNOWLEDGED";
                alert.AcknowledgedAt = DateTime.UtcNow;
                alert.AcknowledgedBy = acknowledgedBy;

                var key = $"alert:{alertId}";
                await _db.StringSetAsync(key, JsonSerializer.Serialize(alert), TimeSpan.FromDays(30));
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to acknowledge alert {AlertId}", alertId);
                return false;
            }
        }

        public async Task<bool> ResolveAlertAsync(string alertId, string resolution, string resolvedBy, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Resolving alert {AlertId} by {ResolvedBy}", alertId, resolvedBy);
                
                var alert = await GetAlertAsync(alertId, ct);
                if (alert == null)
                    return false;

                alert.Status = "RESOLVED";
                alert.ResolvedAt = DateTime.UtcNow;
                alert.ResolvedBy = resolvedBy;
                alert.Resolution = resolution;

                var key = $"alert:{alertId}";
                await _db.StringSetAsync(key, JsonSerializer.Serialize(alert), TimeSpan.FromDays(30));
                
                // Remove from active alerts
                var activeKey = "alerts:active";
                await _db.ListRemoveAsync(activeKey, alertId);

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to resolve alert {AlertId}", alertId);
                return false;
            }
        }
    }

    public class Alert
    {
        public string AlertId { get; set; } = string.Empty;
        public string AlertType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public DateTime CreatedAt { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime? AcknowledgedAt { get; set; }
        public string? AcknowledgedBy { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string? ResolvedBy { get; set; }
        public string? Resolution { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CreateAlertRequest
    {
        public string AlertType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
    }
}
