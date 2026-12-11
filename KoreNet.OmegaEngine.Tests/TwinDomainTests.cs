using FluentAssertions;
using KoreNet.OmegaEngine.Twins;
using Xunit;

namespace KoreNet.OmegaEngine.Tests;

public class TwinDomainTests
{
    [Fact]
    public void Four_directive_domains_are_defined_with_scenario_libraries()
    {
        var registry = new TwinDomainRegistry(TwinDomains.All());

        registry.All.Select(d => d.DomainId).Should().BeEquivalentTo(
            ["ledger", "institution", "vault", "corridor"]);
        foreach (var def in registry.All)
            def.ScenarioLibrary.Should().NotBeEmpty(
                $"{def.DomainId} must carry a §30 scenario library");
    }

    [Fact]
    public void Registry_is_case_insensitive_and_fails_closed_on_unknown_domains()
    {
        var registry = new TwinDomainRegistry(TwinDomains.All());

        registry.Get("LEDGER").Should().NotBeNull();
        registry.Get("ledger").Should().NotBeNull();
        registry.Get("nonsense").Should().BeNull();
        registry.Get("").Should().BeNull();
        registry.Get(null).Should().BeNull();
    }

    [Fact]
    public void Registry_rejects_duplicate_domain_ids()
    {
        var act = () => new TwinDomainRegistry(
        [
            TwinDomains.All()[0],
            TwinDomains.All()[0] with { DisplayName = "copy" },
        ]);
        act.Should().Throw<InvalidOperationException>();
    }

    [Fact]
    public void Template_materialises_to_absolute_amounts_against_the_snapshot()
    {
        var snap = new TwinSnapshot("s1", DateTimeOffset.UtcNow,
            new Dictionary<string, decimal> { ["nostro-usd"] = 1000m, ["nostro-eur"] = 200m });
        var template = new ScenarioTemplate("draw", "test",
            [new ScenarioTemplateStep("transfer", "nostro-usd", 0.30m, "nostro-eur")]);

        var concrete = TwinScenarioMaterialiser.Materialise(template, snap);

        concrete.Name.Should().Be("draw");
        concrete.Steps.Should().ContainSingle();
        concrete.Steps[0].Amount.Should().Be(300m);
    }

    [Fact]
    public void Wildcard_expands_only_to_positions_the_snapshot_carries()
    {
        var snap = new TwinSnapshot("s1", DateTimeOffset.UtcNow,
            new Dictionary<string, decimal> { ["a"] = 100m, ["b"] = 50m });
        var template = new ScenarioTemplate("uniform", "test",
            [new ScenarioTemplateStep("adjust", "*", -0.10m)]);

        var concrete = TwinScenarioMaterialiser.Materialise(template, snap);

        concrete.Steps.Should().HaveCount(2);
        concrete.Steps.Select(s => s.PositionId).Should().Equal("a", "b"); // ordinal
        concrete.Steps.Select(s => s.Amount).Should().Equal(-10m, -5m);
    }

    [Fact]
    public void Missing_positions_materialise_as_zero_amount_no_ops()
    {
        var snap = new TwinSnapshot("s1", DateTimeOffset.UtcNow,
            new Dictionary<string, decimal> { ["a"] = 100m });
        var template = new ScenarioTemplate("shock", "test",
            [new ScenarioTemplateStep("adjust", "not-present", -1.0m)]);

        var concrete = TwinScenarioMaterialiser.Materialise(template, snap);

        concrete.Steps.Should().ContainSingle();
        concrete.Steps[0].Amount.Should().Be(0m,
            "a template must never fabricate a balance for an absent position");
    }

    [Fact]
    public void Materialised_scenario_projects_non_authoritatively()
    {
        var snap = new TwinSnapshot("s1", DateTimeOffset.UtcNow,
            new Dictionary<string, decimal> { ["corridor-zar-usd"] = 400m });
        var domain = new TwinDomainRegistry(TwinDomains.All()).Get("corridor")!;
        var concrete = TwinScenarioMaterialiser.Materialise(
            domain.ScenarioLibrary.Single(s => s.Name == "corridor-outage-zar-usd"), snap);

        var twin = new DigitalTwin(snap, domain.Floor);
        var projection = twin.Project(concrete);

        projection.IsAuthoritative.Should().BeFalse();
        projection.Positions["corridor-zar-usd"].Should().Be(0m);
        projection.Breaches.Should().Contain(b => b.Contains("corridor-zar-usd"));
    }
}

public class FileTwinSnapshotStoreTests : IDisposable
{
    private readonly string _dir = Path.Combine(
        Path.GetTempPath(), $"twin-snapshots-{Guid.NewGuid():N}");

    public void Dispose()
    {
        try { if (Directory.Exists(_dir)) Directory.Delete(_dir, recursive: true); }
        catch { /* best-effort temp cleanup */ }
    }

    private string Write(string file, string json)
    {
        Directory.CreateDirectory(_dir);
        var path = Path.Combine(_dir, file);
        File.WriteAllText(path, json);
        return path;
    }

    [Fact]
    public void Missing_directory_is_a_warning_not_an_exception()
    {
        var store = new FileTwinSnapshotStore(Path.Combine(_dir, "absent"));

        store.List().Should().BeEmpty();
        store.LoadWarnings.Should().ContainSingle(w => w.Contains("does not exist"));
        store.Get("ledger").Should().BeNull();
    }

    [Fact]
    public void Valid_snapshot_file_loads_with_provenance()
    {
        Write("ledger.json", """
            {
              "domainId": "ledger",
              "asOf": "2026-11-14T00:00:00Z",
              "source": "ULL-daily-extract",
              "positions": { "nostro-usd": 1000.5, "vault-zar": 20 }
            }
            """);

        var store = new FileTwinSnapshotStore(_dir);
        var stored = store.Get("ledger");

        stored.Should().NotBeNull();
        stored!.Source.Should().Be("ULL-daily-extract");
        stored.Snapshot.Positions["nostro-usd"].Should().Be(1000.5m);
        stored.Snapshot.SnapshotId.Should().Be("ledger:ledger");
        stored.Snapshot.AsOf.Should().Be(new DateTimeOffset(2026, 11, 14, 0, 0, 0, TimeSpan.Zero));
        store.LoadWarnings.Should().BeEmpty();
    }

    [Fact]
    public void Malformed_and_incomplete_files_are_skipped_with_warnings()
    {
        Write("broken.json", "{ not json");
        Write("no-domain.json", """{"positions":{"a":1}}""");
        Write("empty.json", """{"domainId":"vault","positions":{}}""");
        Write("good.json", """{"domainId":"vault","positions":{"vault-usd":7}}""");

        var store = new FileTwinSnapshotStore(_dir);

        store.List().Should().ContainSingle(s => s.DomainId == "vault");
        store.LoadWarnings.Should().HaveCount(3);
        store.LoadWarnings.Should().OnlyContain(w => w.EndsWith("skipped"));
    }

    [Fact]
    public void Duplicate_domains_first_file_wins_with_warning()
    {
        Write("a-first.json", """{"domainId":"ledger","positions":{"x":1}}""");
        Write("b-second.json", """{"domainId":"ledger","positions":{"x":2}}""");

        var store = new FileTwinSnapshotStore(_dir);

        store.Get("ledger")!.Snapshot.Positions["x"].Should().Be(1m);
        store.LoadWarnings.Should().ContainSingle(w => w.Contains("duplicate domainId"));
    }

    [Fact]
    public void Reload_picks_up_dropped_snapshots()
    {
        Directory.CreateDirectory(_dir);
        var store = new FileTwinSnapshotStore(_dir);
        store.Get("corridor").Should().BeNull();

        Write("corridor.json", """{"domainId":"corridor","positions":{"corridor-zar-usd":9}}""");
        store.Reload();

        store.Get("corridor")!.Snapshot.Positions["corridor-zar-usd"].Should().Be(9m);
    }
}
