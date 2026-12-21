// IKoreNationGenesisStore.cs
// Version 7.7.7 - KoreNation Genesis Orchestrator
// Persistent storage abstraction for genesis context, participants, and idempotency cache.

using KoreNation.Genesis.Module.Domain;

namespace KoreNation.Genesis.Module.Services;

/// <summary>
/// Persistent store for KoreNation Genesis Orchestrator state.
/// Implementations must be scoped (EF Core) or singleton with explicit connection management.
/// </summary>
public interface IKoreNationGenesisStore
{
    // ── Context ───────────────────────────────────────────────────────────────

    Task<KoreNationGenesisContext?> GetContextAsync(CancellationToken ct = default);
    Task UpsertContextAsync(KoreNationGenesisContext context, CancellationToken ct = default);

    // ── Participants ──────────────────────────────────────────────────────────

    Task<KoreNationParticipant?> GetParticipantByKoreIdAsync(string koreId, CancellationToken ct = default);
    Task<List<KoreNationParticipant>> GetAllParticipantsAsync(CancellationToken ct = default);
    Task UpsertParticipantAsync(KoreNationParticipant participant, CancellationToken ct = default);

    // ── Idempotency cache ─────────────────────────────────────────────────────

    Task<string?> GetCachedResultAsync(string cacheKey, CancellationToken ct = default);
    Task SetCachedResultAsync(string cacheKey, string resultJson, CancellationToken ct = default);
}
