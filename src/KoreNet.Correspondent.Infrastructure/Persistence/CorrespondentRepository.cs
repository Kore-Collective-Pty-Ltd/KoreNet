namespace KoreNet.Correspondent.Infrastructure.Persistence;

using KoreNet.Correspondent.Domain.Interfaces;
using KoreNet.Correspondent.Domain.Models;
using Microsoft.EntityFrameworkCore;

public sealed class CorrespondentRepository : ICorrespondentRepository
{
    private readonly CorrespondentDbContext _db;

    public CorrespondentRepository(CorrespondentDbContext db)
    {
        _db = db;
    }

    public async Task<MirrorStatement> SaveStatementAsync(MirrorStatement statement, CancellationToken ct = default)
    {
        _db.MirrorStatements.Add(statement);
        await _db.SaveChangesAsync(ct);
        return statement;
    }

    public async Task<DeltaLedger> SaveDeltaAsync(DeltaLedger delta, CancellationToken ct = default)
    {
        _db.DeltaLedgers.Add(delta);
        await _db.SaveChangesAsync(ct);
        return delta;
    }

    public async Task<DeltaLedger?> GetLatestDeltaAsync(string gliId, CancellationToken ct = default)
    {
        return await _db.DeltaLedgers
            .Where(d => d.GliId == gliId)
            .OrderByDescending(d => d.CalculatedUtc)
            .FirstOrDefaultAsync(ct);
    }

    public async Task<CorridorScoreResult> SaveCorridorScoreAsync(CorridorScoreResult score, CancellationToken ct = default)
    {
        _db.CorridorScoreResults.Add(score);
        await _db.SaveChangesAsync(ct);
        return score;
    }

    public async Task<CorridorScoreResult?> GetLatestCorridorScoreAsync(Guid corridorId, CancellationToken ct = default)
    {
        return await _db.CorridorScoreResults
            .Where(s => s.CorridorId == corridorId)
            .OrderByDescending(s => s.ScoredUtc)
            .FirstOrDefaultAsync(ct);
    }

    public async Task<CorridorTelemetry> SaveTelemetryAsync(CorridorTelemetry telemetry, CancellationToken ct = default)
    {
        _db.CorridorTelemetries.Add(telemetry);
        await _db.SaveChangesAsync(ct);
        return telemetry;
    }

    public async Task<List<CorridorTelemetry>> GetTelemetryWindowAsync(Guid corridorId, DateTimeOffset from, DateTimeOffset to, CancellationToken ct = default)
    {
        return await _db.CorridorTelemetries
            .Where(t => t.CorridorId == corridorId && t.RecordedUtc >= from && t.RecordedUtc <= to)
            .OrderByDescending(t => t.RecordedUtc)
            .ToListAsync(ct);
    }

    public async Task<CorridorTelemetryRollup> SaveRollupAsync(CorridorTelemetryRollup rollup, CancellationToken ct = default)
    {
        _db.CorridorTelemetryRollups.Add(rollup);
        await _db.SaveChangesAsync(ct);
        return rollup;
    }

    public async Task<ConnectorCertification> SaveCertificationAsync(ConnectorCertification cert, CancellationToken ct = default)
    {
        _db.ConnectorCertifications.Add(cert);
        await _db.SaveChangesAsync(ct);
        return cert;
    }

    public async Task<ConnectorCertification?> GetLatestCertificationAsync(string connectorId, CancellationToken ct = default)
    {
        return await _db.ConnectorCertifications
            .Where(c => c.ConnectorId == connectorId)
            .OrderByDescending(c => c.EvaluatedUtc)
            .FirstOrDefaultAsync(ct);
    }

    public async Task<ConnectorExecutionState> SaveExecutionStateAsync(ConnectorExecutionState state, CancellationToken ct = default)
    {
        _db.ConnectorExecutionStates.Add(state);
        await _db.SaveChangesAsync(ct);
        return state;
    }

    public async Task<ConnectorExecutionState?> GetExecutionStateAsync(string connectorId, CancellationToken ct = default)
    {
        return await _db.ConnectorExecutionStates
            .Where(s => s.ConnectorId == connectorId)
            .OrderByDescending(s => s.UpdatedUtc)
            .FirstOrDefaultAsync(ct);
    }

    public async Task<AlieRouteResult> SaveRouteResultAsync(AlieRouteResult result, CancellationToken ct = default)
    {
        _db.AlieRouteResults.Add(result);
        await _db.SaveChangesAsync(ct);
        return result;
    }

    public async Task<ExecutionDecision> SaveExecutionDecisionAsync(ExecutionDecision decision, CancellationToken ct = default)
    {
        _db.ExecutionDecisions.Add(decision);
        await _db.SaveChangesAsync(ct);
        return decision;
    }

    public async Task<EvidencePack> SaveEvidencePackAsync(EvidencePack pack, CancellationToken ct = default)
    {
        _db.EvidencePacks.Add(pack);
        await _db.SaveChangesAsync(ct);
        return pack;
    }

    public async Task<List<CanonicalTransaction>> GetRecentTransactionsAsync(string gliId, int limit, CancellationToken ct = default)
    {
        return await _db.CanonicalTransactions
            .Join(_db.MirrorStatements.Where(s => s.GliId == gliId),
                t => t.MirrorStatementId, s => s.Id, (t, s) => t)
            .OrderByDescending(t => t.CreatedUtc)
            .Take(limit)
            .ToListAsync(ct);
    }

    public async Task<List<MirrorStatement>> GetStatementsAsync(string gliId, CancellationToken ct = default)
    {
        return await _db.MirrorStatements
            .Where(s => s.GliId == gliId)
            .OrderByDescending(s => s.IngestedUtc)
            .ToListAsync(ct);
    }

    public async Task<List<DeltaLedger>> GetDeltasAsync(string gliId, CancellationToken ct = default)
    {
        return await _db.DeltaLedgers
            .Where(d => d.GliId == gliId)
            .OrderByDescending(d => d.CalculatedUtc)
            .ToListAsync(ct);
    }

    public async Task<List<Corridor>> GetCorridorsAsync(string sourceCountry, string destinationCountry, CancellationToken ct = default)
    {
        return await _db.Corridors
            .Where(c => c.SourceCountry == sourceCountry && c.DestinationCountry == destinationCountry && c.IsActive)
            .ToListAsync(ct);
    }

    public async Task<CorridorTelemetryRollup?> GetLatestRollupAsync(Guid corridorId, CancellationToken ct = default)
    {
        return await _db.CorridorTelemetryRollups
            .Where(r => r.CorridorId == corridorId)
            .OrderByDescending(r => r.RolledUtc)
            .FirstOrDefaultAsync(ct);
    }
}
