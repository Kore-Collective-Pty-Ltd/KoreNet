using FluentAssertions;
using KoreNet.OmegaEngine.DesiredState;
using Xunit;

namespace KoreNet.OmegaEngine.Tests.DesiredState;

/// <summary>
/// The file-backed scale-instruction store must load valid instruction files,
/// skip — and account for — undecodable, invalid or duplicate files, and fail
/// closed on a missing directory.
/// </summary>
public class ScaleInstructionStoreTests : IDisposable
{
    private readonly string _dir =
        Path.Combine(Path.GetTempPath(), $"sdi-store-{Guid.NewGuid():N}");

    public void Dispose()
    {
        if (Directory.Exists(_dir))
        {
            Directory.Delete(_dir, recursive: true);
        }
    }

    private static string InstructionJson(
        string id = "sdi-20260201-test",
        string status = "active",
        string? overrides = null) => $$"""
            {
              "instructionId": "{{id}}",
              "issuedBy": { "humanIdentity": "bryan.maiden@korenet", "authority": "owner" },
              "authenticatedBy": "koreid:mfa:session-9f3",
              "scope": { "kind": "workload", "namespace": "korenet", "selector": "settlement-api" },
              "requestedReplicas": 0,
              "issuedAt": "2026-02-01T11:00:00Z",
              "reason": "maintenance window RB-2026-114",
              "expiresAt": null,
              "restorationCondition": "RB-2026-114 closed",
              "status": "{{status}}"{{overrides}}
            }
            """;

    private string Write(string name, string content)
    {
        Directory.CreateDirectory(_dir);
        var path = Path.Combine(_dir, name);
        File.WriteAllText(path, content);
        return path;
    }

    [Fact]
    public void Loads_and_validates_instruction_files_from_repository_layout()
    {
        Write("sdi-20260201-test.json", InstructionJson());
        var store = new FileScaleInstructionStore(_dir);

        var loaded = store.List().Should().ContainSingle().Which;
        loaded.InstructionId.Should().Be("sdi-20260201-test");
        loaded.Scope.Kind.Should().Be(ScaleInstructionScopeKind.Workload);
        loaded.Scope.Namespace.Should().Be("korenet");
        loaded.Status.Should().Be(ScaleInstructionLifecycle.Active);
        loaded.IssuedBy.HumanIdentity.Should().Be("bryan.maiden@korenet");
        store.LoadWarnings.Should().BeEmpty();
        store.Get("sdi-20260201-test").Should().Be(loaded);
        store.Get("sdi-nope").Should().BeNull();
    }

    [Fact]
    public void Invalid_instruction_is_skipped_with_a_warning_never_enforced()
    {
        // Missing issuedBy.authority — validation must reject it.
        Write("bad.json", """
            {
              "instructionId": "sdi-20260201-bad",
              "issuedBy": { "humanIdentity": "someone" },
              "authenticatedBy": "koreid",
              "scope": { "kind": "workload", "namespace": "korenet", "selector": "svc" },
              "requestedReplicas": 0,
              "issuedAt": "2026-02-01T11:00:00Z",
              "reason": "no authority recorded",
              "status": "active"
            }
            """);
        Write("good.json", InstructionJson("sdi-20260201-good"));
        var store = new FileScaleInstructionStore(_dir);

        store.List().Should().ContainSingle(i => i.InstructionId == "sdi-20260201-good");
        store.LoadWarnings.Should().ContainSingle(w =>
            w.Contains("bad.json") && w.Contains("authority"));
    }

    [Fact]
    public void Undecodable_and_duplicate_files_are_counted_warnings()
    {
        Write("garbage.json", "{ not json");
        Write("a.json", InstructionJson("sdi-20260201-dup"));
        Write("b.json", InstructionJson("sdi-20260201-dup"));
        var store = new FileScaleInstructionStore(_dir);

        store.List().Should().ContainSingle();
        store.LoadWarnings.Should().HaveCount(2);
        store.LoadWarnings.Should().Contain(w => w.Contains("garbage.json"));
        store.LoadWarnings.Should().Contain(w => w.Contains("duplicate instructionId"));
    }

    [Fact]
    public void Missing_directory_fails_closed_with_a_warning()
    {
        var store = new FileScaleInstructionStore(
            Path.Combine(_dir, "does-not-exist"));

        store.List().Should().BeEmpty();
        store.LoadWarnings.Should().ContainSingle(w => w.Contains("does not exist"));
    }

    [Fact]
    public void Reload_picks_up_newly_dropped_and_restored_instructions()
    {
        Write("i.json", InstructionJson("sdi-20260201-live"));
        var store = new FileScaleInstructionStore(_dir);
        store.List().Should().ContainSingle();

        Write("i.json", InstructionJson("sdi-20260201-live", status: "restored"));
        store.Reload();

        store.List().Should().ContainSingle().Which.Status
            .Should().Be(ScaleInstructionLifecycle.Restored,
                "restoration is a state transition on the durable file — Reload surfaces it");
    }
}
