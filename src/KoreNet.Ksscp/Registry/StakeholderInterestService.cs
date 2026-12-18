using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Services;

/// <summary>
/// Spec §7 — detects material conflicts between stakeholder interests. Conflicts are
/// surfaced to governance — the service never silently selects a winner.
/// </summary>
public interface IStakeholderInterestService
{
    Task<StakeholderInterest> RegisterAsync(StakeholderInterest interest, string correlationId, CancellationToken ct = default);

    /// <summary>All material conflicts among active interests, across all domains.</summary>
    Task<IReadOnlyList<InterestConflict>> DetectConflictsAsync(CancellationToken ct = default);

    /// <summary>Conflicts material to a specific policy domain.</summary>
    Task<IReadOnlyList<InterestConflict>> DetectConflictsAsync(string policyDomain, CancellationToken ct = default);
}

public sealed class StakeholderInterestService : IStakeholderInterestService
{
    private readonly KsscpRegistries _registries;

    public StakeholderInterestService(KsscpRegistries registries)
    {
        _registries = registries;
    }

    public async Task<StakeholderInterest> RegisterAsync(
        StakeholderInterest interest, string correlationId, CancellationToken ct = default)
    {
        await _registries.StakeholderInterest.PutAsync(interest.InterestId, interest, correlationId, ct);
        return interest;
    }

    public Task<IReadOnlyList<InterestConflict>> DetectConflictsAsync(CancellationToken ct = default)
        => DetectConflictsAsync(policyDomain: null, ct);

    public async Task<IReadOnlyList<InterestConflict>> DetectConflictsAsync(
        string? policyDomain, CancellationToken ct = default)
    {
        var interests = (await _registries.StakeholderInterest.ListAsync(ct))
            .Where(i => i.Active)
            .Where(i => policyDomain is null || i.PolicyDomain == policyDomain)
            .ToArray();

        var conflicts = new List<InterestConflict>();
        foreach (var group in interests.GroupBy(i => i.PolicyDomain))
        {
            var items = group.ToArray();
            for (var i = 0; i < items.Length; i++)
            for (var j = i + 1; j < items.Length; j++)
            {
                var (a, b) = (items[i], items[j]);
                if (a.Polarity == b.Polarity || a.HolderId == b.HolderId)
                    continue;
                if (a.Claim != b.Claim)
                    continue; // only opposing positions on the SAME claim conflict materially

                conflicts.Add(new InterestConflict
                {
                    ConflictId = $"CONF-{a.InterestId}-{b.InterestId}",
                    PolicyDomain = group.Key,
                    InterestIdA = a.InterestId,
                    InterestIdB = b.InterestId,
                    HolderA = a.HolderId,
                    HolderB = b.HolderId,
                    Description = $"Opposing positions on '{a.Claim}' in domain '{group.Key}': " +
                                  $"{a.HolderId} supports, {b.HolderId} opposes. Surfaced for governance — not resolved."
                });
            }
        }

        return conflicts;
    }
}
