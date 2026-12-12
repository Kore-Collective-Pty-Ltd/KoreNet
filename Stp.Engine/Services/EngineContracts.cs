using Stp.Module.Models;

namespace Stp.Engine.Services;

/// <summary>
/// DLT anchoring port — persists an anchored proof reference for a settled
/// ledger entry. Implementations must return the anchor reference or throw.
/// </summary>
public interface IDltAnchorService
{
    Task<string?> AnchorAsync(
        NormalizedSettlementEvent evt, KoreLedgerEntry entry, CancellationToken ct);
}
