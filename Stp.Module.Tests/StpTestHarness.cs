using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.Extensions.Logging.Abstractions;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Module.Tests;

/// <summary>
/// Configurable fake rail adapter — stands in the certified transport seam.
/// Inherits the base adapter's mandatory-field validation and idempotent
/// submission tracking, so tests exercise the real protection paths.
/// </summary>
public sealed class FakeAdapter : RouteAdapterBase
{
    private readonly string _rail;
    private readonly string _provider;
    private readonly IReadOnlyList<string> _required;
    private readonly Func<CanonicalTransfer, bool>? _eligibility;

    public Func<CanonicalTransfer, AdapterSubmissionResult>? SendBehaviour { get; set; }
    public Func<CanonicalTransfer, OutcomeQueryResult>? QueryBehaviour { get; set; }
    public int DispatchCount { get; private set; }
    public int QueryCount { get; private set; }

    public FakeAdapter(string rail, string provider, IReadOnlyList<string> required,
        Func<CanonicalTransfer, bool>? eligibility = null)
    {
        _rail = rail;
        _provider = provider;
        _required = required;
        _eligibility = eligibility;
    }

    public override string Rail => _rail;
    public override string Provider => _provider;
    public override IReadOnlyList<string> RequiredRoutingAttributes => _required;
    public override bool IsEligible(CanonicalTransfer transfer) => _eligibility?.Invoke(transfer) ?? true;

    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        DispatchCount++;
        var behaviour = SendBehaviour ?? (t => AdapterSubmissionResult.Accepted(
            $"{_rail}-REF-{t.PaymentId}", _rail == StpRails.DLT ? "TX_HASH" : "PROVIDER_REF",
            _rail == StpRails.DLT ? "finality-evidence" : null));
        return Task.FromResult(behaviour(transfer));
    }

    protected override Task<OutcomeQueryResult> QueryExternalOutcomeAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        QueryCount++;
        var behaviour = QueryBehaviour ?? (_ => OutcomeQueryResult.StillUnknown);
        return Task.FromResult(behaviour(transfer));
    }
}

public sealed class FakeBeneficiaryRegistry : IBeneficiaryRegistry
{
    public bool Resolvable { get; set; } = true;
    public bool DestinationApproved { get; set; } = true;

    public Task<LegalBeneficiary?> ResolveVerifiedAsync(string koreId, string beneficiaryId, CancellationToken ct)
    {
        if (!Resolvable) return Task.FromResult<LegalBeneficiary?>(null);
        return Task.FromResult<LegalBeneficiary?>(new LegalBeneficiary
        {
            BeneficiaryId = beneficiaryId,
            LegalName = StpFixtures.BeneficiaryName,
            KoreId = koreId
        });
    }

    public Task<bool> IsApprovedDestinationAsync(string beneficiaryId, ApprovedDestination destination, CancellationToken ct) =>
        Task.FromResult(DestinationApproved);
}

public sealed class FakeFundsService : IFundsService
{
    public decimal Available { get; set; } = 1_000_000m;
    public int EarmarkCount { get; private set; }

    public Task<decimal> GetAvailableAsync(FundingSource source, string currency, CancellationToken ct) =>
        Task.FromResult(Available);

    public Task<bool> TryEarmarkAsync(string paymentId, FundingSource source, decimal amount, string currency, CancellationToken ct)
    {
        if (Available < amount) return Task.FromResult(false);
        EarmarkCount++;
        return Task.FromResult(true);
    }
}

public sealed class FakeComplianceScreener : IComplianceScreener
{
    public bool Allowed { get; set; } = true;
    public Task<ComplianceDecision> ScreenAsync(CanonicalTransfer transfer, CancellationToken ct) =>
        Task.FromResult(Allowed ? ComplianceDecision.Allow : ComplianceDecision.Refuse("sanctions match"));
}

/// <summary>
/// Configurable fake bank-ack source. Default behaviour returns a verified
/// bank-issued ack matching the queried transfer (the happy path); tests
/// disable it to exercise the presettled-awaiting-ack disposition.
/// </summary>
public sealed class FakeBankAckSource : IBankAckSource
{
    private readonly Dictionary<string, BankAckEvidence> _acks = new(StringComparer.Ordinal);

    /// <summary>When set, called per query; return null for "no ack yet".</summary>
    public Func<CanonicalTransfer, BankAckEvidence?>? AckProvider { get; set; }

    /// <summary>Default: verified bank-issued ack matching the transfer.</summary>
    public static BankAckEvidence MatchingAck(CanonicalTransfer t) => new()
    {
        PaymentId = t.PaymentId,
        BankReference = $"BANKACK-{t.PaymentId}",
        Channel = "PAIN002",
        Amount = t.Amount,
        Currency = t.Currency,
        BeneficiaryId = t.Beneficiary.BeneficiaryId,
        DestinationAddress = t.Destination.Address,
        EvidenceHash = $"sha256-{t.PaymentId}",
        BankIssued = true,
        Verified = true
    };

    public Task<BankAckEvidence?> GetVerifiedAckAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        if (_acks.TryGetValue(transfer.PaymentId, out var stored))
            return Task.FromResult<BankAckEvidence?>(stored.MatchesTransfer(transfer) ? stored : null);
        var provider = AckProvider ?? MatchingAck;
        return Task.FromResult(provider(transfer));
    }

    public Task<BankAckEvidence> RecordAckAsync(BankAckEvidence ack, CancellationToken ct)
    {
        if (!ack.BankIssued || string.IsNullOrWhiteSpace(ack.EvidenceHash))
            throw new StpException(StpExceptionStates.REJECT_ROUTING_DATA,
                "bank ack must be bank-issued with an evidence reference");
        var verified = ack with { Verified = true };
        _acks[verified.PaymentId] = verified;
        return Task.FromResult(verified);
    }
}

public sealed class FakeEventPublisher : IEventPublisher
{
    public List<KoreNetEvent> Events { get; } = new();

    public Task PublishAsync<T>(T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        lock (Events) Events.Add(@event);
        return Task.CompletedTask;
    }

    public Task PublishAsync<T>(string topic, T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
        => PublishAsync(@event, cancellationToken);

    public Task PublishBatchAsync<T>(IEnumerable<T> events, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        lock (Events) Events.AddRange(events);
        return Task.CompletedTask;
    }

    public Task<bool> HealthCheckAsync(CancellationToken cancellationToken = default) => Task.FromResult(true);
}

public static class StpFixtures
{
    public const string BeneficiaryName = "Ncedo Msithini";

    public static readonly RouteCertification FullyCertified = new()
    {
        InstitutionVerified = true,
        SettlementAccountVerified = true,
        CredentialsVerified = true,
        ConnectivityPassed = true,
        BehaviourTestsPassed = true,
        GovernanceApproved = true
    };

    /// <summary>Per-rail mandatory routing attributes matching the certified adapters.</summary>
    public static readonly IReadOnlyDictionary<string, string[]> RailRequirements =
        new Dictionary<string, string[]>
        {
            [StpRails.USETTLE] = [],
            [StpRails.ISO20022] = ["debtorAgentBic", "creditorAgentBic", "creditorAccount"],
            [StpRails.DLT] = [],
            [StpRails.ACH] = ["abaRoutingNumber", "accountNumber"],
            [StpRails.FEDWIRE] = ["fedAba", "beneficiaryAccount"],
            [StpRails.EFT] = ["branchCode", "accountNumber"],
            [StpRails.PAYSHAP] = ["payShapProxyOrAccount"],
            [StpRails.SAMOS_RTGS] = ["settlementBankBic", "beneficiaryAccount"],
            [StpRails.SWIFT_CBPR_PLUS] = ["creditorAgentBic", "creditorAccount"],
            [StpRails.BANK_BOOK_TRANSFER] = ["accountNumber"],
            [StpRails.APPROVED_PARTNER_BANK] = ["partnerAccountRef"]
        };

    public static readonly IReadOnlyDictionary<string, string> RailProviders =
        new Dictionary<string, string>
        {
            [StpRails.USETTLE] = "USETTLE",
            [StpRails.ISO20022] = "ISO20022",
            [StpRails.DLT] = "DLT",
            [StpRails.ACH] = "ACH",
            [StpRails.FEDWIRE] = "FEDWIRE",
            [StpRails.EFT] = "EFT",
            [StpRails.PAYSHAP] = "PAYSHAP",
            [StpRails.SAMOS_RTGS] = "SAMOS",
            [StpRails.SWIFT_CBPR_PLUS] = "SWIFT",
            [StpRails.BANK_BOOK_TRANSFER] = "KOREBOOK",
            [StpRails.APPROVED_PARTNER_BANK] = "PARTNER"
        };

    public static CanonicalTransfer BankTransfer(
        string rail = StpRails.FEDWIRE,
        decimal amount = 10_000m,
        string currency = "USD",
        string? idempotencyKey = null,
        Dictionary<string, string>? routingAttributes = null,
        string? beneficiaryKoreId = "KORE-BEN-001")
    {
        return new CanonicalTransfer
        {
            PaymentId = $"PAY-{Guid.NewGuid():N}",
            CorrelationId = $"COR-{Guid.NewGuid():N}",
            IdempotencyKey = idempotencyKey ?? $"IDK-{Guid.NewGuid():N}",
            BeneficialHolderKoreId = "KORE-BH-001",
            Beneficiary = new LegalBeneficiary
            {
                BeneficiaryId = "BEN-001",
                LegalName = BeneficiaryName,
                KoreId = beneficiaryKoreId
            },
            Destination = new ApprovedDestination
            {
                Kind = ApprovedDestination.Kinds.BankAccount,
                Address = "ACC-123456789",
                BankIdentifiers = new Dictionary<string, string> { ["bic"] = "FEDZUS33" },
                IsApproved = true
            },
            Amount = amount,
            Currency = currency,
            Funding = new FundingSource { SourceAccountId = "VAULT-001", Kind = "VAULT" },
            PreferredRail = rail,
            RoutingAttributes = routingAttributes ?? DefaultRoutingAttributes()
        };
    }

    public static CanonicalTransfer DltTransfer(
        decimal amount = 10_000m,
        string? idempotencyKey = null,
        string network = "ETHEREUM",
        string asset = "USDT-ERC20")
    {
        return new CanonicalTransfer
        {
            PaymentId = $"PAY-{Guid.NewGuid():N}",
            CorrelationId = $"COR-{Guid.NewGuid():N}",
            IdempotencyKey = idempotencyKey ?? $"IDK-{Guid.NewGuid():N}",
            BeneficialHolderKoreId = "KORE-BH-001",
            Beneficiary = new LegalBeneficiary
            {
                BeneficiaryId = "BEN-001",
                LegalName = BeneficiaryName,
                KoreId = "KORE-BEN-001"
            },
            Destination = new ApprovedDestination
            {
                Kind = ApprovedDestination.Kinds.DltWallet,
                Address = "0xabc123def456",
                DltNetwork = network,
                DltAsset = asset,
                IsApproved = true
            },
            Amount = amount,
            Currency = asset,
            Funding = new FundingSource { SourceAccountId = "VAULT-001", Kind = "VAULT" },
            PreferredRail = StpRails.DLT,
            RoutingAttributes = new Dictionary<string, string>()
        };
    }

    /// <summary>Attributes satisfying every bank rail — failover never starves for data.</summary>
    public static Dictionary<string, string> DefaultRoutingAttributes() => new()
    {
        ["debtorAgentBic"] = "KOREZAJJ",
        ["creditorAgentBic"] = "FEDZUS33",
        ["creditorAccount"] = "ACC-123456789",
        ["abaRoutingNumber"] = "021000021",
        ["accountNumber"] = "ACC-123456789",
        ["fedAba"] = "021000021",
        ["beneficiaryAccount"] = "ACC-123456789",
        ["branchCode"] = "250655",
        ["payShapProxyOrAccount"] = "ACC-123456789",
        ["settlementBankBic"] = "SBZAZAJJ",
        ["partnerAccountRef"] = "PNR-ACC-123456789"
    };

    /// <summary>
    /// Full harness: store, funds, registry, screener, certified routes,
    /// configurable fake adapters, USETTLE, reconciliation, resolver, orchestrator.
    /// </summary>
    public sealed class Harness
    {
        public InMemoryStpStore Store { get; } = new();
        public InMemoryRouteRegistry Routes { get; } = new();
        public InMemoryKoreLedgerWriter Ledger { get; } = new();
        public FakeBeneficiaryRegistry Beneficiaries { get; } = new();
        public FakeFundsService Funds { get; } = new();
        public FakeComplianceScreener Compliance { get; } = new();
        public FakeEventPublisher Publisher { get; } = new();
        public Dictionary<string, FakeAdapter> Adapters { get; } = new(StringComparer.OrdinalIgnoreCase);
        public USettleFinalityController Usettle { get; }
        public InMemoryBankSidePoster BankSide { get; } = new();
        public FakeBankAckSource AckSource { get; } = new();
        public ManifestSettlementOrchestratorAgents OrchestratorAgents { get; } = new();
        public StpOrchestrator Orchestrator { get; }

        public Harness()
        {
            var adapters = new List<IRouteAdapter>();
            foreach (var rail in StpRails.All)
            {
                var provider = RailProviders[rail];
                var adapter = new FakeAdapter(rail, provider, RailRequirements[rail],
                    rail switch
                    {
                        StpRails.DLT => t => t.Destination.Kind == ApprovedDestination.Kinds.DltWallet,
                        StpRails.USETTLE => t => !string.IsNullOrWhiteSpace(t.Beneficiary.KoreId),
                        _ => t => t.Destination.Kind == ApprovedDestination.Kinds.BankAccount
                    });
                Adapters[rail] = adapter;
                adapters.Add(adapter);
                Routes.Upsert(new RouteEntry
                {
                    Rail = rail,
                    Provider = provider,
                    Enabled = true,
                    Certification = FullyCertified
                });
            }

            var controls = new IStpControl[]
            {
                new CanonicalShapeControl(),
                new BeneficiaryControl(Beneficiaries),
                new DestinationControl(Beneficiaries),
                new FundsControl(Funds),
                new ComplianceControl(Compliance)
            };

            Usettle = new USettleFinalityController(Ledger, NullLogger<USettleFinalityController>.Instance);
            var reconciliation = new ReconciliationEngine(Ledger, Usettle, NullLogger<ReconciliationEngine>.Instance);
            var engine = new RouteEngine(Routes, adapters);
            var resolver = new UnknownOutcomeResolver(Usettle, Ledger, adapters,
                NullLogger<UnknownOutcomeResolver>.Instance, AckSource);
            Orchestrator = new StpOrchestrator(
                Store, controls, Funds, engine, Usettle, reconciliation, resolver,
                BankSide, AckSource, OrchestratorAgents, Publisher);
        }

        public FakeAdapter AdapterFor(string rail) => Adapters[rail];
    }
}
