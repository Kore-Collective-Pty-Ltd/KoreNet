using System.Text.Json;
using KoreReconcile.Core.Validation;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40ReconBudgetTests
{
    [Fact]
    public void Candidate_budget_is_a_fixed_engineering_bound()
    {
        Assert.Equal(1000000, SnapshotReconciliation.MaxCandidateVisits);
    }

    [Fact]
    public void Duplicate_keys_allow_exactly_the_visit_budget()
    {
        var result = SnapshotReconciliation.Compare(Request(
            Records("internal", 1000, "shared", "0.00"),
            Records("external", 1000, "shared", "1.00")));

        Assert.Empty(Rows(result, "matched"));
        Assert.Equal(1000, Rows(result, "breaks").Count);
        Assert.All(Rows(result, "breaks"), row => Assert.Equal("AMOUNT_MISMATCH", row["reason"]));
    }

    [Fact]
    public void Duplicate_keys_reject_visit_budget_plus_one_without_returning_partial_result()
    {
        var request = Request(Records("internal", 1001, "shared", "0.00"),
            Records("external", 1000, "shared", "1.00"));
        var before = JsonSerializer.Serialize(request);
        SnapshotComparisonResult? result = null;

        var error = Assert.Throws<SnapshotComparisonException>(() =>
        {
            result = SnapshotReconciliation.Compare(request);
        });

        Assert.Equal("Comparison candidate visit limit exceeded.", error.Message);
        Assert.Null(result);
        Assert.Equal(before, JsonSerializer.Serialize(request));
        Assert.Single(Rows(SnapshotReconciliation.Compare(Request(
            Records("internal", 1, "shared", "0.00"),
            Records("external", 1, "shared", "0.00"))), "matched"));
    }

    [Theory]
    [InlineData(1413, false)]
    [InlineData(1414, true)]
    public void Repeated_exact_matches_count_consumed_candidates(int count, bool exceedsBudget)
    {
        var request = Request(Records("internal", count, "shared", "1.00"),
            Records("external", count, "shared", "1.00"));
        var visits = (long)count * (count + 1) / 2;
        Assert.Equal(exceedsBudget, visits > SnapshotReconciliation.MaxCandidateVisits);

        if (exceedsBudget)
        {
            var error = Assert.Throws<SnapshotComparisonException>(() => SnapshotReconciliation.Compare(request));
            Assert.Equal("Comparison candidate visit limit exceeded.", error.Message);
        }
        else
        {
            var result = SnapshotReconciliation.Compare(request);
            Assert.Equal(count, Rows(result, "matched").Count);
            Assert.Empty(Rows(result, "breaks"));
        }
    }

    [Theory]
    [InlineData(500, false)]
    [InlineData(501, true)]
    public void Candidate_budget_is_shared_across_keys(int secondGroupCount, bool exceedsBudget)
    {
        var request = Request(
            Records("internal-a", 500, "a", "0.00")
                .Concat(Records("internal-b", secondGroupCount, "b", "0.00")).ToArray(),
            Records("external-a", 1000, "a", "1.00")
                .Concat(Records("external-b", 1000, "b", "1.00")).ToArray());

        if (exceedsBudget)
        {
            var error = Assert.Throws<SnapshotComparisonException>(() => SnapshotReconciliation.Compare(request));
            Assert.Equal("Comparison candidate visit limit exceeded.", error.Message);
        }
        else
        {
            var result = SnapshotReconciliation.Compare(request);
            Assert.Empty(Rows(result, "matched"));
            Assert.Equal(2000, Rows(result, "breaks").Count);
        }
    }

    [Fact]
    public void Within_budget_matching_preserves_scalar_ties_mismatch_consumption_and_break_order()
    {
        var request = Request(
            [new("later", "tie", "4.00"), new("\U00010000", "tie", "2.00"),
                new("\uE000", "tie", "2.00"), new("missing", "absent", "5.00")],
            [new("remaining", "other", "9.00"), new("\U00010000", "tie", "3.00"),
                new("\uE000", "tie", "3.00")]);
        var result = SnapshotReconciliation.Compare(request);
        var breaks = Rows(result, "breaks");

        Assert.Empty(Rows(result, "matched"));
        Assert.Equal(new[] { "AMOUNT_MISMATCH", "AMOUNT_MISMATCH", "MISSING_IN_EXTERNAL",
            "MISSING_IN_EXTERNAL", "MISSING_IN_INTERNAL" }, breaks.Select(row => (string)row["reason"]));
        Assert.Equal(new[] { "\uE000", "\U00010000", "later", "missing", "remaining" },
            breaks.Select(row => (string)row["id"]));
        Assert.Equal("\uE000", breaks[0]["externalId"]);
        Assert.Equal("\U00010000", breaks[1]["externalId"]);

        var reversed = request with
        {
            Internal = request.Internal with { Records = request.Internal.Records.Reverse().ToArray() },
            External = request.External with { Records = request.External.Records.Reverse().ToArray() },
        };
        Assert.Equal(JsonSerializer.Serialize(result), JsonSerializer.Serialize(SnapshotReconciliation.Compare(reversed)));
    }

    [Theory]
    [InlineData(false, false)]
    [InlineData(false, true)]
    [InlineData(true, false)]
    [InlineData(true, true)]
    public void Oversized_context_and_record_text_fail(bool whitespace, bool recordKey)
    {
        var text = new string(whitespace ? ' ' : 'x', 1025);
        var request = Request([new("internal", recordKey ? text : "shared", "1.00")],
            [new("external", "shared", "1.00")]);
        if (!recordKey) request = request with { CorrelationId = text };

        var error = Assert.Throws<SnapshotComparisonException>(() => SnapshotReconciliation.Compare(request));
        Assert.Equal("Bounded nonblank context is required.", error.Message);
    }

    [Fact]
    public void Maximum_supplementary_scalar_text_remains_valid()
    {
        var key = string.Concat(Enumerable.Repeat("\U00010000", SnapshotReconciliation.MaxText));
        Assert.Equal(1024, key.Length);
        var result = SnapshotReconciliation.Compare(Request([new("internal", key, "1.00")],
            [new("external", key, "1.00")]));
        Assert.Equal(key, Assert.Single(Rows(result, "matched"))["key"]);
    }

    private static SnapshotRecord[] Records(string prefix, int count, string key, string amount) =>
        Enumerable.Range(0, count).Select(index => new SnapshotRecord($"{prefix}-{index:D5}", key, amount)).ToArray();

    private static List<Dictionary<string, object>> Rows(SnapshotComparisonResult result, string key) =>
        Assert.IsType<List<Dictionary<string, object>>>(result.Result[key]);

    private static SnapshotComparisonRequest Request(SnapshotRecord[] internalRecords, SnapshotRecord[] externalRecords)
    {
        var end = new DateTimeOffset(2026, 9, 12, 0, 0, 0, TimeSpan.Zero);
        return new("synthetic-correlation", "synthetic-cause", "synthetic-org", "synthetic-entity", "USD",
            end.AddMinutes(2), "0.00", "caller-supplied-unverified-policy",
            new("synthetic-org", "synthetic-entity", "internal", "synthetic-internal-evidence",
                end.AddHours(-1), end, end.AddMinutes(1), true, "USD", internalRecords),
            new("synthetic-org", "synthetic-entity", "external", "synthetic-external-evidence",
                end.AddHours(-1), end, end.AddMinutes(1), true, "USD", externalRecords));
    }
}