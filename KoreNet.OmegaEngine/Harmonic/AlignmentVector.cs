namespace KoreNet.OmegaEngine.Harmonic;

/// <summary>Per-dimension alignment state for the §16 evaluation.</summary>
public enum AlignmentState
{
    Aligned,
    Drifted,
    Conflicted,
    Unknown,
}

/// <summary>
/// §16 multidimensional Alignment Vector. Evaluates consistency across the
/// twelve harmonic dimensions; a vector is only fully aligned when every
/// evaluated dimension is aligned — unknowns count against alignment, they do
/// not pass silently.
/// </summary>
public sealed record AlignmentVector(IReadOnlyDictionary<string, AlignmentState> Dimensions)
{
    /// <summary>The twelve §16 dimensions.</summary>
    public static readonly IReadOnlyList<string> Required =
    [
        "evidence", "authority", "ledger", "time", "asset", "custody",
        "liquidity", "settlement", "identity", "jurisdiction", "compliance",
        "dependencies",
    ];

    public bool FullyAligned =>
        Required.All(d => Dimensions.TryGetValue(d, out var s) && s == AlignmentState.Aligned);

    public IReadOnlyList<string> Misaligned =>
        Required.Where(d => !Dimensions.TryGetValue(d, out var s) || s != AlignmentState.Aligned)
                .ToList();
}
