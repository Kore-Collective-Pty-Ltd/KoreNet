using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Module.Host;

/// <summary>
/// Configuration-backed beneficiary registry. Fail-closed: a beneficiary or
/// destination not present in configuration is unresolvable — never assumed.
/// Production binds the real KoreID/beneficiary service through the same interface.
/// </summary>
public sealed class ConfigurationBeneficiaryRegistry : IBeneficiaryRegistry
{
    private readonly IConfiguration _config;

    public ConfigurationBeneficiaryRegistry(IConfiguration config) => _config = config;

    public Task<LegalBeneficiary?> ResolveVerifiedAsync(string koreId, string beneficiaryId, CancellationToken ct)
    {
        var section = _config.GetSection($"Stp:Beneficiaries:{beneficiaryId}");
        if (!section.Exists()) return Task.FromResult<LegalBeneficiary?>(null);
        var name = section["LegalName"];
        if (string.IsNullOrWhiteSpace(name)) return Task.FromResult<LegalBeneficiary?>(null);
        return Task.FromResult<LegalBeneficiary?>(new LegalBeneficiary
        {
            BeneficiaryId = beneficiaryId,
            LegalName = name,
            KoreId = section["KoreId"]
        });
    }

    public Task<bool> IsApprovedDestinationAsync(string beneficiaryId, ApprovedDestination destination, CancellationToken ct)
    {
        var approved = _config.GetSection($"Stp:Beneficiaries:{beneficiaryId}:ApprovedDestinations")
            .Get<string[]>() ?? [];
        return Task.FromResult(approved.Contains(destination.Address, StringComparer.Ordinal));
    }
}

/// <summary>
/// Configuration-backed funds service. Fail-closed: unknown funding sources
/// report zero availability — never assumed funded.
/// </summary>
public sealed class ConfigurationFundsService : IFundsService
{
    private readonly IConfiguration _config;
    private readonly object _lock = new();
    private readonly Dictionary<string, decimal> _earmarked = new(StringComparer.Ordinal);

    public ConfigurationFundsService(IConfiguration config) => _config = config;

    public Task<decimal> GetAvailableAsync(FundingSource source, string currency, CancellationToken ct)
    {
        var configured = _config.GetValue<decimal?>($"Stp:Funding:{source.SourceAccountId}:Available:{currency}") ?? 0m;
        lock (_lock)
        {
            _earmarked.TryGetValue(source.SourceAccountId, out var used);
            return Task.FromResult(configured - used);
        }
    }

    public Task<bool> TryEarmarkAsync(string paymentId, FundingSource source, decimal amount, string currency, CancellationToken ct)
    {
        lock (_lock)
        {
            var configured = _config.GetValue<decimal?>($"Stp:Funding:{source.SourceAccountId}:Available:{currency}") ?? 0m;
            _earmarked.TryGetValue(source.SourceAccountId, out var used);
            if (configured - used < amount) return Task.FromResult(false);
            _earmarked[source.SourceAccountId] = used + amount;
            return Task.FromResult(true);
        }
    }
}

/// <summary>
/// Configuration-backed compliance screener. Fail-closed: screening is
/// mandatory; a transfer touching a listed sanction reference is refused
/// deterministically. Production binds the real sanctions/AML pipeline.
/// </summary>
public sealed class ConfigurationComplianceScreener : IComplianceScreener
{
    private readonly IConfiguration _config;

    public ConfigurationComplianceScreener(IConfiguration config) => _config = config;

    public Task<ComplianceDecision> ScreenAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        var blocked = _config.GetSection("Stp:Compliance:BlockedBeneficiaries").Get<string[]>() ?? [];
        if (blocked.Contains(transfer.Beneficiary.BeneficiaryId, StringComparer.Ordinal))
            return Task.FromResult(ComplianceDecision.Refuse("beneficiary on sanctions control list"));
        return Task.FromResult(ComplianceDecision.Allow);
    }
}
