using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptRepair40DuplicateTests
{
    private static readonly DateTimeOffset Timestamp = new(2026, 9, 12, 0, 0, 0, TimeSpan.Zero);
    private static readonly string HashOne = new('a', 64);
    private static readonly string HashTwo = new('b', 64);
    private static readonly string HashThree = new('c', 64);

    private static SuppliedEventDigest Event(string eventId = "event-1", string tenant = "tenant-1",
        string source = "source-1", string? digest = null) => new(tenant, source, eventId, digest ?? HashOne);

    private static SuppliedEventDuplicateSnapshot Snapshot(IEnumerable<SuppliedEventDigest> observations,
        bool complete = false) => new("correlation-1", "cause-1", Timestamp, observations, complete);

    [Fact]
    public void Every_permutation_has_identical_repeat_and_conflict_counts()
    {
        SuppliedEventDigest[] observations =
        [Event(), Event(), Event(digest: HashTwo), Event(digest: HashTwo), Event(digest: HashThree), Event("event-2")];
        var expected = SuppliedEventDuplicateDetector.Detect(Snapshot(observations));
        Assert.Equal(6, expected.ObservationCount);
        Assert.Equal(2, expected.ScopedIdentityCount);
        Assert.Equal(4, expected.DistinctScopedDigestCount);
        Assert.Equal(2, expected.RepeatObservationCount);
        Assert.Equal(1, expected.ConflictingIdentityCount);
        Assert.Equal(2, expected.AdditionalConflictingDigestCount);

        foreach (var permutation in Permutations(observations))
            Assert.Equal(expected, SuppliedEventDuplicateDetector.Detect(Snapshot(permutation)));
    }

    [Fact]
    public void Count_accounting_holds_across_generated_conflict_repeat_groups_and_scopes()
    {
        var hashes = new[] { HashOne, HashTwo, HashThree };
        for (var scenario = 0; scenario < 64; scenario++)
        {
            var observations = new List<SuppliedEventDigest>();
            var expectedIdentities = 0;
            var expectedDistinctDigests = 0;
            var expectedConflictingIdentities = 0;
            var expectedAdditionalConflicts = 0;
            for (var tenant = 0; tenant < 2; tenant++)
            for (var source = 0; source < 2; source++)
            for (var eventIndex = 0; eventIndex < 2; eventIndex++)
            {
                var pattern = (scenario + tenant * 4 + source * 2 + eventIndex) % 64;
                var groupDistinctDigests = 0;
                for (var digestIndex = 0; digestIndex < hashes.Length; digestIndex++)
                {
                    var multiplicity = (pattern >> (digestIndex * 2)) & 3;
                    if (multiplicity > 0) groupDistinctDigests++;
                    for (var repeat = 0; repeat < multiplicity; repeat++)
                        observations.Add(Event($"event-{eventIndex}", $"tenant-{tenant}", $"source-{source}",
                            repeat % 2 == 0 ? hashes[digestIndex] : hashes[digestIndex].ToUpperInvariant()));
                }
                if (groupDistinctDigests > 0) expectedIdentities++;
                if (groupDistinctDigests > 1) expectedConflictingIdentities++;
                expectedDistinctDigests += groupDistinctDigests;
                expectedAdditionalConflicts += Math.Max(0, groupDistinctDigests - 1);
            }

            var result = SuppliedEventDuplicateDetector.Detect(Snapshot(observations));
            Assert.Equal(observations.Count, result.ObservationCount);
            Assert.Equal(expectedIdentities, result.ScopedIdentityCount);
            Assert.Equal(expectedDistinctDigests, result.DistinctScopedDigestCount);
            Assert.Equal(observations.Count - expectedDistinctDigests, result.RepeatObservationCount);
            Assert.Equal(expectedConflictingIdentities, result.ConflictingIdentityCount);
            Assert.Equal(expectedAdditionalConflicts, result.AdditionalConflictingDigestCount);
            Assert.Equal(result.ObservationCount, result.DistinctScopedDigestCount + result.RepeatObservationCount);
            Assert.Equal(result.DistinctScopedDigestCount,
                result.ScopedIdentityCount + result.AdditionalConflictingDigestCount);
        }
    }

    private static IEnumerable<SuppliedEventDigest[]> Permutations(SuppliedEventDigest[] observations)
    {
        if (observations.Length == 0)
        {
            yield return [];
            yield break;
        }
        for (var index = 0; index < observations.Length; index++)
        {
            var rest = observations.Where((_, position) => position != index).ToArray();
            foreach (var permutation in Permutations(rest))
                yield return new[] { observations[index] }.Concat(permutation).ToArray();
        }
    }

    [Fact]
    public void Tenant_source_and_event_id_are_exact_separate_identity_components()
    {
        SuppliedEventDigest[] observations =
        [Event(), Event(tenant: "tenant-2", digest: HashTwo), Event(source: "source-2", digest: HashTwo),
            Event("Event-1", digest: HashTwo), Event(tenant: "Tenant-1", digest: HashTwo),
            Event(source: "Source-1", digest: HashTwo), Event(tenant: "a:b", source: "c"),
            Event(tenant: "a", source: "b:c", digest: HashTwo)];
        var result = SuppliedEventDuplicateDetector.Detect(Snapshot(observations));
        Assert.Equal(observations.Length, result.ScopedIdentityCount);
        Assert.Equal(0, result.RepeatObservationCount);
        Assert.Equal(0, result.ConflictingIdentityCount);
    }

    [Fact]
    public void Delimiters_at_source_event_and_tenant_event_boundaries_do_not_merge_identities()
    {
        SuppliedEventDigest[] observations =
        [Event("d", "a:b", "c"), Event("d", "a", "b:c", HashTwo),
            Event("c:d", "a", "b", HashThree)];
        var result = SuppliedEventDuplicateDetector.Detect(Snapshot(observations));
        Assert.Equal(3, result.ObservationCount);
        Assert.Equal(3, result.ScopedIdentityCount);
        Assert.Equal(3, result.DistinctScopedDigestCount);
        Assert.Equal(0, result.RepeatObservationCount);
        Assert.Equal(0, result.ConflictingIdentityCount);
        Assert.Equal(0, result.AdditionalConflictingDigestCount);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("source")]
    [InlineData("event")]
    public void Case_distinct_scopes_keep_independent_repeat_and_conflict_groups_under_turkish_culture(string component)
    {
        var previousCulture = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo("tr-TR");
            var original = Event("id", "id", "id");
            var otherScope = component switch
            {
                "tenant" => original with { TenantId = "ID" },
                "source" => original with { SourceId = "ID" },
                _ => original with { EventId = "ID" }
            };
            var mixedCaseDigest = string.Concat(Enumerable.Repeat("aBcDeF09", 8));
            SuppliedEventDigest[] observations =
            [original, original with { Sha256Digest = HashOne.ToUpperInvariant() },
                original with { Sha256Digest = HashTwo },
                otherScope with { Sha256Digest = mixedCaseDigest },
                otherScope with { Sha256Digest = mixedCaseDigest.ToLowerInvariant() }];
            var before = JsonSerializer.Serialize(observations);
            var snapshot = Snapshot(observations);
            var result = SuppliedEventDuplicateDetector.Detect(snapshot);
            Assert.Equal(5, result.ObservationCount);
            Assert.Equal(2, result.ScopedIdentityCount);
            Assert.Equal(3, result.DistinctScopedDigestCount);
            Assert.Equal(2, result.RepeatObservationCount);
            Assert.Equal(1, result.ConflictingIdentityCount);
            Assert.Equal(1, result.AdditionalConflictingDigestCount);
            Assert.Equal(before, JsonSerializer.Serialize(observations));
            Assert.Equal(before, JsonSerializer.Serialize(snapshot.Observations));
        }
        finally
        {
            CultureInfo.CurrentCulture = previousCulture;
        }
    }

    [Fact]
    public void Retries_are_deterministic_and_do_not_create_cross_call_replay_state()
    {
        var snapshot = Snapshot([Event(), Event()]);
        var first = SuppliedEventDuplicateDetector.Detect(snapshot);
        Assert.Equal(1, first.RepeatObservationCount);
        Assert.Equal(0, first.ConflictingIdentityCount);
        Assert.Equal(first, SuppliedEventDuplicateDetector.Detect(snapshot));
        Assert.Equal(first, SuppliedEventDuplicateDetector.Detect(Snapshot([Event(), Event()])));
        Assert.Equal(0, SuppliedEventDuplicateDetector.Detect(Snapshot([Event(digest: HashTwo)])).ConflictingIdentityCount);
        Assert.False(first.PersistentReplayProtection);
    }

    [Fact]
    public void Hex_case_is_not_a_conflict_and_supplied_text_is_preserved()
    {
        var observations = new[] { Event(), Event(digest: HashOne.ToUpperInvariant()) };
        var snapshot = Snapshot(observations);
        var result = SuppliedEventDuplicateDetector.Detect(snapshot);
        Assert.Equal(1, result.RepeatObservationCount);
        Assert.Equal(0, result.ConflictingIdentityCount);
        Assert.Equal(HashOne.ToUpperInvariant(), snapshot.Observations[1].Sha256Digest);
    }

    [Fact]
    public void Snapshot_is_detached_from_input_and_cannot_be_mutated()
    {
        var observations = new List<SuppliedEventDigest> { Event(), Event() };
        var snapshot = Snapshot(observations);
        observations[0] = Event(digest: HashTwo);
        observations.Clear();
        Assert.Throws<NotSupportedException>(() => ((IList<SuppliedEventDigest>)snapshot.Observations).Clear());
        var genericView = (IList<SuppliedEventDigest>)snapshot.Observations;
        var nonGenericView = (IList)snapshot.Observations;
        Assert.Throws<NotSupportedException>(() => genericView[0] = Event(digest: HashTwo));
        Assert.Throws<NotSupportedException>(() => genericView.Add(Event()));
        Assert.Throws<NotSupportedException>(() => genericView.RemoveAt(0));
        Assert.Throws<NotSupportedException>(() => nonGenericView[0] = Event(digest: HashTwo));
        Assert.Throws<NotSupportedException>(() => nonGenericView.Insert(0, Event()));
        Assert.Throws<NotSupportedException>(() => nonGenericView.RemoveAt(0));
        Assert.Equal(new[] { Event(), Event() }, snapshot.Observations);
        Assert.Equal(1, SuppliedEventDuplicateDetector.Detect(snapshot).RepeatObservationCount);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void Ten_thousand_distinct_identities_or_digests_are_accepted_but_next_record_is_rejected(bool distinctIdentities)
    {
        var observations = Enumerable.Range(0, 10_000)
            .Select(index => distinctIdentities
                ? Event($"event-{index}")
                : Event(digest: index.ToString("x64", CultureInfo.InvariantCulture)))
            .ToArray();
        var snapshot = Snapshot(observations);
        var result = SuppliedEventDuplicateDetector.Detect(snapshot);
        Assert.Equal(10_000, result.ObservationCount);
        Assert.Equal(distinctIdentities ? 10_000 : 1, result.ScopedIdentityCount);
        Assert.Equal(10_000, result.DistinctScopedDigestCount);
        Assert.Equal(0, result.RepeatObservationCount);
        Assert.Equal(distinctIdentities ? 0 : 1, result.ConflictingIdentityCount);
        Assert.Equal(distinctIdentities ? 0 : 9_999, result.AdditionalConflictingDigestCount);
        Assert.Throws<ArgumentException>(() => Snapshot(observations.Append(Event())));
        Assert.Equal(result, SuppliedEventDuplicateDetector.Detect(snapshot));
    }

    [Fact]
    public void Conflict_in_last_permitted_observation_is_counted_without_changing_input_order()
    {
        var observations = Enumerable.Repeat(Event(), 9_999).Append(Event(digest: HashTwo)).ToArray();
        var snapshot = Snapshot(observations);
        var result = SuppliedEventDuplicateDetector.Detect(snapshot);
        Assert.Equal(10_000, result.ObservationCount);
        Assert.Equal(1, result.ScopedIdentityCount);
        Assert.Equal(2, result.DistinctScopedDigestCount);
        Assert.Equal(9_998, result.RepeatObservationCount);
        Assert.Equal(1, result.ConflictingIdentityCount);
        Assert.Equal(1, result.AdditionalConflictingDigestCount);
        Assert.Equal(observations, snapshot.Observations);
        Assert.Equal(result, SuppliedEventDuplicateDetector.Detect(Snapshot(observations.Reverse())));
    }

    [Fact]
    public void Enumeration_occurs_once_and_stops_at_first_item_over_bound()
    {
        var observations = new CountingSequence();
        Assert.Throws<ArgumentException>(() => Snapshot(observations));
        Assert.Equal(1, observations.Enumerations);
        Assert.Equal(10_001, observations.YieldCount);
        var valid = new CountingSequence(10_000);
        var snapshot = Snapshot(valid);
        Assert.Equal(9_999, SuppliedEventDuplicateDetector.Detect(snapshot).RepeatObservationCount);
        SuppliedEventDuplicateDetector.Detect(snapshot);
        Assert.Equal(1, valid.Enumerations);
    }

    private sealed class CountingSequence(int count = int.MaxValue) : IEnumerable<SuppliedEventDigest>
    {
        public int Enumerations { get; private set; }
        public int YieldCount { get; private set; }
        public IEnumerator<SuppliedEventDigest> GetEnumerator()
        {
            Enumerations++;
            for (var index = 0; index < count; index++)
            {
                YieldCount++;
                yield return Event();
            }
        }
        IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData("tenant\n")]
    [InlineData("tenant\r")]
    [InlineData("tenant\0")]
    [InlineData("tenant/name")]
    [InlineData("tenant name")]
    [InlineData(".tenant")]
    [InlineData("t\u00e9nant")]
    [InlineData("tenant\u200b")]
    public void Invalid_context_is_rejected_even_for_empty_sequences(string? value)
    {
        Assert.Throws<ArgumentException>(() => new SuppliedEventDuplicateSnapshot(value!, "cause", Timestamp, []));
        Assert.Throws<ArgumentException>(() => new SuppliedEventDuplicateSnapshot("correlation", value!, Timestamp, []));
        Assert.Throws<ArgumentException>(() => Snapshot([Event(tenant: value!)]));
        Assert.Throws<ArgumentException>(() => Snapshot([Event(source: value!)]));
        Assert.Throws<ArgumentException>(() => Snapshot([Event(value!)]));
    }

    [Fact]
    public void Invalid_digests_missing_records_and_context_bounds_fail_without_raw_values()
    {
        string?[] invalidDigests = [null, "", new('a', 63), new('a', 65), new('g', 64),
            new string('a', 63) + "\n", new string('a', 63) + "\0", new string('a', 63) + "\uff21", "0x" + HashOne];
        foreach (var digest in invalidDigests)
        {
            var error = Assert.Throws<ArgumentException>(() => Snapshot([Event() with { Sha256Digest = digest! }]));
            Assert.DoesNotContain("tenant-1", error.ToString());
            if (!string.IsNullOrEmpty(digest)) Assert.DoesNotContain(digest, error.ToString());
        }
        Assert.Throws<ArgumentException>(() => Snapshot([null!]));
        Assert.Throws<ArgumentException>(() => Snapshot(null!));
        Assert.Throws<ArgumentNullException>(() => SuppliedEventDuplicateDetector.Detect(null!));
        Assert.Throws<ArgumentException>(() => Snapshot([Event(new string('a', 129))]));
        Assert.Throws<ArgumentException>(() => Snapshot([Event(tenant: new string('a', 129))]));
        Assert.Throws<ArgumentException>(() => Snapshot([Event(source: new string('a', 129))]));
        Assert.Throws<ArgumentException>(() => new SuppliedEventDuplicateSnapshot(new string('a', 129), "cause", Timestamp, []));
        Assert.Throws<ArgumentException>(() => new SuppliedEventDuplicateSnapshot("correlation", new string('a', 129), Timestamp, []));
        Assert.Equal(1, SuppliedEventDuplicateDetector.Detect(Snapshot([Event(new string('a', 128))])).ScopedIdentityCount);
        Assert.Throws<ArgumentException>(() => new SuppliedEventDuplicateSnapshot("correlation", "cause", default, []));
        Assert.Throws<ArgumentException>(() => new SuppliedEventDuplicateSnapshot("correlation", "cause", Timestamp.ToOffset(TimeSpan.FromHours(1)), []));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Empty_snapshot_never_proves_completeness_or_security(bool complete)
    {
        var result = SuppliedEventDuplicateDetector.Detect(Snapshot([], complete));
        Assert.Equal(0, result.ObservationCount);
        Assert.Equal(0, result.ScopedIdentityCount);
        Assert.Equal(0, result.DistinctScopedDigestCount);
        Assert.Equal(0, result.RepeatObservationCount);
        Assert.Equal(0, result.ConflictingIdentityCount);
        Assert.Equal(0, result.AdditionalConflictingDigestCount);
        Assert.Equal(complete, result.CallerClaimsComplete);
        Assert.False(result.HasObservations);
        Assert.False(result.SourceCompletenessVerified);
        Assert.False(result.SourceAuthenticityVerified);
        Assert.False(result.PayloadDigestVerified);
        Assert.False(result.PersistentReplayProtection);
        Assert.False(result.CanonicalSecurityAssertionVerified);
    }

    [Fact]
    public void Results_are_redacted_and_claims_stay_unverified_for_nonempty_input()
    {
        var result = SuppliedEventDuplicateDetector.Detect(Snapshot([Event(), Event(digest: HashTwo)], true));
        var json = JsonSerializer.Serialize(result);
        foreach (var raw in new[] { "tenant-1", "source-1", "event-1", HashOne, HashTwo })
            Assert.DoesNotContain(raw, json);
        Assert.Equal("correlation-1", result.CorrelationId);
        Assert.Equal("cause-1", result.CausationId);
        Assert.Equal(Timestamp, result.TimestampUtc);
        Assert.True(result.HasObservations);
        Assert.False(result.SourceCompletenessVerified);
        Assert.False(result.SourceAuthenticityVerified);
        Assert.False(result.PayloadDigestVerified);
        Assert.False(result.PersistentReplayProtection);
        Assert.False(result.CanonicalSecurityAssertionVerified);
    }
}