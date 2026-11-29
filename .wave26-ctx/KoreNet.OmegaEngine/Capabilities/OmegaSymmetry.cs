namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Ω14 OmegaSymmetry — financial accounting integrity.
/// </summary>
/// <remarks>
/// Verifies double-entry invariants over journal data: debits equal credits
/// per entry, every line carries a valid direction and positive amount, and a
/// posted entry with an imbalance is a blocking violation — mirroring the
/// ledger schema's CK_journal_entries_balanced constraint in the Azure SQL
/// store.
/// </remarks>
public sealed class OmegaSymmetryService : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-14", "OmegaSymmetry",
        "Financial accounting integrity — double-entry invariant verification",
        ["azure-sql.ledger"], new Dictionary<string, string>
        {
            ["ledger.v1"] = "double-entry",
        });

    public enum Side { Debit, Credit }
    public sealed record JournalLine(int LineNumber, Side Direction, decimal Amount, string Currency);
    public sealed record SymmetryViolation(int LineNumber, string Rule, string Detail);

    /// <summary>Verify one journal entry's lines. Posted means balanced.</summary>
    public IReadOnlyList<SymmetryViolation> VerifyEntry(IReadOnlyList<JournalLine> lines)
    {
        var violations = new List<SymmetryViolation>();

        if (lines.Count < 2)
        {
            violations.Add(new(0, "LINE_COUNT", "a posted entry requires at least two lines"));
        }

        decimal debits = 0, credits = 0;
        var currencies = new HashSet<string>(StringComparer.Ordinal);
        foreach (var line in lines)
        {
            if (line.Amount <= 0)
            {
                violations.Add(new(line.LineNumber, "AMOUNT_POSITIVE",
                    $"amount {line.Amount} — a negative amount would silently invert the posting"));
            }
            if (line.Currency.Length != 3 || !line.Currency.All(char.IsUpper))
            {
                violations.Add(new(line.LineNumber, "CURRENCY_ISO", $"'{line.Currency}' is not ISO-4217"));
            }
            currencies.Add(line.Currency);
            if (line.Direction == Side.Debit)
            {
                debits += line.Amount;
            }
            else
            {
                credits += line.Amount;
            }
        }

        if (currencies.Count > 1)
        {
            violations.Add(new(0, "SINGLE_CURRENCY",
                $"entry spans {currencies.Count} currencies without a conversion record"));
        }

        if (debits != credits || debits == 0)
        {
            violations.Add(new(0, "BALANCED",
                $"debits {debits} != credits {credits} — an unbalanced entry cannot post"));
        }

        return violations;
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        var clean = VerifyEntry(
        [
            new(1, Side.Debit, 100.00m, "ZAR"),
            new(2, Side.Credit, 100.00m, "ZAR"),
        ]);
        var dirty = VerifyEntry(
        [
            new(1, Side.Debit, 100.00m, "ZAR"),
            new(2, Side.Credit, 99.00m, "ZAR"),   // imbalance — must be caught
            new(3, Side.Credit, -1.00m, "USD"),   // negative + second currency — must be caught
        ]);

        var operational = clean.Count == 0 && dirty.Count >= 3;
        var findings = operational
            ? (IReadOnlyList<string>)[]
            : new List<string> { $"self-verification failed: clean={clean.Count} dirty={dirty.Count}" };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational,
            new Dictionary<string, string>
            {
                ["cleanViolations"] = clean.Count.ToString(),
                ["plantedViolationsCaught"] = dirty.Count.ToString(),
            },
            findings,
            OmegaProbeDigest.Of(dirty.Select(v => $"{v.LineNumber}:{v.Rule}"))));
    }
}
