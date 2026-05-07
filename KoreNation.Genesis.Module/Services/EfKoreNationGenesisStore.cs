// EfKoreNationGenesisStore.cs
// Version 7.7.7 - KoreNation Genesis Orchestrator
// EF Core implementation of IKoreNationGenesisStore using FabricDbContext.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNation.Genesis.Module.Domain;
using KoreNation.Genesis.Module.Enums;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNation.Genesis.Module.Services;

/// <summary>
/// EF Core-backed implementation of <see cref="IKoreNationGenesisStore"/>.
/// Persists KoreNation genesis context, transitions, participants, and idempotency cache
/// to the Fabric database.
/// Version 7.7.7 — No mocks, no stubs, no simulations.
/// </summary>
public sealed class EfKoreNationGenesisStore : IKoreNationGenesisStore
{
    private readonly FabricDbContext _db;
    private readonly ILogger<EfKoreNationGenesisStore> _logger;

    public EfKoreNationGenesisStore(FabricDbContext db, ILogger<EfKoreNationGenesisStore> logger)
    {
        _db = db ?? throw new ArgumentNullException(nameof(db));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    // ── Context ───────────────────────────────────────────────────────────────

    public async Task<KoreNationGenesisContext?> GetContextAsync(CancellationToken ct = default)
    {
        // There is at most one active genesis context
        var entity = await _db.KoreNationGenesisContexts
            .AsNoTracking()
            .OrderByDescending(c => c.CreatedAtUtc)
            .FirstOrDefaultAsync(ct);

        if (entity == null) return null;

        var transitions = await _db.KoreNationGenesisTransitions
            .AsNoTracking()
            .Where(t => t.ContextId == entity.ContextId)
            .OrderBy(t => t.TransitionAtUtc)
            .ToListAsync(ct);

        return MapContextFromEntity(entity, transitions);
    }

    public async Task UpsertContextAsync(KoreNationGenesisContext context, CancellationToken ct = default)
    {
        var existing = await _db.KoreNationGenesisContexts
            .FirstOrDefaultAsync(c => c.ContextId == context.ContextId, ct);

        if (existing == null)
        {
            _db.KoreNationGenesisContexts.Add(MapContextToEntity(context));
        }
        else
        {
            existing.CurrentState = context.CurrentState.ToString();
            existing.StateBeforeSuspension = context.StateBeforeSuspension?.ToString();
            existing.GenesisBlockId = context.GenesisBlockId;
            existing.GenesisEpochId = context.GenesisEpochId;
            existing.LaunchAuthorizedAtUtc = context.LaunchAuthorizedAtUtc;
            existing.UpdatedAtUtc = DateTimeOffset.UtcNow;
        }

        // Append only new transitions
        var existingTransitionIds = await _db.KoreNationGenesisTransitions
            .Where(t => t.ContextId == context.ContextId)
            .Select(t => t.TransitionId)
            .ToHashSetAsync(ct);

        foreach (var transition in context.TransitionHistory)
        {
            if (!existingTransitionIds.Contains(transition.TransitionId))
            {
                _db.KoreNationGenesisTransitions.Add(MapTransitionToEntity(context.ContextId, transition));
            }
        }

        await _db.SaveChangesAsync(ct);
    }

    // ── Participants ──────────────────────────────────────────────────────────

    public async Task<KoreNationParticipant?> GetParticipantByKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        var entity = await _db.KoreNationGenesisParticipants
            .AsNoTracking()
            .FirstOrDefaultAsync(p => p.KoreId == koreId, ct);

        return entity == null ? null : MapParticipantFromEntity(entity);
    }

    public async Task<List<KoreNationParticipant>> GetAllParticipantsAsync(CancellationToken ct = default)
    {
        var entities = await _db.KoreNationGenesisParticipants
            .AsNoTracking()
            .ToListAsync(ct);

        return entities.Select(MapParticipantFromEntity).ToList();
    }

    public async Task UpsertParticipantAsync(KoreNationParticipant participant, CancellationToken ct = default)
    {
        var existing = await _db.KoreNationGenesisParticipants
            .FirstOrDefaultAsync(p => p.KoreId == participant.KoreId, ct);

        if (existing == null)
        {
            _db.KoreNationGenesisParticipants.Add(MapParticipantToEntity(participant));
        }
        else
        {
            existing.EnrollmentState = participant.EnrollmentState.ToString();
            existing.CertificateThumbprint = participant.CertificateThumbprint;
            existing.KoreIdVerificationRef = participant.KoreIdVerificationRef;
            existing.LastModifiedAtUtc = participant.LastModifiedAtUtc;
            existing.LastStateChangeReason = participant.LastStateChangeReason;
            existing.LastModifiedByKoreId = participant.LastModifiedByKoreId;
        }

        await _db.SaveChangesAsync(ct);
    }

    // ── Idempotency cache ─────────────────────────────────────────────────────

    public async Task<string?> GetCachedResultAsync(string cacheKey, CancellationToken ct = default)
    {
        var entry = await _db.KoreNationGenesisIdempotencyCache
            .AsNoTracking()
            .FirstOrDefaultAsync(c => c.CacheKey == cacheKey, ct);
        return entry?.ResultJson;
    }

    public async Task SetCachedResultAsync(string cacheKey, string resultJson, CancellationToken ct = default)
    {
        var existing = await _db.KoreNationGenesisIdempotencyCache
            .FirstOrDefaultAsync(c => c.CacheKey == cacheKey, ct);

        if (existing == null)
        {
            _db.KoreNationGenesisIdempotencyCache.Add(new KoreNationGenesisIdempotencyCacheEntity
            {
                CacheKey = cacheKey,
                ResultJson = resultJson,
                CreatedAtUtc = DateTimeOffset.UtcNow
            });
            await _db.SaveChangesAsync(ct);
        }
        // If already cached, idempotency means we don't overwrite
    }

    // ── Mapping helpers ───────────────────────────────────────────────────────

    private static KoreNationGenesisContextEntity MapContextToEntity(KoreNationGenesisContext ctx) =>
        new()
        {
            ContextId = ctx.ContextId,
            NetworkName = ctx.NetworkName,
            CurrentState = ctx.CurrentState.ToString(),
            StateBeforeSuspension = ctx.StateBeforeSuspension?.ToString(),
            GenesisBlockId = ctx.GenesisBlockId,
            GenesisEpochId = ctx.GenesisEpochId,
            CreatedAtUtc = ctx.CreatedAtUtc,
            LaunchAuthorizedAtUtc = ctx.LaunchAuthorizedAtUtc,
            SchemaVersion = ctx.SchemaVersion,
            UpdatedAtUtc = DateTimeOffset.UtcNow
        };

    private static KoreNationGenesisTransitionEntity MapTransitionToEntity(string contextId, KoreNationGenesisTransition t) =>
        new()
        {
            TransitionId = t.TransitionId,
            GenesisBlockId = t.GenesisBlockId,
            CorrelationId = t.CorrelationId,
            ContextId = contextId,
            PreviousState = t.PreviousState.ToString(),
            NextState = t.NextState.ToString(),
            Reason = t.Reason.ToString(),
            Description = t.Description,
            AuthorizedByKoreId = t.AuthorizedByKoreId,
            CoSignatoriesJson = JsonSerializer.Serialize(t.CoSignatories),
            TransitionAtUtc = t.TransitionAtUtc,
            LickSignature = t.LickSignature,
            KoreChainTxId = t.KoreChainTxId,
            IsAnchored = t.IsAnchored,
            MetadataJson = JsonSerializer.Serialize(t.Metadata)
        };

    private static KoreNationGenesisParticipantEntity MapParticipantToEntity(KoreNationParticipant p) =>
        new()
        {
            Id = p.Id,
            KoreId = p.KoreId,
            DisplayName = p.DisplayName,
            Role = p.Role.ToString(),
            EnrollmentState = p.EnrollmentState.ToString(),
            CertificateThumbprint = p.CertificateThumbprint,
            KoreIdVerificationRef = p.KoreIdVerificationRef,
            GenesisContextId = p.GenesisContextId,
            RegisteredAtUtc = p.RegisteredAtUtc,
            LastModifiedAtUtc = p.LastModifiedAtUtc,
            LastStateChangeReason = p.LastStateChangeReason,
            LastModifiedByKoreId = p.LastModifiedByKoreId
        };

    private static KoreNationGenesisContext MapContextFromEntity(
        KoreNationGenesisContextEntity entity,
        List<KoreNationGenesisTransitionEntity> transitionEntities)
    {
        var transitions = transitionEntities.Select(t => new KoreNationGenesisTransition
        {
            TransitionId = t.TransitionId,
            GenesisBlockId = t.GenesisBlockId,
            CorrelationId = t.CorrelationId,
            PreviousState = Enum.Parse<KoreNationGenesisState>(t.PreviousState),
            NextState = Enum.Parse<KoreNationGenesisState>(t.NextState),
            Reason = Enum.Parse<GenesisTransitionReason>(t.Reason),
            Description = t.Description,
            AuthorizedByKoreId = t.AuthorizedByKoreId,
            CoSignatories = string.IsNullOrEmpty(t.CoSignatoriesJson)
                ? Array.Empty<string>()
                : JsonSerializer.Deserialize<string[]>(t.CoSignatoriesJson) ?? Array.Empty<string>(),
            TransitionAtUtc = t.TransitionAtUtc,
            LickSignature = t.LickSignature,
            KoreChainTxId = t.KoreChainTxId,
            IsAnchored = t.IsAnchored,
            Metadata = string.IsNullOrEmpty(t.MetadataJson)
                ? new Dictionary<string, string>()
                : JsonSerializer.Deserialize<Dictionary<string, string>>(t.MetadataJson) ?? new Dictionary<string, string>()
        });

        var stateBeforeSuspension = entity.StateBeforeSuspension == null
            ? (KoreNationGenesisState?)null
            : Enum.Parse<KoreNationGenesisState>(entity.StateBeforeSuspension);

        return KoreNationGenesisContext.Restore(
            contextId: entity.ContextId,
            networkName: entity.NetworkName,
            currentState: Enum.Parse<KoreNationGenesisState>(entity.CurrentState),
            stateBeforeSuspension: stateBeforeSuspension,
            genesisBlockId: entity.GenesisBlockId,
            genesisEpochId: entity.GenesisEpochId,
            createdAtUtc: entity.CreatedAtUtc,
            launchAuthorizedAtUtc: entity.LaunchAuthorizedAtUtc,
            schemaVersion: entity.SchemaVersion,
            transitionHistory: transitions);
    }

    private static KoreNationParticipant MapParticipantFromEntity(KoreNationGenesisParticipantEntity e) =>
        KoreNationParticipant.Restore(
            id: e.Id,
            koreId: e.KoreId,
            displayName: e.DisplayName,
            role: Enum.Parse<ParticipantRole>(e.Role),
            enrollmentState: Enum.Parse<ParticipantEnrollmentState>(e.EnrollmentState),
            certificateThumbprint: e.CertificateThumbprint,
            koreIdVerificationRef: e.KoreIdVerificationRef,
            genesisContextId: e.GenesisContextId,
            registeredAtUtc: e.RegisteredAtUtc,
            lastModifiedAtUtc: e.LastModifiedAtUtc,
            lastStateChangeReason: e.LastStateChangeReason,
            lastModifiedByKoreId: e.LastModifiedByKoreId);
}
