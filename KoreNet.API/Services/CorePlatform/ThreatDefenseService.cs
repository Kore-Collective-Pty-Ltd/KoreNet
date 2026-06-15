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
    public interface IThreatDefenseService
    {
        Task<ThreatDefenseEventEntity> RecordThreatAsync(string tenantId, string threatType, string severity, string sourceIp, string requestPath, string payloadSignature, string nonce, string details, string action);
        Task<ThreatDefenseEventEntity[]> GetThreatsAsync(string tenantId, string? threatType = null, int limit = 100);
        Task<bool> ValidatePayloadSignatureAsync(string payload, string signature, string timestamp);
        Task<bool> ValidateNonceAsync(string nonce);
        Task<object> GetThreatDashboardAsync(string tenantId);
    }

    public class ThreatDefenseService : IThreatDefenseService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<ThreatDefenseService> _logger;

        public ThreatDefenseService(FabricDbContext db, ILogger<ThreatDefenseService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<ThreatDefenseEventEntity> RecordThreatAsync(string tenantId, string threatType, string severity, string sourceIp, string requestPath, string payloadSignature, string nonce, string details, string action)
        {
            var threat = new ThreatDefenseEventEntity
            {
                TenantId = tenantId,
                ThreatType = threatType,
                Severity = severity,
                SourceIp = sourceIp,
                RequestPath = requestPath,
                PayloadSignature = payloadSignature,
                Nonce = nonce,
                ThreatDetails = details,
                Action = action,
                CircuitBreakerTripped = severity == "critical",
                AuditHash = ComputeHash(tenantId, threatType)
            };
            _db.Set<ThreatDefenseEventEntity>().Add(threat);
            await _db.SaveChangesAsync();
            if (severity == "critical")
                _logger.LogCritical("Critical threat detected: {ThreatType} from {SourceIp} - circuit breaker tripped", threatType, sourceIp);
            return threat;
        }

        public async Task<ThreatDefenseEventEntity[]> GetThreatsAsync(string tenantId, string? threatType = null, int limit = 100)
        {
            var query = _db.Set<ThreatDefenseEventEntity>().Where(t => t.TenantId == tenantId);
            if (!string.IsNullOrEmpty(threatType)) query = query.Where(t => t.ThreatType == threatType);
            return await query.OrderByDescending(t => t.DetectedAt).Take(limit).ToArrayAsync();
        }

        public Task<bool> ValidatePayloadSignatureAsync(string payload, string signature, string timestamp)
        {
            if (string.IsNullOrEmpty(payload) || string.IsNullOrEmpty(signature) || string.IsNullOrEmpty(timestamp))
                return Task.FromResult(false);
            if (!DateTime.TryParse(timestamp, out var ts) || Math.Abs((DateTime.UtcNow - ts).TotalMinutes) > 5)
                return Task.FromResult(false);
            using var sha = System.Security.Cryptography.SHA256.Create();
            var expected = Convert.ToHexString(sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes($"{payload}\n{timestamp}")));
            return Task.FromResult(string.Equals(expected, signature, StringComparison.OrdinalIgnoreCase));
        }

        public async Task<bool> ValidateNonceAsync(string nonce)
        {
            if (string.IsNullOrEmpty(nonce)) return false;
            var exists = await _db.Set<ThreatDefenseEventEntity>().AnyAsync(t => t.Nonce == nonce);
            return !exists;
        }

        public async Task<object> GetThreatDashboardAsync(string tenantId)
        {
            var total = await _db.Set<ThreatDefenseEventEntity>().CountAsync(t => t.TenantId == tenantId);
            var blocked = await _db.Set<ThreatDefenseEventEntity>().CountAsync(t => t.TenantId == tenantId && t.Action == "blocked");
            var circuitBreakers = await _db.Set<ThreatDefenseEventEntity>().CountAsync(t => t.TenantId == tenantId && t.CircuitBreakerTripped);
            var byType = await _db.Set<ThreatDefenseEventEntity>().Where(t => t.TenantId == tenantId).GroupBy(t => t.ThreatType).Select(g => new { type = g.Key, count = g.Count() }).ToArrayAsync();
            return new { totalThreats = total, blockedCount = blocked, circuitBreakersTripped = circuitBreakers, threatsByType = byType };
        }

        private static string ComputeHash(string tenantId, string threatType)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{tenantId}:{threatType}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
