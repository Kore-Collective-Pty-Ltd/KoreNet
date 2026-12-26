using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Entities.Teams;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Teams.CardProgramGates;

/// <summary>
/// Durable gate store on the shared Fabric DB context. Audit events are written
/// to <c>teams.teams_audit_log</c>, which the Teams outbox interceptor mirrors to
/// the outbox in the same transaction for Service Bus fan-out.
/// </summary>
public sealed class EfCardProgramGateStore(FabricDbContext database) : ICardProgramGateStore
{
    private const string Source = "koreone-card-program-gates";

    public async Task<TeamsCardProgramGateEntity> GetOrCreateAsync(
        CardProgramGateKind kind, string programId, CancellationToken cancellationToken)
    {
        var existing = await FindAsync(kind, programId, cancellationToken);
        if (existing is not null) return existing;

        var now = DateTime.UtcNow;
        var gate = new TeamsCardProgramGateEntity
        {
            Id = Guid.NewGuid(),
            GateKind = kind.ToWire(),
            ProgramId = programId,
            ReadinessStatus = GateReadinessStatuses.NotEvaluated,
            ApprovalState = GateApprovalStates.NotRequested,
            ExecutionState = GateExecutionStates.NotExecuted,
            ProductionStatus = kind == CardProgramGateKind.BinGoLive
                ? GateProductionStatuses.NotLive : GateProductionStatuses.NotActivated,
            LastCorrelationId = Guid.Empty,
            UpdatedAt = now,
            Version = 0,
        };
        database.TeamsCardProgramGates.Add(gate);
        try
        {
            await database.SaveChangesAsync(cancellationToken);
            return gate;
        }
        catch (DbUpdateException)
        {
            // A concurrent creator won the unique (gate_kind, program_id) race.
            database.Entry(gate).State = EntityState.Detached;
            return await FindAsync(kind, programId, cancellationToken)
                ?? throw new CardProgramGateConcurrencyException("Gate row could not be created or reloaded");
        }
    }

    public Task<TeamsCardProgramGateEntity?> FindAsync(
        CardProgramGateKind kind, string programId, CancellationToken cancellationToken)
    {
        var wire = kind.ToWire();
        return database.TeamsCardProgramGates
            .SingleOrDefaultAsync(g => g.GateKind == wire && g.ProgramId == programId, cancellationToken);
    }

    public async Task SaveAsync(TeamsCardProgramGateEntity gate, CancellationToken cancellationToken)
    {
        gate.UpdatedAt = DateTime.UtcNow;
        gate.Version++;
        try
        {
            await database.SaveChangesAsync(cancellationToken);
        }
        catch (DbUpdateConcurrencyException)
        {
            await database.Entry(gate).ReloadAsync(cancellationToken);
            throw new CardProgramGateConcurrencyException(
                $"Gate {gate.GateKind}/{gate.ProgramId} was modified concurrently; reload and retry");
        }
    }

    public async Task AuditAsync(string action, Guid correlationId, bool success, string? actor,
        object payload, string? errorCode, CancellationToken cancellationToken)
    {
        var timestamp = DateTime.UtcNow;
        database.TeamsAuditLogs.Add(new TeamsAuditLogEntity
        {
            Id = Guid.NewGuid(),
            ActorAadId = actor,
            Action = action,
            ActionCategory = success ? TeamsAuditActionCategories.APPROVAL : TeamsAuditActionCategories.EXECUTION,
            CorrelationId = correlationId == Guid.Empty ? Guid.NewGuid() : correlationId,
            Success = success,
            ErrorCode = errorCode,
            Error = success ? null : errorCode,
            Timestamp = timestamp,
            PayloadJson = JsonSerializer.Serialize(new
            {
                eventType = action,
                source = Source,
                severity = success ? "LOW" : "HIGH",
                topic = success ? null : ErrorTopic(errorCode),
                timestamp = timestamp.ToString("O"),
                correlationId,
                payload,
            }),
        });
        await database.SaveChangesAsync(cancellationToken);
    }

    /// <summary>Execution-route faults are infrastructure; gate refusals and exceptions are compliance.</summary>
    internal static string ErrorTopic(string? errorCode) =>
        errorCode is not null && errorCode.StartsWith("ROUTE_", StringComparison.Ordinal)
            ? "korenet-infrastructure-errors"
            : "korenet-compliance-errors";
}
