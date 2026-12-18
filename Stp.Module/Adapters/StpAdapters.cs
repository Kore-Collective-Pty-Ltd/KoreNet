using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Module.Adapters;

/// <summary>
/// USETTLE internal transfer — intra-Kore ledger-to-ledger settlement.
/// </summary>
public class USettleAdapter : RouteAdapterBase
{
    public USettleAdapter(IRailGateway? gateway = null) : base(gateway) { }
    public override string Rail => StpRails.USETTLE;
    public override string Provider => "USETTLE";
    public override IReadOnlyList<string> RequiredRoutingAttributes => [];

    /// <summary>
    /// USETTLE internal transfer is for intra-Kore settlement between Kore
    /// members — it never substitutes for an external bank rail, so fallback
    /// to USETTLE can never silently change the nature of a bank payment.
    /// </summary>
    public override bool IsEligible(CanonicalTransfer t) =>
        !string.IsNullOrWhiteSpace(t.Beneficiary.KoreId);

    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

/// <summary>
/// ISO 20022 rail (pain.001/pacs.008 submission; pacs.002 status; camt.053/054
/// reporting; sese.023/024 securities settlement). Schema-based parsing only —
/// positional parsing is forbidden. Captures UETR; refuses submission when
/// mandatory routing fields are missing; creditor account is preserved
/// independently from any DLT address.
/// </summary>
public class Iso20022Adapter : RouteAdapterBase
{
    public Iso20022Adapter(IRailGateway? gateway = null) : base(gateway) { }
    public static readonly string[] SupportedMessageFamilies =
        ["pain.001", "pacs.008", "pacs.002", "camt.053", "camt.054", "sese.023", "sese.024"];

    public override string Rail => StpRails.ISO20022;
    public override string Provider => "ISO20022";

    /// <summary>Mandatory per schema: UETR-able instrument requires debtor agent + creditor agent + creditor account.</summary>
    public override IReadOnlyList<string> RequiredRoutingAttributes =>
        ["debtorAgentBic", "creditorAgentBic", "creditorAccount"];

    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.BankAccount;

    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

/// <summary>
/// DLT rail. Requires approved network + asset + approved beneficiary wallet;
/// idempotent submission; captures transaction hash; verifies final
/// destination; applies network-specific finality before settlement evidence.
/// </summary>
public class DltAdapter : RouteAdapterBase
{
    /// <summary>Approved network → minimum confirmations before finality.</summary>
    private readonly IReadOnlyDictionary<string, int> _networkFinality;

    public DltAdapter(IReadOnlyDictionary<string, int>? networkFinality = null, IRailGateway? gateway = null)
        : base(gateway)
    {
        _networkFinality = networkFinality ?? new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase)
        {
            ["BITCOIN"] = 6, ["ETHEREUM"] = 12
        };
    }

    public override string Rail => StpRails.DLT;
    public override string Provider => "DLT";
    public override IReadOnlyList<string> RequiredRoutingAttributes => [];

    public override bool IsEligible(CanonicalTransfer t)
    {
        var d = t.Destination;
        return d.Kind == ApprovedDestination.Kinds.DltWallet
            && !string.IsNullOrWhiteSpace(d.DltNetwork)
            && !string.IsNullOrWhiteSpace(d.DltAsset)
            && _networkFinality.ContainsKey(d.DltNetwork);
    }

    /// <summary>Minimum confirmations for the destination network.</summary>
    public int RequiredConfirmations(CanonicalTransfer t) =>
        _networkFinality.TryGetValue(t.Destination.DltNetwork ?? "", out var n) ? n : 0;

    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

public class AchAdapter : RouteAdapterBase
{
    public AchAdapter(IRailGateway? gateway = null) : base(gateway) { }
    public override string Rail => StpRails.ACH;
    public override string Provider => "ACH";
    public override IReadOnlyList<string> RequiredRoutingAttributes => ["abaRoutingNumber", "accountNumber"];
    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

public class FedwireAdapter : RouteAdapterBase
{
    public FedwireAdapter(IRailGateway? gateway = null) : base(gateway) { }
    public override string Rail => StpRails.FEDWIRE;
    public override string Provider => "FEDWIRE";
    public override IReadOnlyList<string> RequiredRoutingAttributes => ["fedAba", "beneficiaryAccount"];
    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

public class EftAdapter : RouteAdapterBase
{
    public EftAdapter(IRailGateway? gateway = null) : base(gateway) { }
    public override string Rail => StpRails.EFT;
    public override string Provider => "EFT";
    public override IReadOnlyList<string> RequiredRoutingAttributes => ["branchCode", "accountNumber"];
    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

public class PayShapAdapter : RouteAdapterBase
{
    public PayShapAdapter(IRailGateway? gateway = null) : base(gateway) { }
    public override string Rail => StpRails.PAYSHAP;
    public override string Provider => "PAYSHAP";
    public override IReadOnlyList<string> RequiredRoutingAttributes => ["payShapProxyOrAccount"];
    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

public class SamosRtgsAdapter : RouteAdapterBase
{
    public SamosRtgsAdapter(IRailGateway? gateway = null) : base(gateway) { }
    public override string Rail => StpRails.SAMOS_RTGS;
    public override string Provider => "SAMOS";
    public override IReadOnlyList<string> RequiredRoutingAttributes => ["settlementBankBic", "beneficiaryAccount"];
    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

public class SwiftCbprPlusAdapter : RouteAdapterBase
{
    public SwiftCbprPlusAdapter(IRailGateway? gateway = null) : base(gateway) { }
    public override string Rail => StpRails.SWIFT_CBPR_PLUS;
    public override string Provider => "SWIFT";
    public override IReadOnlyList<string> RequiredRoutingAttributes => ["creditorAgentBic", "creditorAccount"];
    public override bool IsEligible(CanonicalTransfer t) =>
        t.Destination.Kind == ApprovedDestination.Kinds.BankAccount;
    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

public class BankBookTransferAdapter : RouteAdapterBase
{
    public BankBookTransferAdapter(IRailGateway? gateway = null) : base(gateway) { }
    public override string Rail => StpRails.BANK_BOOK_TRANSFER;
    public override string Provider => "KOREBOOK";
    public override IReadOnlyList<string> RequiredRoutingAttributes => ["accountNumber"];
    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}

public class ApprovedPartnerBankAdapter : RouteAdapterBase
{
    private readonly string _partnerId;
    public ApprovedPartnerBankAdapter(string partnerId = "PARTNER", IRailGateway? gateway = null)
        : base(gateway) => _partnerId = partnerId;
    public override string Rail => StpRails.APPROVED_PARTNER_BANK;
    public override string Provider => _partnerId;
    public override IReadOnlyList<string> RequiredRoutingAttributes => ["partnerAccountRef"];
    protected override Task<AdapterSubmissionResult> DispatchExternalAsync(
        CanonicalTransfer transfer, CancellationToken ct) =>
        DispatchViaGatewayAsync(transfer, ct);
}
