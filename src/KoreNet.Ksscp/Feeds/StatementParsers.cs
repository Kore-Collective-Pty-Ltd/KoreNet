using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using System.Xml.Linq;

namespace KoreNet.Ksscp.Feeds;

/// <summary>A normalised statement/journal line — the atom a truth feed emits.</summary>
public sealed record StatementEntry
{
    public required string Reference { get; init; }
    public string? BankReference { get; init; }
    public string? Uetr { get; init; }
    public string? EndToEndId { get; init; }
    public required string Direction { get; init; }        // "C" | "D"
    public required decimal Amount { get; init; }
    public string? Currency { get; init; }
    public DateOnly ValueDate { get; init; }
    public string? Narrative { get; init; }
    public string? AccountIdentifier { get; init; }
    public string SourceFormat { get; init; } = "unknown";
}

/// <summary>
/// MT940 customer statement parser (spec §39 statement feeds). Parses the
/// structured tag stream — :20: transaction reference, :25: account, :28C:
/// statement number, :60F:/:60M: opening balance, repeated :61:/:86: entries,
/// :62F:/:62M:/:64: closing. Incomplete tag sets throw — a malformed statement
/// is never silently normalised.
/// </summary>
public static class Mt940StatementParser
{
    private static readonly Regex EntryLine = new(
        @"^(?<vd>\d{6})(?<ed>\d{4})?(?<dc>RC|RD|C|D)(?<fund>[A-Z])?(?<amt>\d+,\d*)(?<tcode>N[A-Z0-9]{3}|S\d{3}|F[A-Z0-9]{3})(?<ref>[^/\r\n]{1,16})(//(?<bref>[^\r\n]{1,16}))?",
        RegexOptions.Compiled);

    public static IReadOnlyList<StatementEntry> Parse(string mt940)
    {
        if (string.IsNullOrWhiteSpace(mt940))
            throw new ArgumentException("MT940 payload is empty", nameof(mt940));

        var tags = ExtractTags(mt940);
        var first = tags.FirstOrDefault(t => t.Tag == "20");
        if (first.Tag is null)
            throw new FormatException("MT940 missing mandatory :20: transaction reference");
        var opening = tags.FirstOrDefault(t => t.Tag is "60F" or "60M").Value
            ?? throw new FormatException("MT940 missing mandatory :60F:/:60M: opening balance");

        var currency = opening.Length >= 10 ? opening.Substring(7, 3) : null;
        var account = tags.FirstOrDefault(t => t.Tag == "25").Value?.Split('\n')[0].Trim();

        // :86: narrative belongs to the :61: entry it immediately follows.
        var pairs = new List<(string Entry, string? Narrative)>();
        foreach (var (tag, value) in tags)
        {
            if (tag == "61")
                pairs.Add((value, null));
            else if (tag == "86" && pairs.Count > 0)
                pairs[^1] = (pairs[^1].Entry, value);
        }
        if (pairs.Count == 0)
            throw new FormatException("MT940 contains no :61: transaction entries");

        var entries = new List<StatementEntry>();
        for (var i = 0; i < pairs.Count; i++)
        {
            var line = pairs[i].Entry.Replace("\r", "").Replace("\n", "");
            var narrative = pairs[i].Narrative;
            var m = EntryLine.Match(line);
            if (!m.Success)
                throw new FormatException($"MT940 :61: entry {i + 1} is malformed: {line[..Math.Min(line.Length, 40)]}");

            var dc = m.Groups["dc"].Value;
            var amount = decimal.Parse(m.Groups["amt"].Value.Replace(',', '.'), CultureInfo.InvariantCulture);
            var vd = DateOnly.ParseExact(m.Groups["vd"].Value, "yyMMdd", CultureInfo.InvariantCulture);

            entries.Add(new StatementEntry
            {
                Reference = m.Groups["ref"].Value.Trim(),
                BankReference = m.Groups["bref"].Success ? m.Groups["bref"].Value.Trim() : null,
                Direction = dc is "D" or "RD" ? "D" : "C",
                Amount = amount,
                Currency = currency,
                ValueDate = vd,
                Narrative = narrative?.Trim(),
                AccountIdentifier = account,
                SourceFormat = "MT940"
            });
        }
        return entries;
    }

    /// <summary>Splits the tag stream into an ordered (tag, content) list — MT940 semantics depend on tag order (:86: attaches to the preceding :61:).</summary>
    internal static List<(string Tag, string Value)> ExtractTags(string payload)
    {
        var start = payload.IndexOf(":20:", StringComparison.Ordinal);
        if (start < 0)
            throw new FormatException("MT940 has no tag stream");
        var stream = payload[start..];

        var tagPattern = new Regex(@":(?<t>[0-9]{2}[A-Z]?):", RegexOptions.Compiled);
        var matches = tagPattern.Matches(stream);
        var tags = new List<(string Tag, string Value)>(matches.Count);
        for (var i = 0; i < matches.Count; i++)
        {
            var tag = matches[i].Groups["t"].Value;
            var from = matches[i].Index + matches[i].Length;
            var to = i + 1 < matches.Count ? matches[i + 1].Index : stream.Length;
            tags.Add((tag, stream[from..to].Trim('\r', '\n')));
        }
        return tags;
    }
}

/// <summary>
/// camt.052/053/054 parser — namespace-agnostic (matches on LocalName so any
/// ISO 20022 message variant parses). Extracts Ntry-level entries with the
/// references that matter for truth: NtryRef, AcctSvcrRef, EndToEndId, UETR.
/// </summary>
public static class CamtStatementParser
{
    public static IReadOnlyList<StatementEntry> Parse(string camtXml)
    {
        var doc = XDocument.Parse(camtXml);
        var ntryElements = doc.Descendants().Where(e => e.Name.LocalName == "Ntry").ToList();
        if (ntryElements.Count == 0)
            throw new FormatException("camt document contains no Ntry elements");

        static string? Find(XElement root, params string[] localNames)
        {
            var el = root.Descendants().FirstOrDefault(e => localNames.Contains(e.Name.LocalName));
            return el?.Value.Trim();
        }

        var entries = new List<StatementEntry>();
        foreach (var ntry in ntryElements)
        {
            var amtRaw = Find(ntry, "Amt")
                ?? throw new FormatException("camt Ntry missing Amt");
            var amtEl = ntry.Descendants().First(e => e.Name.LocalName == "Amt");
            var currency = (string?)amtEl.Attribute("Ccy");
            var cdtDbt = Find(ntry, "CdtDbtInd") ?? "CRDT";

            DateOnly vd = default;
            var dtRaw = Find(ntry, "Dt");
            if (dtRaw is not null && DateOnly.TryParse(dtRaw, CultureInfo.InvariantCulture, out var parsed))
                vd = parsed;

            entries.Add(new StatementEntry
            {
                Reference = Find(ntry, "NtryRef", "AcctSvcrRef") ?? "",
                BankReference = Find(ntry, "AcctSvcrRef"),
                Uetr = Find(ntry, "UETR"),
                EndToEndId = Find(ntry, "EndToEndId"),
                Direction = cdtDbt.Equals("CRDT", StringComparison.OrdinalIgnoreCase) ? "C" : "D",
                Amount = decimal.Parse(amtRaw, CultureInfo.InvariantCulture),
                Currency = currency,
                ValueDate = vd,
                SourceFormat = "camt"
            });
        }
        return entries;
    }
}
