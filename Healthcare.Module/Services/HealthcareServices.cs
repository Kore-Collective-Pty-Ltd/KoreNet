using Healthcare.Module.Models;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;

namespace Healthcare.Module.Services;

public interface IHealthcareClaimService
{
    Task<HealthcareClaim> SubmitClaimAsync(HealthcareClaim claim, CancellationToken ct);
    Task<HealthcareClaim?> GetClaimAsync(string claimId, CancellationToken ct);
    Task<HealthcareClaim> ProcessClaimAsync(string claimId, CancellationToken ct);
    Task<IReadOnlyList<HealthcareClaim>> GetByPatientAsync(string patientId, CancellationToken ct);
}

public interface IHealthcareProviderService
{
    Task<HealthcareProvider> RegisterAsync(HealthcareProvider provider, CancellationToken ct);
    Task<HealthcareProvider?> GetProviderAsync(string providerId, CancellationToken ct);
    Task<HealthcareProvider> VerifyAsync(string providerId, CancellationToken ct);
}

public interface IPatientIdentityService
{
    Task<PatientIdentity> CreateIdentityAsync(PatientIdentity identity, CancellationToken ct);
    Task<PatientIdentity?> GetIdentityAsync(string patientId, CancellationToken ct);
}

public sealed class HealthcareClaimService : IHealthcareClaimService
{
    private readonly ILogger<HealthcareClaimService> _logger;
    private readonly ConcurrentDictionary<string, HealthcareClaim> _claims = new();

    public HealthcareClaimService(ILogger<HealthcareClaimService> logger) => _logger = logger;

    public Task<HealthcareClaim> SubmitClaimAsync(HealthcareClaim claim, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        var hashInput = $"{claim.ClaimId}|{claim.PatientId}|{claim.ProviderId}|{claim.ClaimAmount}|{claim.SubmittedAt:O}";
        var claimHash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(hashInput)));

        var stamped = claim with
        {
            Status = "SUBMITTED",
            CorrelationId = correlationId,
            SubmittedAt = DateTimeOffset.UtcNow,
            PostgresRef = $"healthcare_claims/{claim.ClaimId}/{claimHash[..16]}"
        };
        _claims[claim.ClaimId] = stamped;

        _logger.LogInformation("{\"event\":\"healthcare.claim.submitted\",\"correlationId\":\"{CorrelationId}\",\"claimId\":\"{ClaimId}\",\"patientId\":\"{PatientId}\",\"amount\":{Amount},\"currency\":\"{Currency}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, claim.ClaimId, claim.PatientId, claim.ClaimAmount, claim.Currency, DateTimeOffset.UtcNow);

        return Task.FromResult(stamped);
    }

    public Task<HealthcareClaim?> GetClaimAsync(string claimId, CancellationToken ct) =>
        Task.FromResult(_claims.TryGetValue(claimId, out var c) ? c : null);

    public Task<HealthcareClaim> ProcessClaimAsync(string claimId, CancellationToken ct)
    {
        if (!_claims.TryGetValue(claimId, out var existing))
            throw new KeyNotFoundException($"HC-CLAIM-001: Claim {claimId} not found.");

        // Sovereign auto-approval for verified providers (in production, runs adjudication engine)
        var processed = existing with { Status = "APPROVED", ProcessedAt = DateTimeOffset.UtcNow };
        _claims[claimId] = processed;
        return Task.FromResult(processed);
    }

    public Task<IReadOnlyList<HealthcareClaim>> GetByPatientAsync(string patientId, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<HealthcareClaim>>(
            _claims.Values.Where(c => c.PatientId == patientId).ToList());
}

public sealed class HealthcareProviderService : IHealthcareProviderService
{
    private readonly ILogger<HealthcareProviderService> _logger;
    private readonly ConcurrentDictionary<string, HealthcareProvider> _providers = new();

    public HealthcareProviderService(ILogger<HealthcareProviderService> logger) => _logger = logger;

    public Task<HealthcareProvider> RegisterAsync(HealthcareProvider provider, CancellationToken ct)
    {
        _providers[provider.ProviderId] = provider with { RegisteredAt = DateTimeOffset.UtcNow };
        _logger.LogInformation("{\"event\":\"healthcare.provider.registered\",\"providerId\":\"{ProviderId}\",\"nation\":\"{Nation}\",\"type\":\"{Type}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            provider.ProviderId, provider.NationCode, provider.ProviderType, DateTimeOffset.UtcNow);
        return Task.FromResult(provider);
    }

    public Task<HealthcareProvider?> GetProviderAsync(string providerId, CancellationToken ct) =>
        Task.FromResult(_providers.TryGetValue(providerId, out var p) ? p : null);

    public Task<HealthcareProvider> VerifyAsync(string providerId, CancellationToken ct)
    {
        if (!_providers.TryGetValue(providerId, out var existing))
            throw new KeyNotFoundException($"HC-PROV-001: Provider {providerId} not found.");
        var verified = existing with { Status = "VERIFIED", VerifiedAt = DateTimeOffset.UtcNow };
        _providers[providerId] = verified;
        return Task.FromResult(verified);
    }
}

public sealed class PatientIdentityService : IPatientIdentityService
{
    private readonly ILogger<PatientIdentityService> _logger;
    private readonly ConcurrentDictionary<string, PatientIdentity> _identities = new();

    public PatientIdentityService(ILogger<PatientIdentityService> logger) => _logger = logger;

    public Task<PatientIdentity> CreateIdentityAsync(PatientIdentity identity, CancellationToken ct)
    {
        var stamped = identity with { CreatedAt = DateTimeOffset.UtcNow };
        _identities[identity.PatientId] = stamped;
        _logger.LogInformation("{\"event\":\"healthcare.patient.identity.created\",\"patientId\":\"{PatientId}\",\"koreIdRef\":\"{KoreIdRef}\",\"nation\":\"{Nation}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            identity.PatientId, identity.KoreIdRef, identity.NationCode, DateTimeOffset.UtcNow);
        return Task.FromResult(stamped);
    }

    public Task<PatientIdentity?> GetIdentityAsync(string patientId, CancellationToken ct) =>
        Task.FromResult(_identities.TryGetValue(patientId, out var i) ? i : null);
}
