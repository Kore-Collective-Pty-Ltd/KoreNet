using System.Collections.Concurrent;
using System.Security.Cryptography;
using FluentAssertions;
using KoreNet.OmegaEngine.Harmonic;
using KoreNet.OmegaEngine.Omega777;

namespace KoreNet.OmegaEngine.Tests.Omega777;

/// <summary>Deterministic clock for controlled tests.</summary>
internal sealed class ManualClock(DateTimeOffset start) : TimeProvider
{
    public DateTimeOffset Now { get; set; } = start;
    public override DateTimeOffset GetUtcNow() => Now;
    public void Advance(TimeSpan by) => Now += by;
}

/// <summary>Test bank adapter: records every transmission and remembers what the bank accepted.</summary>
internal sealed class RecordingBank : IBankTransport
{
    private int _calls;
    public int Calls => _calls;
    public ConcurrentDictionary<string, string> AcceptedByBank { get; } = new();
    public Func<OutboundInstruction, BankTransmissionResult>? Behaviour { get; set; }

    public Task<BankTransmissionResult> TransmitAsync(OutboundInstruction instruction, string idempotencyKey, CancellationToken ct = default)
    {
        Interlocked.Increment(ref _calls);
        var result = Behaviour?.Invoke(instruction)
                     ?? BankTransmissionResult.Accept($"BANKREF-{instruction.InstructionId}");
        if (result.Accepted)
            AcceptedByBank[instruction.InstructionId] = result.BankReference!;
        return Task.FromResult(result);
    }
}

/// <summary>Test ULL sink: idempotent per instruction, counts real postings.</summary>
internal sealed class RecordingUll : IUllPostingSink
{
    private int _postings;
    public int Postings => _postings;
    private readonly ConcurrentDictionary<string, string> _records = new();

    public Task<string> PostOnceAsync(UllPostingRequest request, CancellationToken ct = default) =>
        Task.FromResult(_records.GetOrAdd(request.InstructionId, id =>
        {
            Interlocked.Increment(ref _postings);
            return $"ULL-{id}";
        }));
}

/// <summary>
/// Composes the full Omega777 control stack over in-memory stores with
/// freshly generated signing keys (no key material is committed).
/// </summary>
internal sealed class Omega777Harness
{
    public const string Environment = "prod-za";
    public const string RouteA = "fnb-iso20022";
    public const string RouteB = "capitec-h2h";
    public const string Rail = "iso20022";
    public const string Institution = "inst-kore-collective";
    public const string CertA = "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90";
    public static readonly string DigestV1 = "sha256:" + new string('1', 64);
    public static readonly string DigestV2 = "sha256:" + new string('2', 64);

    public ManualClock Clock { get; } = new(new DateTimeOffset(2026, 12, 13, 8, 0, 0, TimeSpan.Zero));
    public HmacSha256SealSigner Owner { get; } = new(RandomNumberGenerator.GetBytes(32), "owner:platform");
    public HmacSha256SealSigner Approver { get; } = new(RandomNumberGenerator.GetBytes(32), "approver:independent-risk");
    public InMemoryReleaseDecisionStore Decisions { get; } = new();
    public InMemoryRouteRegistry Routes { get; } = new();
    public InMemoryRouteFindingStore Findings { get; } = new();
    public InMemoryOmega777AuditSink Audit { get; } = new();
    public InMemorySentinelFindingSink Sentinel { get; } = new();
    public InMemoryInstitutionMandateSource Mandates { get; } = new();
    public InMemoryMandateUsageLedger Usage { get; } = new();
    public InMemoryInstructionJournal Journal { get; } = new();
    public ReleaseAuthorityTrust Trust { get; }
    public ReleaseAuthorityVerifier Verifier { get; }
    public IRuntimeReleaseIdentity Runtime { get; private set; } = new RuntimeReleaseIdentity(DigestV1, Environment);

    public Omega777Harness()
    {
        Trust = new ReleaseAuthorityTrust(
            [Owner],
            [new ReleaseApprover(Approver, ["audit"]),
             // The owner is also registered as an approver to prove MQSGA independence refuses it.
             new ReleaseApprover(Owner, ["audit"])],
            requiredIndependentApprovals: 1);
        Verifier = new ReleaseAuthorityVerifier(Trust);
        Mandates.Put(DefaultMandate());
    }

    public static InstitutionMandate DefaultMandate(decimal perInstructionLimit = 1_000_000m, decimal? cumulative = null) => new(
        "mandate-001", Institution, MandateStatus.Active,
        new DateTimeOffset(2026, 1, 1, 0, 0, 0, TimeSpan.Zero), new DateTimeOffset(2027, 1, 1, 0, 0, 0, TimeSpan.Zero),
        new HashSet<string> { RouteA, RouteB }, new HashSet<string>(StringComparer.OrdinalIgnoreCase) { Rail },
        new HashSet<string> { "ZAR" }, perInstructionLimit, cumulative, 2,
        new HashSet<string> { "signer:cfo", "signer:treasurer", "signer:director" }, 1);

    public void UpgradeRuntime(string digest) => Runtime = new RuntimeReleaseIdentity(digest, Environment);

    public RouteActivationService Activation() =>
        new(Verifier, Runtime, Decisions, Routes, Findings, Audit, Clock);

    public RouteAssuranceMonitor Monitor() => new(Routes, Findings, Sentinel, Audit);

    public Omega777OutboundExecutionGate Gate() =>
        new(Runtime, Routes, Decisions, Verifier, Findings, new MandateEnforcer(Mandates, Usage), Audit, Clock);

    public RecoverableInstructionDispatcher Dispatcher(
        IInstructionJournal? journal = null, RailRecoveryProfiles? profiles = null, IBankStatusEnquiry? enquiry = null) =>
        new(Gate(), journal ?? Journal, profiles ?? RailRecoveryProfiles.None, Audit, enquiry, Clock);

    public ScopedReleaseDecision Decision(
        IReadOnlyList<string> routes, string? digest = null, bool withApproval = true,
        HmacSha256SealSigner? approver = null, string id = "go-001")
    {
        var unsigned = new ScopedReleaseDecision(
            id, ReleaseVerdict.Go, digest ?? DigestV1, Environment, routes,
            Clock.Now.AddMinutes(-5), Clock.Now.AddDays(7), null, []);
        var signed = unsigned with { OwnerAuthorisation = unsigned.SignWith(Owner) };
        return withApproval
            ? signed with { IndependentApprovals = [unsigned.SignWith(approver ?? Approver)] }
            : signed;
    }

    public static RouteApprovalConditions Conditions() => new(CertA, null, ["mandate-001"]);

    public Task<ControlDecision> ActivateAsync(string route, ScopedReleaseDecision decision) =>
        Activation().ActivateAsync(new RouteActivationRequest(
            route, "operator:release-manager", ExecutionPath.Operator, "corr-activate", Conditions(), decision));

    public async Task ActivateBothRoutesAsync()
    {
        var go = Decision([RouteA, RouteB]);
        (await ActivateAsync(RouteA, go)).Allowed.Should().BeTrue();
        (await ActivateAsync(RouteB, go)).Allowed.Should().BeTrue();
    }

    public static OutboundInstruction Instruction(
        string id = "TRN-0001", string route = RouteA, decimal amount = 250_000m, string currency = "ZAR",
        ExecutionPath path = ExecutionPath.Api, string? institution = Institution,
        IReadOnlyList<string>? signers = null) =>
        new(id, $"corr-{id}", institution, route, Rail, currency, amount, "62000000001",
            signers ?? ["signer:cfo", "signer:treasurer"], path,
            new Guid(MD5.HashData(System.Text.Encoding.UTF8.GetBytes(id))).ToString());
}
