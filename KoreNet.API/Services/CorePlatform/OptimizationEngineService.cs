using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IOptimizationEngineService
    {
        Task<OptimizationRecommendationEntity> CreateRecommendationAsync(string tenantId, string category, string title, string description, string impact, string effort, int priority);
        Task<OptimizationRecommendationEntity> ResolveRecommendationAsync(string recommendationId);
        Task<OptimizationRecommendationEntity[]> GetRecommendationsAsync(string tenantId, string? category = null, string? status = null);
        Task<object> RunAnalysisAsync(string tenantId);
        Task<object> GetOptimizationDashboardAsync(string tenantId);
    }

    public class OptimizationEngineService : IOptimizationEngineService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<OptimizationEngineService> _logger;

        public OptimizationEngineService(FabricDbContext db, ILogger<OptimizationEngineService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<OptimizationRecommendationEntity> CreateRecommendationAsync(string tenantId, string category, string title, string description, string impact, string effort, int priority)
        {
            var rec = new OptimizationRecommendationEntity
            {
                RecommendationId = $"OPT-{Guid.NewGuid():N}"[..32],
                TenantId = tenantId,
                Category = category,
                Title = title,
                Description = description,
                Impact = impact,
                Effort = effort,
                Priority = priority,
                Metrics = JsonSerializer.Serialize(new { detectedAt = DateTime.UtcNow, category, impact }),
                CongestionForecast = "{}",
                AuditHash = ComputeHash(tenantId, title)
            };
            _db.Set<OptimizationRecommendationEntity>().Add(rec);
            await _db.SaveChangesAsync();
            return rec;
        }

        public async Task<OptimizationRecommendationEntity> ResolveRecommendationAsync(string recommendationId)
        {
            var rec = await _db.Set<OptimizationRecommendationEntity>().FindAsync(recommendationId)
                ?? throw new InvalidOperationException($"Recommendation {recommendationId} not found");
            rec.Status = "resolved";
            rec.ResolvedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();
            return rec;
        }

        public async Task<OptimizationRecommendationEntity[]> GetRecommendationsAsync(string tenantId, string? category = null, string? status = null)
        {
            var query = _db.Set<OptimizationRecommendationEntity>().Where(r => r.TenantId == tenantId);
            if (!string.IsNullOrEmpty(category)) query = query.Where(r => r.Category == category);
            if (!string.IsNullOrEmpty(status)) query = query.Where(r => r.Status == status);
            return await query.OrderBy(r => r.Priority).ToArrayAsync();
        }

        public async Task<object> RunAnalysisAsync(string tenantId)
        {
            var railCount = await _db.Set<RailProvisionEntity>().CountAsync(r => r.TenantId == tenantId);
            var moduleCount = await _db.Set<ModuleRegistrationEntity>().CountAsync(m => m.TenantId == tenantId);
            var sloBreaches = await _db.Set<SreSloDefinitionEntity>().CountAsync(s => s.TenantId == tenantId && s.Status == "breached");

            var recommendations = new System.Collections.Generic.List<OptimizationRecommendationEntity>();

            if (sloBreaches > 0)
            {
                var rec = await CreateRecommendationAsync(tenantId, "performance", "SLO breaches detected", $"{sloBreaches} SLO definitions are in breached state", "high", "medium", 1);
                recommendations.Add(rec);
            }

            if (railCount > 5)
            {
                var rec = await CreateRecommendationAsync(tenantId, "routing", "Rail consolidation opportunity", $"Tenant has {railCount} rails - consider consolidating for efficiency", "medium", "high", 3);
                recommendations.Add(rec);
            }

            var congestionForecast = JsonSerializer.Serialize(new
            {
                nextHour = "normal",
                next24h = railCount > 3 ? "elevated" : "normal",
                next7d = "normal",
                railCount,
                moduleCount
            });

            return new { tenantId, recommendations = recommendations.Select(r => new { r.RecommendationId, r.Category, r.Title, r.Impact, r.Priority }).ToArray(), congestionForecast };
        }

        public async Task<object> GetOptimizationDashboardAsync(string tenantId)
        {
            var total = await _db.Set<OptimizationRecommendationEntity>().CountAsync(r => r.TenantId == tenantId);
            var pending = await _db.Set<OptimizationRecommendationEntity>().CountAsync(r => r.TenantId == tenantId && r.Status == "pending");
            var resolved = await _db.Set<OptimizationRecommendationEntity>().CountAsync(r => r.TenantId == tenantId && r.Status == "resolved");
            var byCategory = await _db.Set<OptimizationRecommendationEntity>().Where(r => r.TenantId == tenantId && r.Status == "pending").GroupBy(r => r.Category).Select(g => new { category = g.Key, count = g.Count() }).ToArrayAsync();
            return new { totalRecommendations = total, pendingCount = pending, resolvedCount = resolved, byCategory };
        }

        private static string ComputeHash(string tenantId, string title)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{tenantId}:{title}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
