using System.Globalization;
using System.Numerics;
using System.Text;
using System.Text.RegularExpressions;

namespace KoreReconcile.Core.Validation;

public sealed record SnapshotRecord(string Id, string Key, string Amount);

public sealed record ReconciliationSnapshot(
    string OrganizationId, string EntityId, string SourceSystem, string EvidenceReference,
    DateTimeOffset WindowStartUtc, DateTimeOffset WindowEndUtc, DateTimeOffset ObservedAtUtc,
    bool Complete, string Currency, IReadOnlyList<SnapshotRecord> Records);

public sealed record SnapshotComparisonRequest(
    string CorrelationId, string CausationId, string OrganizationId, string EntityId,
    string Currency, DateTimeOffset EvaluatedAtUtc, string Tolerance,
    string TolerancePolicyReference, ReconciliationSnapshot Internal, ReconciliationSnapshot External);

public sealed record SnapshotComparisonResult(
    string CorrelationId, string CausationId, DateTimeOffset TimestampUtc,
    IReadOnlyDictionary<string, object> Result)
{
    public string ContractVersion => "1.0.0";
    public string Scope => "supplied-snapshot-comparison";
    public string Provenance => "caller-supplied-unverified";
    public bool SourceAuthenticityVerified => false;
    public bool SourceCompletenessVerified => false;
    public bool TolerancePolicyVerified => false;
    public bool SettlementVerified => false;
}

public sealed class SnapshotComparisonException(string message) : Exception(message);

public static class SnapshotReconciliation
{
    public const int MaxRecords = 10000;
    public const int MaxText = 512;
    public const int MaxAmountDigits = 128;
    /// <summary>
    /// Fixed engineering work bound per comparison, not caller-configurable policy.
    /// Counts every candidate visited, including consumed records; exhaustion throws without a partial result.
    /// </summary>
    public const int MaxCandidateVisits = 1000000;

    private static readonly IReadOnlyDictionary<string, int> CurrencyScales =
        new Dictionary<string, int>(StringComparer.Ordinal)
        {
            ["USD"] = 2, ["EUR"] = 2, ["GBP"] = 2, ["ZAR"] = 2, ["AED"] = 2,
            ["CHF"] = 2, ["AUD"] = 2, ["CAD"] = 2, ["SGD"] = 2, ["HKD"] = 2,
            ["CNY"] = 2, ["NGN"] = 2, ["KES"] = 2, ["INR"] = 2, ["NZD"] = 2,
            ["SEK"] = 2, ["NOK"] = 2, ["DKK"] = 2, ["PLN"] = 2, ["MXN"] = 2,
            ["BRL"] = 2, ["JPY"] = 0, ["KRW"] = 0, ["BHD"] = 3, ["KWD"] = 3,
            ["OMR"] = 3, ["TND"] = 3,
        };

    private sealed record ParsedRecord(string Id, string Key, BigInteger Units, bool NegativeZero);

    public static SnapshotComparisonResult Compare(SnapshotComparisonRequest request, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();
        if (request is null) throw new SnapshotComparisonException("Typed comparison request is required.");
        foreach (var value in new[] { request.CorrelationId, request.CausationId, request.OrganizationId,
                     request.EntityId, request.TolerancePolicyReference }) ValidateText(value);
        RequireUtc(request.EvaluatedAtUtc);
        if (request.Currency is null || !CurrencyScales.TryGetValue(request.Currency, out var scale))
            throw new SnapshotComparisonException("Explicit supported uppercase currency is required.");

        var tolerance = ParseAmount(request.Tolerance, scale);
        if (tolerance.Units.Sign < 0) throw new SnapshotComparisonException("Tolerance must be non-negative.");
        var internalRecords = ParseSnapshot(request.Internal, request, scale, ct);
        var externalRecords = ParseSnapshot(request.External, request, scale, ct);
        if (request.Internal.EvidenceReference == request.External.EvidenceReference)
            throw new SnapshotComparisonException("Distinct evidence references are required.");
        if (request.Internal.WindowStartUtc != request.External.WindowStartUtc ||
            request.Internal.WindowEndUtc != request.External.WindowEndUtc)
            throw new SnapshotComparisonException("Source observation windows must match.");
        if (internalRecords.Length == 0 && externalRecords.Length == 0)
            throw new SnapshotComparisonException("Both input sources are empty.");

        var byKey = externalRecords.GroupBy(record => record.Key, StringComparer.Ordinal)
            .ToDictionary(group => group.Key, group => group.ToArray(), StringComparer.Ordinal);
        var usedExternal = new HashSet<string>(StringComparer.Ordinal);
        var matched = new List<Dictionary<string, object>>();
        var breaks = new List<Dictionary<string, object>>();
        var total = BigInteger.Zero;
        var candidateVisits = 0;
        foreach (var internalRecord in internalRecords)
        {
            ct.ThrowIfCancellationRequested();
            ParsedRecord? best = null;
            BigInteger? distance = null;
            if (byKey.TryGetValue(internalRecord.Key, out var candidates))
            {
                foreach (var candidate in candidates)
                {
                    ct.ThrowIfCancellationRequested();
                    if (candidateVisits == MaxCandidateVisits)
                        throw new SnapshotComparisonException("Comparison candidate visit limit exceeded.");
                    candidateVisits++;
                    if (usedExternal.Contains(candidate.Id)) continue;
                    var candidateDistance = BigInteger.Abs(candidate.Units - internalRecord.Units);
                    if (distance is null || candidateDistance < distance.Value)
                    {
                        best = candidate;
                        distance = candidateDistance;
                    }
                    if (candidateDistance.IsZero) break;
                }
            }
            if (best is null)
            {
                breaks.Add(Break("MISSING_IN_EXTERNAL", "internal", internalRecord));
                continue;
            }

            usedExternal.Add(best.Id);
            var variance = distance!.Value;
            if (variance <= tolerance.Units)
            {
                matched.Add(new Dictionary<string, object>
                {
                    ["internalId"] = internalRecord.Id, ["externalId"] = best.Id, ["key"] = internalRecord.Key,
                    ["status"] = variance.IsZero ? "EXACT" : "WITHIN_TOLERANCE",
                    ["internalAmount"] = Money(internalRecord.Units, internalRecord.NegativeZero),
                    ["externalAmount"] = Money(best.Units, best.NegativeZero), ["variance"] = Money(variance),
                });
                total += internalRecord.Units;
            }
            else
            {
                var discrepancy = Break("AMOUNT_MISMATCH", "both", internalRecord);
                discrepancy["externalId"] = best.Id;
                discrepancy["externalAmount"] = Money(best.Units, best.NegativeZero);
                discrepancy["variance"] = Money(variance);
                breaks.Add(discrepancy);
            }
        }
        foreach (var externalRecord in externalRecords)
        {
            ct.ThrowIfCancellationRequested();
            if (!usedExternal.Contains(externalRecord.Id))
                breaks.Add(Break("MISSING_IN_INTERNAL", "external", externalRecord));
        }

        return new SnapshotComparisonResult(request.CorrelationId, request.CausationId, request.EvaluatedAtUtc,
            new Dictionary<string, object>
            {
                ["currency"] = request.Currency, ["tolerance"] = Money(tolerance.Units, tolerance.NegativeZero),
                ["matched"] = matched, ["breaks"] = breaks,
                ["summary"] = new Dictionary<string, object>
                {
                    ["internalCount"] = internalRecords.Length, ["externalCount"] = externalRecords.Length,
                    ["matchedCount"] = matched.Count, ["breakCount"] = breaks.Count,
                    ["matchedTotal"] = Money(total), ["reconciled"] = breaks.Count == 0,
                },
            });

        Dictionary<string, object> Money(BigInteger units, bool negativeZero = false) => new()
        {
            ["amount"] = FormatAmount(units, scale, negativeZero), ["currency"] = request.Currency,
        };
        Dictionary<string, object> Break(string reason, string side, ParsedRecord record) => new()
        {
            ["reason"] = reason, ["side"] = side, ["id"] = record.Id, ["key"] = record.Key,
            ["amount"] = Money(record.Units, record.NegativeZero),
        };
    }

    private static ParsedRecord[] ParseSnapshot(ReconciliationSnapshot snapshot, SnapshotComparisonRequest request,
        int scale, CancellationToken ct)
    {
        if (snapshot is null) throw new SnapshotComparisonException("Typed source snapshots are required.");
        foreach (var value in new[] { snapshot.OrganizationId, snapshot.EntityId, snapshot.SourceSystem, snapshot.EvidenceReference })
            ValidateText(value);
        if (snapshot.OrganizationId != request.OrganizationId || snapshot.EntityId != request.EntityId || snapshot.Currency != request.Currency)
            throw new SnapshotComparisonException("Source context does not match request.");
        if (!snapshot.Complete) throw new SnapshotComparisonException("Source completeness must be explicitly asserted.");
        RequireUtc(snapshot.WindowStartUtc);
        RequireUtc(snapshot.WindowEndUtc);
        RequireUtc(snapshot.ObservedAtUtc);
        if (!(snapshot.WindowStartUtc < snapshot.WindowEndUtc && snapshot.WindowEndUtc <= snapshot.ObservedAtUtc &&
              snapshot.ObservedAtUtc <= request.EvaluatedAtUtc))
            throw new SnapshotComparisonException("Invalid source observation window.");
        if (snapshot.Records is null || snapshot.Records.Count > MaxRecords)
            throw new SnapshotComparisonException("Source record limit exceeded.");
        var parsed = new List<ParsedRecord>();
        var ids = new HashSet<string>(StringComparer.Ordinal);
        foreach (var record in snapshot.Records)
        {
            ct.ThrowIfCancellationRequested();
            if (parsed.Count == MaxRecords) throw new SnapshotComparisonException("Source record limit exceeded.");
            if (record is null) throw new SnapshotComparisonException("Typed records are required.");
            ValidateText(record.Id);
            ValidateText(record.Key);
            if (!ids.Add(record.Id)) throw new SnapshotComparisonException("Duplicate source record ID.");
            var amount = ParseAmount(record.Amount, scale);
            parsed.Add(new ParsedRecord(record.Id, record.Key, amount.Units, amount.NegativeZero));
        }
        return parsed.OrderBy(record => record.Units).ThenBy(record => record.Id, UnicodeScalarComparer.Instance).ToArray();
    }

    private static (BigInteger Units, bool NegativeZero) ParseAmount(string value, int scale)
    {
        if (value is null || value.Length > MaxAmountDigits + 2 ||
            !Regex.IsMatch(value, @"\A-?[0-9]+(?:\.[0-9]+)?\z", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1)))
            throw new SnapshotComparisonException("Amount must be a bounded decimal string.");
        if (value.Count(char.IsAsciiDigit) > MaxAmountDigits)
            throw new SnapshotComparisonException("Amount precision exceeds comparison contract.");
        var point = value.IndexOf('.');
        var fractionDigits = point < 0 ? 0 : value.Length - point - 1;
        if (fractionDigits > scale) throw new SnapshotComparisonException("Amount exceeds currency scale.");
        var coefficient = BigInteger.Parse(value.Replace(".", "", StringComparison.Ordinal), CultureInfo.InvariantCulture);
        return (coefficient * BigInteger.Pow(10, scale - fractionDigits), coefficient.IsZero && value.StartsWith('-'));
    }

    private static string FormatAmount(BigInteger units, int scale, bool negativeZero)
    {
        var digits = BigInteger.Abs(units).ToString(CultureInfo.InvariantCulture).PadLeft(scale + 1, '0');
        return (units.Sign < 0 || (units.IsZero && negativeZero) ? "-" : "") +
            (scale == 0 ? digits : digits.Insert(digits.Length - scale, "."));
    }

    private static void RequireUtc(DateTimeOffset value)
    {
        if (value.Offset != TimeSpan.Zero || value.Ticks % 10 != 0)
            throw new SnapshotComparisonException("UTC timestamps with microsecond precision are required.");
    }

    private static void ValidateText(string value)
    {
        if (value is null || value.Length > MaxText * 2)
            throw new SnapshotComparisonException("Bounded nonblank context is required.");
        if (string.IsNullOrWhiteSpace(value) || value.EnumerateRunes().Count() > MaxText ||
            value.Any(character => character < 32 || character == 127))
            throw new SnapshotComparisonException("Bounded nonblank context is required.");
        for (var index = 0; index < value.Length; index++)
        {
            if (!char.IsSurrogate(value[index])) continue;
            if (!char.IsHighSurrogate(value[index]) || index + 1 >= value.Length || !char.IsLowSurrogate(value[++index]))
                throw new SnapshotComparisonException("Context must contain valid Unicode.");
        }
    }

    private sealed class UnicodeScalarComparer : IComparer<string>
    {
        public static UnicodeScalarComparer Instance { get; } = new();
        public int Compare(string? left, string? right)
        {
            using var leftRunes = (left ?? "").EnumerateRunes().GetEnumerator();
            using var rightRunes = (right ?? "").EnumerateRunes().GetEnumerator();
            while (leftRunes.MoveNext())
            {
                if (!rightRunes.MoveNext()) return 1;
                var difference = leftRunes.Current.Value.CompareTo(rightRunes.Current.Value);
                if (difference != 0) return difference;
            }
            return rightRunes.MoveNext() ? -1 : 0;
        }
    }
}