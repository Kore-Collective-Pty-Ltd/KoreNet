using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Core.Services;

namespace OmegaOmega.KoreNet.Infrastructure.Services;

public sealed class InMemoryVaultSummaryService : IVaultSummaryService
{
    private readonly IReadOnlyList<VaultSummary> _vaults;

    public InMemoryVaultSummaryService()
    {
        _vaults = new List<VaultSummary>
        {
            new()
            {
                Name = "Spartan Global Infinity Vault",
                Institution = "J.P. Morgan",
                NominalValue = 2_000_000_000_000m,
                Currency = "USD",
                ActiveRails = 7,
                Jurisdictions = 4
            },
            new()
            {
                Name = "Mozambique Sovereign Reserve Vault",
                Institution = "Millennium BIM",
                NominalValue = 60_000_000_000m,
                Currency = "EUR",
                ActiveRails = 3,
                Jurisdictions = 1
            }
        };
    }

    public Task<IReadOnlyList<VaultSummary>> GetAllAsync(CancellationToken cancellationToken = default)
        => Task.FromResult(_vaults);
}

public sealed class InMemoryRailSummaryService : IRailSummaryService
{
    private readonly IReadOnlyList<RailSummary> _rails;

    public InMemoryRailSummaryService()
    {
        _rails = new List<RailSummary>
        {
            new()
            {
                Name = "SWIFT MT103 High-Value",
                Type = "SWIFT",
                Institution = "J.P. Morgan",
                Active = true
            },
            new()
            {
                Name = "SEPA Instant Premium",
                Type = "SEPA",
                Institution = "ING",
                Active = true
            },
            new()
            {
                Name = "ACH High Value",
                Type = "ACH",
                Institution = "Bank of America",
                Active = true
            },
            new()
            {
                Name = "Internal Ledger Bridge",
                Type = "Internal",
                Institution = "Emirates NBD",
                Active = false
            }
        };
    }

    public Task<IReadOnlyList<RailSummary>> GetAllAsync(CancellationToken cancellationToken = default)
        => Task.FromResult(_rails);
}
