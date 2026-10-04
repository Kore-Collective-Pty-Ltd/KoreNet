using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Policy;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Trust;

/// <summary>
/// Spec §31 — the automated whitelisting workflow. Every step is validated in order;
/// any failure fails closed and stops the pipeline. No trust relationship may
/// silently bypass a participant's own security controls.
/// </summary>
public interface IWhitelistAutomationService
{
    Task<OnboardingResult> ProcessAsync(BankOnboardingRequest request, string correlationId, CancellationToken ct = default);
}

public sealed class WhitelistAutomationService : IWhitelistAutomationService
{
    private readonly KsscpRegistries _registries;
    private readonly IKoreNationConstitutionalGuardrail _guardrail;
    private readonly IKoreQuantumHandshake _handshake;
    private readonly IKsscpEventSink _events;

    public WhitelistAutomationService(
        KsscpRegistries registries,
        IKoreNationConstitutionalGuardrail guardrail,
        IKoreQuantumHandshake handshake,
        IKsscpEventSink events)
    {
        _registries = registries;
        _guardrail = guardrail;
        _handshake = handshake;
        _events = events;
    }

    public async Task<OnboardingResult> ProcessAsync(
        BankOnboardingRequest request, string correlationId, CancellationToken ct = default)
    {
        var stages = new List<PipelineStageResult>();
        var now = DateTimeOffset.UtcNow;

        async Task<bool> Stage(string name, Func<Task<(bool ok, string? detail)>> run)
        {
            var (ok, detail) = await run();
            stages.Add(new PipelineStageResult { Stage = name, Passed = ok, Detail = detail });
            return ok;
        }

        OnboardingResult Fail(string stage) => new()
        {
            Activated = false, Stages = stages, FailedAtStage = stage
        };

        // 1. Institution approved — must be a registered active participant.
        if (!await Stage("institution-approved", async () =>
        {
            var inst = await _registries.Institution.GetAsync(request.InstitutionId, ct);
            return (inst is { IsActive: true },
                    inst is null ? "institution not registered" : inst.IsActive ? null : "institution inactive");
        })) return Fail("institution-approved");

        // 2. Mandate validated — exists, effective, granted by this institution.
        Mandate? mandate = null;
        if (!await Stage("mandate-validated", async () =>
        {
            mandate = await _registries.Mandate.GetAsync(request.MandateId, ct);
            if (mandate is null) return (false, "mandate absent");
            if (!mandate.IsEffective(now)) return (false, "mandate revoked or expired");
            if (mandate.GrantedBy != request.InstitutionId)
                return (false, $"mandate granted by {mandate.GrantedBy}, not {request.InstitutionId}");
            return (true, null);
        })) return Fail("mandate-validated");

        // 3. Sovereignty boundary validated — requested powers within delegated scope.
        if (!await Stage("sovereignty-boundary-validated", async () =>
        {
            if (request.TargetCountryId is null) return (true, null);
            var verdict = await _guardrail.ValidateNationalAuthorityBoundaryAsync(
                new PolicyEvaluationRequest
                {
                    PolicyId = $"onboard-{request.InstitutionId}",
                    PolicyKind = "node",
                    CorrelationId = correlationId,
                    RequestedBy = request.InstitutionId,
                    TargetCountryId = request.TargetCountryId,
                    RequestedPowers = new HashSet<string>()
                }, ct);
            return (verdict.Allowed, verdict.Allowed ? null :
                string.Join("; ", verdict.Violations.Select(v => v.Detail)));
        })) return Fail("sovereignty-boundary-validated");

        // 4. AP/member ID validated — resolves to this institution.
        if (!await Stage("ap-id-validated", async () =>
        {
            var ap = await _registries.ApNumber.GetAsync(request.ApNumber, ct);
            return (ap is { Active: true } && ap.ParticipantId == request.InstitutionId,
                    ap is null ? "AP number unknown" :
                    !ap.Active ? "AP number inactive" : "AP number belongs to another participant");
        })) return Fail("ap-id-validated");

        // 5. Certificate validated — known, unrevoked, in validity window.
        if (!await Stage("certificate-validated", async () =>
        {
            var cert = await _registries.Certificate.GetAsync(request.CertificateThumbprint, ct);
            if (cert is null) return (false, "certificate unknown");
            if (cert.Revoked) return (false, "certificate revoked");
            if (!cert.IsValidAt(now)) return (false, "certificate outside validity window");
            return (true, null);
        })) return Fail("certificate-validated");

        // 6. Explicit bank consent — a consent artifact must be referenced.
        if (!await Stage("bank-consent", () => Task.FromResult(
            (!string.IsNullOrWhiteSpace(request.BankConsentReference),
             (string?)"consent reference required")))) return Fail("bank-consent");

        // 7. Constitutional policy evaluation.
        if (!await Stage("policy-evaluated", async () =>
        {
            var verdict = await _guardrail.EvaluateAsync(new PolicyEvaluationRequest
            {
                PolicyId = $"onboard-{request.InstitutionId}",
                PolicyKind = "node",
                CorrelationId = correlationId,
                RequestedBy = request.InstitutionId,
                TargetCountryId = request.TargetCountryId,
                RequestedOperations = new HashSet<string>(),
                MandateId = request.MandateId
            }, ct: ct);
            return (verdict.Allowed, verdict.Allowed ? null :
                string.Join("; ", verdict.Violations.Select(v => v.Detail)));
        })) return Fail("policy-evaluated");

        // 8. Reciprocal allowlists generated — tenant-specific, scope-specific.
        var whitelistId = $"WL-{request.InstitutionId}-{request.TenantId}";
        await _registries.Whitelist.PutAsync(whitelistId, new WhitelistEntry
        {
            EntryId = whitelistId,
            TenantId = request.TenantId,
            Principal = request.InstitutionId,
            Scopes = request.RequestedCapabilities
                .Where(c => mandate!.Scopes.Contains(c)).ToHashSet(),
            Active = true
        }, correlationId, ct);
        stages.Add(new PipelineStageResult { Stage = "reciprocal-allowlists-generated", Passed = true });
        await _events.EmitAsync(new KsscpEvent
        {
            EventType = KrptEvents.TrustWhitelistChanged,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string> { ["whitelistId"] = whitelistId }
        }, ct);

        return new OnboardingResult
        {
            Activated = false, // connectivity + handshake still pending — see BankNodeBootstrap
            Stages = stages
        };
    }
}
