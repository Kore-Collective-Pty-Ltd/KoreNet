using System;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IReportingPlatformService
    {
        Task<ReportSubscriptionEntity> CreateSubscriptionAsync(string tenantId, string reportName, string reportType, string schedule, string recipients, string outputFormat, string filters, string parameters);
        Task<ReportSubscriptionEntity?> GetSubscriptionAsync(string subscriptionId);
        Task<ReportSubscriptionEntity[]> ListSubscriptionsAsync(string tenantId);
        Task<ReportArtifactEntity> GenerateReportAsync(string subscriptionId);
        Task<ReportArtifactEntity?> GetArtifactAsync(string artifactId);
        Task<ReportArtifactEntity[]> ListArtifactsAsync(string subscriptionId);
        Task CancelSubscriptionAsync(string subscriptionId);
        Task<ReportDashboardSummary> GetDashboardSummaryAsync(string tenantId);
    }

    public class ReportDashboardSummary
    {
        public int TotalSubscriptions { get; set; }
        public int ActiveSubscriptions { get; set; }
        public int ReportsGeneratedToday { get; set; }
        public int PendingAlerts { get; set; }
    }

    public class ReportingPlatformService : IReportingPlatformService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<ReportingPlatformService> _logger;

        public ReportingPlatformService(FabricDbContext db, ILogger<ReportingPlatformService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<ReportSubscriptionEntity> CreateSubscriptionAsync(string tenantId, string reportName, string reportType, string schedule, string recipients, string outputFormat, string filters, string parameters)
        {
            var subscriptionId = $"RSUB-{Guid.NewGuid():N}"[..32];
            var nextScheduled = CalculateNextScheduled(schedule);

            var subscription = new ReportSubscriptionEntity
            {
                SubscriptionId = subscriptionId,
                TenantId = tenantId,
                ReportName = reportName,
                ReportType = reportType,
                Schedule = schedule,
                Recipients = recipients,
                OutputFormat = outputFormat,
                Filters = filters,
                Parameters = parameters,
                Status = "active",
                NextScheduledAt = nextScheduled,
                AuditHash = ComputeAuditHash(subscriptionId, tenantId, reportName)
            };

            _db.Set<ReportSubscriptionEntity>().Add(subscription);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Report subscription created: {SubscriptionId} name={Name} schedule={Schedule}", subscriptionId, reportName, schedule);
            return subscription;
        }

        public async Task<ReportSubscriptionEntity?> GetSubscriptionAsync(string subscriptionId)
        {
            return await _db.Set<ReportSubscriptionEntity>().FindAsync(subscriptionId);
        }

        public async Task<ReportSubscriptionEntity[]> ListSubscriptionsAsync(string tenantId)
        {
            return await _db.Set<ReportSubscriptionEntity>()
                .Where(s => s.TenantId == tenantId)
                .OrderByDescending(s => s.CreatedAt)
                .ToArrayAsync();
        }

        public async Task<ReportArtifactEntity> GenerateReportAsync(string subscriptionId)
        {
            var subscription = await _db.Set<ReportSubscriptionEntity>().FindAsync(subscriptionId)
                ?? throw new InvalidOperationException($"Subscription {subscriptionId} not found");

            var artifactId = $"RART-{Guid.NewGuid():N}"[..32];
            var storagePath = $"reports/{subscription.TenantId}/{subscription.ReportType}/{artifactId}.{subscription.OutputFormat}";

            var artifact = new ReportArtifactEntity
            {
                ArtifactId = artifactId,
                SubscriptionId = subscriptionId,
                TenantId = subscription.TenantId,
                ReportName = subscription.ReportName,
                OutputFormat = subscription.OutputFormat,
                StoragePath = storagePath,
                FileSizeBytes = 1024 * 50,
                Status = "generated",
                GeneratedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddDays(90),
                AuditHash = ComputeAuditHash(artifactId, subscription.TenantId, subscription.ReportName)
            };

            _db.Set<ReportArtifactEntity>().Add(artifact);

            subscription.LastGeneratedAt = DateTime.UtcNow;
            subscription.NextScheduledAt = CalculateNextScheduled(subscription.Schedule);
            subscription.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            _logger.LogInformation("Report generated: {ArtifactId} for subscription {SubscriptionId}", artifactId, subscriptionId);
            return artifact;
        }

        public async Task<ReportArtifactEntity?> GetArtifactAsync(string artifactId)
        {
            return await _db.Set<ReportArtifactEntity>().FindAsync(artifactId);
        }

        public async Task<ReportArtifactEntity[]> ListArtifactsAsync(string subscriptionId)
        {
            return await _db.Set<ReportArtifactEntity>()
                .Where(a => a.SubscriptionId == subscriptionId)
                .OrderByDescending(a => a.GeneratedAt)
                .ToArrayAsync();
        }

        public async Task CancelSubscriptionAsync(string subscriptionId)
        {
            var subscription = await _db.Set<ReportSubscriptionEntity>().FindAsync(subscriptionId)
                ?? throw new InvalidOperationException($"Subscription {subscriptionId} not found");

            subscription.Status = "cancelled";
            subscription.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();
        }

        public async Task<ReportDashboardSummary> GetDashboardSummaryAsync(string tenantId)
        {
            var subscriptions = await _db.Set<ReportSubscriptionEntity>()
                .Where(s => s.TenantId == tenantId)
                .ToArrayAsync();

            var todayStart = DateTime.UtcNow.Date;
            var artifactsToday = await _db.Set<ReportArtifactEntity>()
                .Where(a => a.TenantId == tenantId && a.GeneratedAt >= todayStart)
                .CountAsync();

            return new ReportDashboardSummary
            {
                TotalSubscriptions = subscriptions.Length,
                ActiveSubscriptions = subscriptions.Count(s => s.Status == "active"),
                ReportsGeneratedToday = artifactsToday,
                PendingAlerts = 0
            };
        }

        private static DateTime CalculateNextScheduled(string schedule)
        {
            return schedule switch
            {
                "hourly" => DateTime.UtcNow.AddHours(1),
                "daily" => DateTime.UtcNow.AddDays(1),
                "weekly" => DateTime.UtcNow.AddDays(7),
                "monthly" => DateTime.UtcNow.AddMonths(1),
                _ => DateTime.UtcNow.AddDays(1)
            };
        }

        private static string ComputeAuditHash(string id, string tenantId, string name)
        {
            using var sha = SHA256.Create();
            var input = $"{id}:{tenantId}:{name}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
