using System.Text.Json;
using System.Text.RegularExpressions;
using Xunit;

using AliePepStaticData = Common.Fabric.ALIE.Models.AliePepStaticData;

namespace Common.Fabric.Tests;

/// <summary>
/// A counterparty code is a brand, not a legal person. "JPMORGAN" does not identify which of the
/// 200 Morgan-named entities in the BIC directory extends the credit, and a broker-dealer is not
/// the bank: different balance sheet, different master agreement, different default waterfall.
/// These lock the ambiguity at its current extent so it cannot spread to new counterparties.
/// </summary>
public sealed class AlieCounterpartyLegalEntityTests
{
    private const string StaticDataPath = "ALIE/alie-spec/pep/opa/data.static.json";

    /// <summary>
    /// Entries that predate the legal_entity field. Identifying these is a treasury call, not an
    /// engineering one, so they are grandfathered rather than guessed at. Do NOT add to this list.
    /// </summary>
    private static readonly HashSet<string> UnidentifiedLegacyCounterparties = new(StringComparer.Ordinal)
    {
        "JPMORGAN", "GOLDMAN", "BARCLAYS", "HSBC", "LLOYDS",
        "STANDARD-BANK", "TRACE", "BLOOMBERG", "TRADEWEB", "MARKETAXESS"
    };

    // ISO 9362: 4 institution + 2 country + 2 location, optional 3 branch.
    private static readonly Regex BicPattern = new("^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$", RegexOptions.Compiled);

    private static AliePepStaticData Load() =>
        JsonSerializer.Deserialize<AliePepStaticData>(File.ReadAllText(StaticDataPath))!;

    [Fact]
    public void A_new_counterparty_must_identify_its_legal_entity()
    {
        var unidentified = Load().CounterpartyLimits
            .Where(c => c.LegalEntity is null || string.IsNullOrWhiteSpace(c.LegalEntity.Bic))
            .Select(c => c.Name)
            .ToList();

        var added = unidentified.Except(UnidentifiedLegacyCounterparties).ToList();

        Assert.True(added.Count == 0,
            $"Counterparty '{string.Join("', '", added)}' has no legal_entity. A code names a brand, " +
            "not the legal person credit is extended to. Set legal_entity.bic and .name.");
    }

    /// <summary>
    /// Keeps the grandfather list honest: once an entity is identified it must be removed from the
    /// legacy set, so the list shrinks toward empty instead of masking a regression.
    /// </summary>
    [Fact]
    public void The_grandfathered_list_does_not_outlive_the_entries_it_covers()
    {
        var data = Load();

        var stale = UnidentifiedLegacyCounterparties
            .Where(n =>
            {
                var cp = data.CounterpartyLimits.FirstOrDefault(c => c.Name == n);
                return cp is null || cp.LegalEntity is not null;
            })
            .ToList();

        Assert.True(stale.Count == 0,
            $"'{string.Join("', '", stale)}' is grandfathered but no longer needs to be (identified, or gone). " +
            "Remove it from UnidentifiedLegacyCounterparties.");
    }

    [Fact]
    public void Any_declared_legal_entity_carries_a_well_formed_bic()
    {
        foreach (var cp in Load().CounterpartyLimits.Where(c => c.LegalEntity is not null))
        {
            Assert.True(BicPattern.IsMatch(cp.LegalEntity!.Bic),
                $"{cp.Name} has BIC '{cp.LegalEntity.Bic}', which is not a valid ISO 9362 code (8 or 11 chars).");
            Assert.False(string.IsNullOrWhiteSpace(cp.LegalEntity.Name),
                $"{cp.Name} declares a BIC but no legal name; the BIC alone is not readable at review time.");
        }
    }

    // The check above is inert until an entity is declared, so the pattern is exercised directly
    // rather than left to rot into something that accepts anything.
    [Theory]
    [InlineData("BEARUS33", true)]      // J.P. Morgan Securities LLC, 8-char
    [InlineData("MLPFUS31", true)]      // Merrill Lynch, Pierce, Fenner & Smith, 8-char
    [InlineData("BCEYGB2L", true)]
    [InlineData("CHASGB22XXX", true)]   // 11-char with branch
    [InlineData("BEARUS3", false)]      // too short
    [InlineData("BEARUS333", false)]    // 9 is not a legal length
    [InlineData("BE4RUS33", false)]     // digit in the institution code
    [InlineData("BEAR0S33", false)]     // digit in the country code
    [InlineData("bearus33", false)]     // BICs are upper case
    [InlineData("", false)]
    public void Bic_pattern_accepts_only_iso_9362_codes(string bic, bool expected)
        => Assert.Equal(expected, BicPattern.IsMatch(bic));
}
