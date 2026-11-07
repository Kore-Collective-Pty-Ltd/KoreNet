using System.Text.Json;
using BRYAN.Module.Models;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace BRYAN.Module.Services;

public interface IRiskScoreStore
{
    Task SaveAsync(RiskScore score, CancellationToken ct = default);
    Task<IReadOnlyList<RiskScore>> GetRecentAsync(string entityId, int limit = 20, CancellationToken ct = default);
}

public sealed class EfRiskScoreStore : IRiskScoreStore
{
    private readonly FabricDbContext _db;

    public EfRiskScoreStore(FabricDbContext db) => _db = db;

    public async Task SaveAsync(RiskScore score, CancellationToken ct = default)
    {
        _db.BryanRiskScores.Add(new BryanRiskScoreEntity
        {
            RequestId = score.RequestId,
            EntityId = score.EntityId,
            Score = score.Score,
            RiskBand = score.RiskBand,
            RiskFactorsJson = JsonSerializer.Serialize(score.RiskFactors),
            Recommendation = score.Recommendation,
            CorrelationId = score.CorrelationId,
            ScoredAt = score.ScoredAt,
        });
        await _db.SaveChangesAsync(ct);
    }

    public async Task<IReadOnlyList<RiskScore>> GetRecentAsync(string entityId, int limit = 20, CancellationToken ct = default)
    {
        var rows = await _db.BryanRiskScores.AsNoTracking()
            .Where(x => x.EntityId == entityId)
            .OrderByDescending(x => x.ScoredAt)
            .Take(limit)
            .ToListAsync(ct);

        return rows.Select(row => new RiskScore
        {
            RequestId = row.RequestId,
            EntityId = row.EntityId,
            Score = row.Score,
            RiskBand = row.RiskBand,
            RiskFactors = JsonSerializer.Deserialize<string[]>(row.RiskFactorsJson) ?? Array.Empty<string>(),
            Recommendation = row.Recommendation,
            CorrelationId = row.CorrelationId,
            ScoredAt = row.ScoredAt,
        }).ToList();
    }
}
