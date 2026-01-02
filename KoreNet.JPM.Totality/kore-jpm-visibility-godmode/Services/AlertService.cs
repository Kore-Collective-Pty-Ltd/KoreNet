using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.JPM.VisibilityGodMode.Services
{
    public interface IAlertService
    {
        Task<Alert> CreateAlertAsync(CreateAlertRequest request, CancellationToken ct = default);
        Task<Alert?> GetAlertAsync(string alertId, CancellationToken ct = default);
        Task<List<Alert>> GetActiveAlertsAsync(string? userId = null, CancellationToken ct = default);
        Task<bool> AcknowledgeAlertAsync(string alertId, string userId, CancellationToken ct = default);
        Task<bool> ResolveAlertAsync(string alertId, string resolution, CancellationToken ct = default);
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
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Creating alert {AlertId}: {Title}", alertId, request.Title);

            try
            {
                var alert = new Alert
                {
                    AlertId = alertId,
                    Title = request.Title,
                    Description = request.Description,
                    Severity = request.Severity,
                    Category = request.Category,
                    Source = request.Source,
                    Status = "ACTIVE",
                    CreatedAt = DateTime.UtcNow
                };

                await _db.StringSetAsync(
                    $"alert:{alertId}",
                    JsonSerializer.Serialize(alert),
                    TimeSpan.FromDays(30));

                await _db.SetAddAsync("alerts:active", alertId);

                return alert;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create alert {AlertId}", alertId);
                return new Alert
                {
                    AlertId = alertId,
                    Title = request.Title,
                    Status = "FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<Alert?> GetAlertAsync(string alertId, CancellationToken ct = default)
        {
            try
            {
                var data = await _db.StringGetAsync($"alert:{alertId}");
                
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
                var alertIds = await _db.SetMembersAsync("alerts:active");
                var alerts = new List<Alert>();

                foreach (var alertId in alertIds)
                {
                    var alert = await GetAlertAsync(alertId!, ct);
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
                return new List<Alert>();
            }
        }

        public async Task<bool> AcknowledgeAlertAsync(string alertId, string userId, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Acknowledging alert {AlertId} by user {UserId}", alertId, userId);
                
                var alert = await GetAlertAsync(alertId, ct);
                if (alert == null)
                    return false;

                alert.Status = "ACKNOWLEDGED";
                alert.AcknowledgedBy = userId;
                alert.AcknowledgedAt = DateTime.UtcNow;

                await _db.StringSetAsync($"alert:{alertId}", JsonSerializer.Serialize(alert));
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to acknowledge alert {AlertId}", alertId);
                return false;
            }
        }

        public async Task<bool> ResolveAlertAsync(string alertId, string resolution, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Resolving alert {AlertId}", alertId);
                
                var alert = await GetAlertAsync(alertId, ct);
                if (alert == null)
                    return false;

                alert.Status = "RESOLVED";
                alert.Resolution = resolution;
                alert.ResolvedAt = DateTime.UtcNow;

                await _db.StringSetAsync($"alert:{alertId}", JsonSerializer.Serialize(alert));
                await _db.SetRemoveAsync("alerts:active", alertId);
                await _db.SetAddAsync("alerts:resolved", alertId);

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
        public string Title { get; set; } = string.Empty;
        public string? Description { get; set; }
        public string Severity { get; set; } = "INFO";
        public string? Category { get; set; }
        public string? Source { get; set; }
        public string Status { get; set; } = "ACTIVE";
        public DateTime CreatedAt { get; set; }
        public string? AcknowledgedBy { get; set; }
        public DateTime? AcknowledgedAt { get; set; }
        public string? Resolution { get; set; }
        public DateTime? ResolvedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CreateAlertRequest
    {
        public string Title { get; set; } = string.Empty;
        public string? Description { get; set; }
        public string Severity { get; set; } = "INFO";
        public string? Category { get; set; }
        public string? Source { get; set; }
    }
}
