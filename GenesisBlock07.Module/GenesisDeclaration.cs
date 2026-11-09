namespace GenesisBlock07.Module;

/// <summary>
/// The October 31, 2008 Declaration — immutable provenance constants anchoring
/// Genesis Block 07 to the decentralized-whitepaper lineage.
/// </summary>
/// <remarks>
/// Publication of the decentralized whitepaper on 2008-10-31 provided the blueprint for
/// programmatic, trustless value transfer — proving that a broken financial system could
/// be bypassed entirely using mathematics and cryptography rather than institutional trust.
///
/// Genesis Block 0 is the absolute origin of the timechain: the immutable starting state
/// for peer-to-peer ledger architecture, stripping away the ability to manipulate the
/// money supply or double-spend assets.
///
/// Genesis Block 07 is the hardcoded evolution building on that root: the targeted
/// initialization point for institutional execution layers like Korechain, baking the
/// lessons of historical financial meltdowns directly into its protocol parameters.
/// </remarks>
public static class GenesisDeclaration
{
    /// <summary>October 31, 2008 — decentralized whitepaper publication (UTC).</summary>
    public static readonly DateTimeOffset DeclarationDate = new(2008, 10, 31, 0, 0, 0, TimeSpan.Zero);

    /// <summary>Genesis Block 0 — the absolute origin; immutable starting state of the peer-to-peer ledger.</summary>
    public const int OriginBlockHeight = 0;

    /// <summary>Genesis Block 07 — the hardcoded evolution; initialization point for institutional execution layers.</summary>
    public const int InstitutionalBlockHeight = 7;

    /// <summary>Institutional execution layer initialized by Genesis Block 07.</summary>
    public const string ExecutionLayer = "Korechain";

    /// <summary>Continuous research and engineering hub.</summary>
    public const string ResearchHub = "Livinci Codex Labs";

    /// <summary>Operational control hub for sovereign asset flows, native tokens and secure ledger rails.</summary>
    public const string OperationsHub = "General Benjii Command Center";

    /// <summary>Canonical manifest of the declaration, returned by GET /genesis/declaration.</summary>
    public static readonly GenesisDeclarationManifest Manifest = new(
        DeclarationDate,
        OriginBlockHeight,
        InstitutionalBlockHeight,
        ExecutionLayer,
        ResearchHub,
        OperationsHub,
        "Mathematics and cryptography over institutional trust");
}

/// <summary>Serializable view of <see cref="GenesisDeclaration"/> for API responses.</summary>
public sealed record GenesisDeclarationManifest(
    DateTimeOffset DeclarationDate,
    int OriginBlockHeight,
    int InstitutionalBlockHeight,
    string ExecutionLayer,
    string ResearchHub,
    string OperationsHub,
    string Principle);
