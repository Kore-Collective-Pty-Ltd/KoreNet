using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Core.Services;

namespace OmegaOmega.KoreNet.Infrastructure.Services;

public sealed class InMemoryVisibilityService : IVisibilityService
{
    private readonly IReadOnlyList<VisibilityRecord> _records;

    public InMemoryVisibilityService()
    {
        var now = DateTimeOffset.UtcNow;
        _records = new List<VisibilityRecord>
        {
            new()
            {
                BankName = "J.P. Morgan",
                RailName = "SWIFT MT103",
                Channel = "SWIFT",
                Amount = 9_000_000m,
                Currency = "USD",
                Status = VisibilityStatus.VisibleToCustomer,
                InitiatedAt = now.AddHours(-10),
                PostedAt = now.AddHours(-9),
                VisibleToCustomerAt = now.AddHours(-8)
            },
            new()
            {
                BankName = "Bank of America",
                RailName = "ACH High-Value",
                Channel = "ACH",
                Amount = 1_250_000m,
                Currency = "USD",
                Status = VisibilityStatus.Posted,
                InitiatedAt = now.AddHours(-5),
                PostedAt = now.AddHours(-4),
                VisibleToCustomerAt = null,
                ExceptionSummary = null
            },
            new()
            {
                BankName = "ING",
                RailName = "SEPA Instant",
                Channel = "SEPA",
                Amount = 49650000m,
                Currency = "EUR",
                Status = VisibilityStatus.SyncPending,
                InitiatedAt = now.AddHours(-2),
                PostedAt = now.AddHours(-2),
                VisibleToCustomerAt = null,
                ExceptionSummary = "Awaiting mobile app ledger sync."
            },
            new()
            {
                BankName = "Emirates NBD",
                RailName = "Internal Ledger Bridge",
                Channel = "Internal",
                Amount = 10_000_000_000m,
                Currency = "USD",
                Status = VisibilityStatus.Exception,
                InitiatedAt = now.AddDays(-1),
                PostedAt = now.AddDays(-1),
                VisibleToCustomerAt = null,
                ExceptionSummary = "Posted to common account but not mirrored to customer ledger."
            }
        };
    }

    public Task<IReadOnlyList<VisibilityRecord>> GetAllAsync(CancellationToken cancellationToken = default)
        => Task.FromResult(_records);

    public Task<IReadOnlyList<VisibilityRecord>> GetByStatusAsync(VisibilityStatus status, CancellationToken cancellationToken = default)
        => Task.FromResult(_records.Where(r => r.Status == status).ToList().AsReadOnly() as IReadOnlyList<VisibilityRecord>);
}
