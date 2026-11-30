using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Base for the eleven certified rail adapters. Shared behaviour: idempotent
/// submission via the rail gateway with the transfer's idempotency key
/// propagated, and outcome querying for unknown-outcome resolution. Derived
/// adapters add only rail-mandatory routing-data validation and eligibility —
/// never a hold.
/// </summary>
public abstract class RailAdapterBase : IStpRouteAdapter
{
    private readonly IRailGateway _gateway;

    protected RailAdapterBase(string rail, string provider, IRailGateway gateway)
    {
        Rail = rail;
        Provider = provider;
        _gateway = gateway;
    }

    public string Rail { get; }
    public string Provider { get; }

    public virtual bool IsEligible(CanonicalTransfer transfer) => true;

    /// <summary>Mandatory routing-attribute keys for this rail.</summary>
    protected abstract IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer transfer);

    public virtual void ValidateRoutingData(CanonicalTransfer transfer)
    {
        var missing = RequiredRoutingKeys(transfer)
            .Where(k => string.IsNullOrWhiteSpace(transfer.RoutingAttributes.GetValueOrDefault(k)))
            .ToList();
        if (missing.Count > 0)
            throw StpException.RoutingData($"{Rail}: {string.Join(", ", missing)}");
    }

    public Task<AdapterSubmission> SubmitAsync(CanonicalTransfer transfer, CancellationToken ct)
    {
        ValidateRoutingData(transfer);
        return _gateway.SendAsync(transfer, transfer.IdempotencyKey, ct);
    }

    public Task<AdapterOutcome> QueryOutcomeAsync(CanonicalTransfer transfer, CancellationToken ct) =>
        _gateway.QueryAsync(transfer, transfer.ExternalReference, ct);
}

/// <summary>USETTLE internal transfer — common settlement-finality controller rail.</summary>
public sealed class USettleAdapter : RailAdapterBase
{
    public USettleAdapter(string provider, IRailGateway gateway)
        : base(StpRails.USETTLE, provider, gateway) { }

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) => [];

    public override void ValidateRoutingData(CanonicalTransfer transfer)
    {
        base.ValidateRoutingData(transfer);
        if (transfer.Destination.Kind == ApprovedDestination.Kinds.BankAccount &&
            string.IsNullOrWhiteSpace(transfer.Beneficiary.KoreId))
            throw StpException.RoutingData("USETTLE: beneficiary KoreID");
    }
}

/// <summary>
/// ISO 20022 rail — schema-based parsing only (positional parsing removed).
/// Supports pain.001, pacs.008, pacs.002, camt.053, camt.054, sese.023, sese.024.
/// Captures UETR; preserves creditor and ultimate-creditor semantics; creditor
/// account is kept separate from any DLT address.
/// </summary>
public sealed class Iso20022Adapter : RailAdapterBase
{
    public static readonly string[] SupportedMessageFamilies =
        ["pain.001", "pacs.008", "pacs.002", "camt.053", "camt.054", "sese.023", "sese.024"];

    public Iso20022Adapter(string provider, IRailGateway gateway)
        : base(StpRails.ISO20022, provider, gateway) { }

    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.BankAccount;

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) =>
        ["creditorName", "creditorAccount", "creditorAgentBic", "messageFamily"];

    public override void ValidateRoutingData(CanonicalTransfer transfer)
    {
        base.ValidateRoutingData(transfer);
        var family = transfer.RoutingAttributes.GetValueOrDefault("messageFamily");
        if (!SupportedMessageFamilies.Contains(family))
            throw StpException.RoutingData($"ISO20022: unsupported messageFamily '{family}'");
        // Creditor account must never be conflated with a DLT address.
        var account = transfer.RoutingAttributes.GetValueOrDefault("creditorAccount")!;
        if (transfer.RoutingAttributes.GetValueOrDefault("dltAddress") == account)
            throw StpException.RoutingData("ISO20022: creditorAccount must not equal dltAddress");
    }
}

/// <summary>
/// DLT rail — approved network + asset + beneficial-holder wallet required.
/// Captures transaction hash; network-specific finality is mandatory; the
/// normalized settlement event goes to USETTLE and reconciles against KoreLedger.
/// </summary>
public sealed class DltAdapter : RailAdapterBase
{
    /// <summary>Required confirmation depth per approved network.</summary>
    public static readonly IReadOnlyDictionary<string, int> NetworkFinalityDepth =
        new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase)
        {
            ["ETHEREUM"] = 12,
            ["BITCOIN"] = 6,
            ["KORECHAIN"] = 1,
            ["BESU"] = 1,
            ["TRON"] = 19,
            ["SOLANA"] = 32
        };

    private readonly ISet<string> _approvedNetworks;
    private readonly ISet<string> _approvedAssets;

    public DltAdapter(string provider, IRailGateway gateway,
        IEnumerable<string>? approvedNetworks = null, IEnumerable<string>? approvedAssets = null)
        : base(StpRails.DLT, provider, gateway)
    {
        _approvedNetworks = new HashSet<string>(
            approvedNetworks ?? NetworkFinalityDepth.Keys, StringComparer.OrdinalIgnoreCase);
        _approvedAssets = new HashSet<string>(
            approvedAssets ?? ["USDT-ERC20", "USDC-ERC20", "BTC", "ETH", "KORE", "99Q"],
            StringComparer.OrdinalIgnoreCase);
    }

    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.DltWallet;

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) => [];

    public override void ValidateRoutingData(CanonicalTransfer transfer)
    {
        var d = transfer.Destination;
        if (string.IsNullOrWhiteSpace(d.DltNetwork) || !_approvedNetworks.Contains(d.DltNetwork))
            throw StpException.RoutingData($"DLT: unapproved network '{d.DltNetwork}'");
        if (string.IsNullOrWhiteSpace(d.DltAsset) || !_approvedAssets.Contains(d.DltAsset))
            throw StpException.RoutingData($"DLT: unapproved asset '{d.DltAsset}'");
        if (string.IsNullOrWhiteSpace(d.Address))
            throw StpException.RoutingData("DLT: beneficiary wallet address");
        if (!NetworkFinalityDepth.ContainsKey(d.DltNetwork))
            throw StpException.RoutingData($"DLT: no finality profile for network '{d.DltNetwork}'");
        if (transfer.Amount <= 0m)
            throw StpException.RoutingData("DLT: amount must be positive");
    }
}

/// <summary>ACH rail — requires routing number + account number.</summary>
public sealed class AchAdapter : RailAdapterBase
{
    public AchAdapter(string provider, IRailGateway gateway)
        : base(StpRails.ACH, provider, gateway) { }

    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.BankAccount;

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) =>
        ["abaRoutingNumber", "accountNumber"];
}

/// <summary>Fedwire rail — requires ABA + account; same-day USD.</summary>
public sealed class FedwireAdapter : RailAdapterBase
{
    public FedwireAdapter(string provider, IRailGateway gateway)
        : base(StpRails.FEDWIRE, provider, gateway) { }

    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.BankAccount &&
        string.Equals(t.Currency, "USD", StringComparison.OrdinalIgnoreCase);

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) =>
        ["abaRoutingNumber", "accountNumber"];
}

/// <summary>EFT rail (domestic electronic funds transfer).</summary>
public sealed class EftAdapter : RailAdapterBase
{
    public EftAdapter(string provider, IRailGateway gateway)
        : base(StpRails.EFT, provider, gateway) { }

    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.BankAccount;

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) =>
        ["branchCode", "accountNumber"];
}

/// <summary>PayShap rail — South African instant payments.</summary>
public sealed class PayShapAdapter : RailAdapterBase
{
    public PayShapAdapter(string provider, IRailGateway gateway)
        : base(StpRails.PAYSHAP, provider, gateway) { }

    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.BankAccount &&
        string.Equals(t.Currency, "ZAR", StringComparison.OrdinalIgnoreCase);

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) =>
        ["accountNumber"];
}

/// <summary>SAMOS RTGS rail — SARB real-time gross settlement.</summary>
public sealed class SamosRtgsAdapter : RailAdapterBase
{
    public SamosRtgsAdapter(string provider, IRailGateway gateway)
        : base(StpRails.SAMOS_RTGS, provider, gateway) { }

    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.BankAccount &&
        string.Equals(t.Currency, "ZAR", StringComparison.OrdinalIgnoreCase);

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) =>
        ["samosParticipantId", "accountNumber"];
}

/// <summary>SWIFT CBPR+ rail — cross-border ISO 20022; captures UETR.</summary>
public sealed class SwiftCbprPlusAdapter : RailAdapterBase
{
    public SwiftCbprPlusAdapter(string provider, IRailGateway gateway)
        : base(StpRails.SWIFT_CBPR_PLUS, provider, gateway) { }

    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.BankAccount;

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) =>
        ["creditorName", "creditorAccount", "creditorAgentBic"];
}

/// <summary>Bank book-transfer rail — intra-institution ledger move.</summary>
public sealed class BankBookTransferAdapter : RailAdapterBase
{
    public BankBookTransferAdapter(string provider, IRailGateway gateway)
        : base(StpRails.BANK_BOOK_TRANSFER, provider, gateway) { }

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) =>
        ["accountNumber"];
}

/// <summary>Approved partner-bank rail — bilateral certified route.</summary>
public sealed class PartnerBankAdapter : RailAdapterBase
{
    public PartnerBankAdapter(string provider, IRailGateway gateway)
        : base(StpRails.APPROVED_PARTNER_BANK, provider, gateway) { }

    protected override IReadOnlyList<string> RequiredRoutingKeys(CanonicalTransfer t) =>
        ["partnerReference", "accountNumber"];
}
