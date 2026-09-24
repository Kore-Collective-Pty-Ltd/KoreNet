using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40RecoveryTests
{
    private static readonly string Hash = new('a', 64);

    private static SuppliedRecoveryComparisonRequest Request(
        IReadOnlyList<SuppliedRecoveryEntry>? before = null, IReadOnlyList<SuppliedRecoveryEntry>? after = null) =>
        new("correlation", "cause", new DateTimeOffset(2026, 1, 1, 0, 0, 0, TimeSpan.Zero), "tenant", "entity",
            new(new("backup-source", "tenant", "entity", "before-ref"), true,
                before ?? [new("folder/file.dat", 42, Hash)]),
            new(new("recovery-source", "tenant", "entity", "after-ref"), true,
                after ?? [new("folder/file.dat", 42, Hash)]));

    [Fact]
    public void Complete_equal_manifests_are_only_supplied_equality()
    {
        var request = Request();
        var result = SuppliedRecoveryComparison.Compare(request);
        Assert.True(result.SuppliedManifestsEqual);
        Assert.Equal(1, result.UnchangedCount);
        Assert.Equal(request.EvaluatedAtUtc, result.TimestampUtc);
        Assert.Equal(request.CorrelationId, result.CorrelationId);
        Assert.Equal(request.CausationId, result.CausationId);
        Assert.Equal("caller-supplied-unverified", result.Provenance);
        Assert.False(result.SourceAuthenticityVerified);
        Assert.False(result.SourceCompletenessVerified);
        Assert.False(result.FileContentsVerified);
        Assert.False(result.RestorationVerified);
        Assert.False(result.DisasterRecoveryVerified);
        var json = JsonSerializer.Serialize(result);
        Assert.DoesNotContain("folder/file.dat", json);
        Assert.DoesNotContain(Hash, json);
        Assert.DoesNotContain("before-ref", json);
        Assert.DoesNotContain("backup-source", json);
    }

    [Fact]
    public void Missing_extra_and_corrupt_entries_have_exact_per_file_counts()
    {
        var request = Request(
            [new("same", 0, Hash), new("missing", 1, Hash), new("size", long.MaxValue, Hash),
             new("hash", 7, Hash), new("both", 8, Hash)],
            [new("same", 0, Hash), new("extra", 1, Hash), new("size", long.MaxValue - 1, Hash),
             new("hash", 7, new string('b', 64)), new("both", 9, new string('c', 64))]);
        var original = JsonSerializer.Serialize(request);
        var result = SuppliedRecoveryComparison.Compare(request);
        Assert.Equal(5, result.BeforeCount);
        Assert.Equal(5, result.AfterCount);
        Assert.Equal(1, result.UnchangedCount);
        Assert.Equal(1, result.MissingCount);
        Assert.Equal(1, result.ExtraCount);
        Assert.Equal(3, result.ChangedCount);
        Assert.False(result.SuppliedManifestsEqual);
        Assert.Equal(result, SuppliedRecoveryComparison.Compare(request with
        {
            Before = request.Before with { Entries = request.Before.Entries.Reverse().ToArray() },
            After = request.After with { Entries = request.After.Entries.Reverse().ToArray() },
        }));
        Assert.Equal(original, JsonSerializer.Serialize(request));
    }

    [Fact]
    public void Complete_empty_and_one_sided_manifests_compare_without_restoration_claims()
    {
        var empty = SuppliedRecoveryComparison.Compare(Request([], []));
        Assert.True(empty.SuppliedManifestsEqual);
        Assert.Equal(0, empty.BeforeCount);
        Assert.Equal((0, 0, 0, 0, 0),
            (empty.AfterCount, empty.UnchangedCount, empty.MissingCount, empty.ExtraCount, empty.ChangedCount));
        Assert.False(empty.RestorationVerified);
        var missing = SuppliedRecoveryComparison.Compare(Request(after: []));
        Assert.Equal((1, 0, 0, 1, 0, 0),
            (missing.BeforeCount, missing.AfterCount, missing.UnchangedCount,
                missing.MissingCount, missing.ExtraCount, missing.ChangedCount));
        var extra = SuppliedRecoveryComparison.Compare(Request(before: []));
        Assert.Equal((0, 1, 0, 0, 1, 0),
            (extra.BeforeCount, extra.AfterCount, extra.UnchangedCount,
                extra.MissingCount, extra.ExtraCount, extra.ChangedCount));
    }

    [Fact]
    public void Independent_permutations_preserve_asymmetric_counts_and_swapped_counts()
    {
        var before = new SuppliedRecoveryEntry[]
        {
            new("File", long.MaxValue, Hash), new("file", 0, Hash),
            new("missing-one", 1, Hash), new("missing-two", 2, Hash),
        };
        var after = new SuppliedRecoveryEntry[]
        {
            new("File", long.MaxValue, Hash), new("file", 1, new string('b', 64)),
            new("extra", 0, Hash),
        };
        var request = Request(before, after);
        var expected = new SuppliedRecoveryComparisonResult(
            request.CorrelationId, request.CausationId, request.EvaluatedAtUtc, 4, 3, 1, 2, 1, 1);
        var original = JsonSerializer.Serialize(request);
        foreach (var beforeOrder in Permutations(before))
        {
            foreach (var afterOrder in Permutations(after))
            {
                var result = SuppliedRecoveryComparison.Compare(Request(beforeOrder, afterOrder));
                Assert.Equal(expected, result);
                Assert.Equal(result.BeforeCount, result.UnchangedCount + result.ChangedCount + result.MissingCount);
                Assert.Equal(result.AfterCount, result.UnchangedCount + result.ChangedCount + result.ExtraCount);
                Assert.False(result.SuppliedManifestsEqual);
                Assert.Equal(expected with { BeforeCount = 3, AfterCount = 4, MissingCount = 1, ExtraCount = 2 },
                    SuppliedRecoveryComparison.Compare(Request(afterOrder, beforeOrder)));
            }
        }
        Assert.Equal(original, JsonSerializer.Serialize(request));
    }

    private static IEnumerable<SuppliedRecoveryEntry[]> Permutations(SuppliedRecoveryEntry[] entries)
    {
        if (entries.Length == 0)
        {
            yield return [];
            yield break;
        }
        for (var index = 0; index < entries.Length; index++)
        {
            var remaining = entries.Where((_, position) => position != index).ToArray();
            foreach (var suffix in Permutations(remaining))
                yield return new[] { entries[index] }.Concat(suffix).ToArray();
        }
    }

    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    public void Duplicate_paths_on_either_side_are_rejected(int side)
    {
        var request = Request();
        var duplicate = request.Before with { Entries = [new("dup", 1, Hash), new("dup", 2, Hash)] };
        Assert.Throws<SuppliedRecoveryComparisonException>(() => SuppliedRecoveryComparison.Compare(side == 0
            ? request with { Before = duplicate }
            : request with { After = duplicate with { Source = request.After.Source } }));
    }

    [Theory]
    [InlineData(0, false)]
    [InlineData(0, true)]
    [InlineData(1, false)]
    [InlineData(1, true)]
    public void Ancestor_files_on_either_side_are_rejected_in_both_orders(int side, bool reverse)
    {
        foreach (var ancestor in new[] { "a", "folder/a" })
        {
            foreach (var descendant in new[] { ancestor + "/b", ancestor + "/b/c" })
            {
                var entries = new SuppliedRecoveryEntry[]
                {
                    new(ancestor, 0, Hash), new(ancestor + "-", 0, Hash),
                    new(ancestor + ".dat", 0, Hash), new(descendant, 0, Hash),
                };
                if (reverse)
                    Array.Reverse(entries);
                var request = side == 0 ? Request(before: entries) : Request(after: entries);
                var error = Assert.Throws<SuppliedRecoveryComparisonException>(() =>
                    SuppliedRecoveryComparison.Compare(request));
                Assert.Equal("Invalid supplied recovery comparison input.", error.Message);
            }
        }
    }

    [Fact]
    public void Shared_directories_and_nonancestor_prefixes_remain_valid()
    {
        var entries = new SuppliedRecoveryEntry[]
        {
            new("a", 0, Hash), new("ab/c", 0, Hash), new("a-/b", 0, Hash),
            new("a.dat/b", 0, Hash), new("A/b", 0, Hash),
            new("folder/b", 0, Hash), new("folder/c", 0, Hash),
        };
        var result = SuppliedRecoveryComparison.Compare(Request(entries, entries.Reverse().ToArray()));
        Assert.True(result.SuppliedManifestsEqual);
        Assert.Equal(entries.Length, result.UnchangedCount);
        var changed = SuppliedRecoveryComparison.Compare(Request([new("a", 0, Hash)], [new("a/b", 0, Hash)]));
        Assert.Equal(1, changed.MissingCount);
        Assert.Equal(1, changed.ExtraCount);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    public void Multiple_file_ancestors_fail_in_every_permutation_without_mutating_input(int side)
    {
        var entries = new SuppliedRecoveryEntry[]
        {
            new("root/node", 0, Hash), new("root/node/leaf", 0, Hash),
            new("root/node/leaf/deep", 0, Hash),
        };
        foreach (var order in Permutations(entries))
        {
            var request = side == 0 ? Request(before: order) : Request(after: order);
            var original = JsonSerializer.Serialize(request);
            var error = Assert.Throws<SuppliedRecoveryComparisonException>(() =>
                SuppliedRecoveryComparison.Compare(request));
            Assert.Equal("Invalid supplied recovery comparison input.", error.Message);
            Assert.Equal(original, JsonSerializer.Serialize(request));
        }
    }

    [Theory]
    [InlineData(0, 254)]
    [InlineData(0, 255)]
    [InlineData(0, 256)]
    [InlineData(1, 254)]
    [InlineData(1, 255)]
    [InlineData(1, 256)]
    public void Nested_segment_length_boundary_applies_to_directories_and_files(int side, int length)
    {
        var segment = new string('x', length);
        foreach (var path in new[] { "root/" + segment, "root/" + segment + "/leaf" })
        {
            var entries = new SuppliedRecoveryEntry[] { new(path, 0, Hash) };
            var request = side == 0 ? Request(before: entries) : Request(after: entries);
            if (length > 255)
            {
                var error = Assert.Throws<SuppliedRecoveryComparisonException>(() =>
                    SuppliedRecoveryComparison.Compare(request));
                Assert.Equal("Invalid supplied recovery comparison input.", error.Message);
            }
            else
            {
                var result = SuppliedRecoveryComparison.Compare(request);
                Assert.Equal((1, 1, 0, 1, 1, 0),
                    (result.BeforeCount, result.AfterCount, result.UnchangedCount,
                        result.MissingCount, result.ExtraCount, result.ChangedCount));
            }
        }
    }

    [Theory]
    [InlineData(0, 1023)]
    [InlineData(0, 1024)]
    [InlineData(0, 1025)]
    [InlineData(1, 1023)]
    [InlineData(1, 1024)]
    [InlineData(1, 1025)]
    public void Relative_path_length_boundary_applies_to_both_sides(int side, int length)
    {
        var prefix = string.Join("/", Enumerable.Repeat(new string('x', 200), 4)) + "/";
        var path = prefix + new string('y', length - prefix.Length);
        Assert.Equal(length, path.Length);
        Assert.All(path.Split('/'), segment => Assert.InRange(segment.Length, 1, 255));
        var entries = new SuppliedRecoveryEntry[] { new(path, 0, Hash) };
        var request = side == 0 ? Request(before: entries) : Request(after: entries);
        if (length > SuppliedRecoveryComparison.MaxRelativePathLength)
            Assert.Throws<SuppliedRecoveryComparisonException>(() => SuppliedRecoveryComparison.Compare(request));
        else
        {
            var result = SuppliedRecoveryComparison.Compare(request);
            Assert.Equal(1, result.BeforeCount);
            Assert.Equal(1, result.AfterCount);
        }
    }

    [Theory]
    [InlineData("")]
    [InlineData("../private")]
    [InlineData("folder/../private")]
    [InlineData("folder/./private")]
    [InlineData("/private")]
    [InlineData("C:/private")]
    [InlineData("folder\\private")]
    [InlineData("//server/share")]
    [InlineData("folder//private")]
    [InlineData("folder/")]
    [InlineData("%2e%2e/private")]
    [InlineData("file:stream")]
    [InlineData("file.")]
    [InlineData("CON.txt")]
    [InlineData("folder/LPT1")]
    [InlineData("file\n")]
    public void Nonportable_or_traversing_paths_fail_without_echo(string path)
    {
        var error = Assert.Throws<SuppliedRecoveryComparisonException>(() =>
            SuppliedRecoveryComparison.Compare(Request([new(path, 0, Hash)])));
        Assert.Equal("Invalid supplied recovery comparison input.", error.Message);
    }

    [Fact]
    public void Context_completeness_and_nulls_fail_closed()
    {
        var request = Request();
        var invalid = new[]
        {
            request with { TenantId = "other" }, request with { EntityId = "other" },
            request with { CorrelationId = "" }, request with { CausationId = "bad/value" },
            request with { EvaluatedAtUtc = default },
            request with { EvaluatedAtUtc = request.EvaluatedAtUtc.ToOffset(TimeSpan.FromHours(1)) },
            request with { Before = null! }, request with { After = null! },
            request with { Before = request.Before with { Source = null! } },
            request with { After = request.After with { Source = request.After.Source with { TenantId = "Tenant" } } },
            request with { After = request.After with { Source = request.After.Source with { EntityId = "different" } } },
            request with { Before = request.Before with { Source = request.Before.Source with { SourceSystem = "" } } },
            request with { Before = request.Before with { Source = request.Before.Source with { SnapshotReference = "" } } },
            request with { After = request.After with { Source = request.After.Source with { SnapshotReference = "before-ref" } } },
            request with { Before = request.Before with { Complete = false } },
            request with { Before = request.Before with { Complete = null } },
            request with { After = request.After with { Complete = false } },
            request with { After = request.After with { Complete = null } },
            request with { Before = request.Before with { Entries = null! } },
            request with { After = request.After with { Entries = [null!] } },
        };
        foreach (var input in invalid)
            Assert.Throws<SuppliedRecoveryComparisonException>(() => SuppliedRecoveryComparison.Compare(input));
        Assert.Throws<SuppliedRecoveryComparisonException>(() => SuppliedRecoveryComparison.Compare(null!));
    }

    [Fact]
    public void Invalid_sizes_hashes_and_lengths_are_rejected()
    {
        var invalid = new[]
        {
            new SuppliedRecoveryEntry("file", -1, Hash), new("file", 0, ""),
            new("file", 0, new string('a', 63)), new("file", 0, new string('a', 65)),
            new("file", 0, new string('g', 64)), new("file", 0, new string('A', 64)),
            new("file", 0, null!), new(null!, 0, Hash), new(new string('x', 256), 0, Hash),
            new(string.Join("/", Enumerable.Repeat(new string('x', 255), 5)), 0, Hash),
        };
        foreach (var entry in invalid)
            Assert.Throws<SuppliedRecoveryComparisonException>(() => SuppliedRecoveryComparison.Compare(Request([entry])));
    }

    [Fact]
    public void Entry_limit_is_inclusive_and_applies_to_both_sides()
    {
        var entries = Enumerable.Range(0, SuppliedRecoveryComparison.MaxEntries)
            .Select(index => new SuppliedRecoveryEntry($"file-{index}", index, Hash)).ToArray();
        Assert.Equal(10000, SuppliedRecoveryComparison.Compare(Request(entries, entries)).UnchangedCount);
        var tooMany = entries.Append(new SuppliedRecoveryEntry("excess", 0, Hash)).ToArray();
        Assert.Throws<SuppliedRecoveryComparisonException>(() => SuppliedRecoveryComparison.Compare(Request(tooMany)));
        Assert.Throws<SuppliedRecoveryComparisonException>(() => SuppliedRecoveryComparison.Compare(Request(after: tooMany)));
    }

    [Fact]
    public void Paths_are_ordinal_and_cancellation_returns_no_result()
    {
        var result = SuppliedRecoveryComparison.Compare(Request([new("File", 1, Hash)], [new("file", 1, Hash)]));
        Assert.Equal(1, result.MissingCount);
        Assert.Equal(1, result.ExtraCount);
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        var error = Assert.Throws<OperationCanceledException>(() => SuppliedRecoveryComparison.Compare(Request(), cancellation.Token));
        Assert.Equal(cancellation.Token, error.CancellationToken);
    }
}