using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// In-memory implementation for baseline behaviour.
/// Replace with SQL/Cosmos implementation in KoreNet.
/// </summary>
public sealed class VisibilityService : IVisibilityService
{
    private readonly List<VisibilityRecord> _records = new();

    public Task<IReadOnlyList<VisibilityRecord>> GetRecentAsync(int take = 100, CancellationToken ct = default)
    {
        var result = _records
            .OrderByDescending(r => r.TimestampUtc)
            .Take(take)
            .ToList()
            .AsReadOnly();

        return Task.FromResult((IReadOnlyList<VisibilityRecord>)result);
    }

    public Task<VisibilityRecord> AddOrUpdateAsync(VisibilityRecord record, CancellationToken ct = default)
    {
        var existing = _records.FirstOrDefault(r =>
            r.VaultId == record.VaultId &&
            r.BankAccountNumber == record.BankAccountNumber &&
            r.Amount == record.Amount &&
            r.TimestampUtc == record.TimestampUtc);

        if (existing is not null)
        {
            existing.Status = record.Status;
            existing.ErrorCode = record.ErrorCode;
            existing.ErrorDescription = record.ErrorDescription;
            return Task.FromResult(existing); // Production: sync result wrapped
        }

        _records.Add(record);
        return Task.FromResult(record); // Production: sync result wrapped
    }

    public Task<IReadOnlyList<VisibilityRecord>> FindGapsAsync(CancellationToken ct = default)
    {
        var gaps = _records
            .Where(r => r.Status is "Pending" or "Error")
            .OrderBy(r => r.TimestampUtc)
            .ToList()
            .AsReadOnly();

        return Task.FromResult((IReadOnlyList<VisibilityRecord>)gaps);
    }
}
