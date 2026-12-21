using System.Text.Json.Nodes;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Actions.BuiltIn;
using KoreWorkflow.Fabric.Designer;
using Xunit;

namespace KoreWorkflow.Fabric.Tests;

public class DefinitionValidatorTests
{
    private static readonly FabricActionRegistry Registry = new([
        new ServiceProbeAction(new NoHttp(), new ProbeOptions()), new OperationalNoticeAction(), new GovernanceAttestationAction(),
        new PublishDefinitionAction(),
    ]);

    private static readonly IReadOnlySet<string> AllEnabled = Registry.All.Select(a => a.Descriptor.Key).ToHashSet();

    private static DefinitionValidation Check(string json, IReadOnlySet<string>? enabled = null) =>
        DefinitionValidator.Validate(JsonNode.Parse(json), Registry, enabled ?? AllEnabled);

    [Fact]
    public void Accepts_gates_then_registered_action_and_normalises()
    {
        var v = Check("""{"steps":[{"type":"approval","quorum":2},{"type":"action","actionKey":"ops.notice.publish","parameters":{"severity":"info"}}]}""");
        Assert.True(v.Valid, string.Join("; ", v.Errors));
        Assert.Equal("ops.notice.publish", v.ActionKey);
        Assert.Equal(["title", "body"], v.RuntimeParameters);
        Assert.Equal(1, v.Normalised!["steps"]![1]!["actionVersion"]!.GetValue<int>());
        Assert.Matches("^[0-9a-f]{64}$", v.Digest!);
    }

    [Fact]
    public void Digest_is_stable_for_equivalent_definitions()
    {
        var a = Check("""{"steps":[{"quorum":1,"type":"approval"},{"parameters":{},"actionKey":"ops.notice.publish","type":"action"}]}""");
        var b = Check("""{"steps":[{"type":"approval","quorum":1},{"type":"action","actionKey":"ops.notice.publish"}]}""");
        Assert.Equal(a.Digest, b.Digest);
    }

    [Theory]
    [InlineData("""{"steps":[{"type":"action","actionKey":"ops.service.probe"}]}""", "at least one approval or signing gate")]
    [InlineData("""{"steps":[{"type":"approval","quorum":1},{"type":"action","actionKey":"payments.wire.send"}]}""", "not a registered fabric action")]
    [InlineData("""{"steps":[{"type":"approval","quorum":1},{"type":"action","actionKey":"workflow.definition.publish"}]}""", "cannot be composed")]
    [InlineData("""{"steps":[{"type":"signing","quorum":1},{"type":"action","actionKey":"governance.attestation.record"}]}""", "approval gate with quorum >= 1")]
    [InlineData("""{"steps":[{"type":"approval","quorum":1},{"type":"action","actionKey":"governance.attestation.record"}]}""", "signing gate with quorum >= 1")]
    [InlineData("""{"steps":[{"type":"action","actionKey":"ops.service.probe"},{"type":"approval","quorum":1}]}""", "gates must come before the action")]
    [InlineData("""{"steps":[{"type":"approval","quorum":1,"role":"anyone"},{"type":"action","actionKey":"ops.service.probe"}]}""", "unknown gate property 'role'")]
    [InlineData("""{"steps":[{"type":"approval","quorum":0},{"type":"action","actionKey":"ops.service.probe"}]}""", "quorum must be an integer")]
    [InlineData("""{"steps":[{"type":"approval","quorum":9},{"type":"action","actionKey":"ops.service.probe"}]}""", "quorum must be an integer")]
    [InlineData("""{"steps":[{"type":"approval","quorum":1},{"type":"transfer"},{"type":"action","actionKey":"ops.service.probe"}]}""", "unknown step type")]
    [InlineData("""{"steps":[{"type":"approval","quorum":1},{"type":"action","actionKey":"ops.service.probe"},{"type":"action","actionKey":"ops.service.probe"}]}""", "exactly one action")]
    [InlineData("""{"steps":[{"type":"approval","quorum":1},{"type":"action","actionKey":"ops.notice.publish","parameters":{"amount":5}}]}""", "amount")]
    [InlineData("""{"steps":[],"execute":true}""", "unknown definition property 'execute'")]
    [InlineData("""[1,2]""", "must be a JSON object")]
    public void Rejects_invalid_definitions(string json, string expected)
    {
        var v = Check(json);
        Assert.False(v.Valid);
        Assert.Null(v.Digest);
        Assert.Contains(v.Errors, e => e.Contains(expected, StringComparison.Ordinal));
    }

    [Fact]
    public void Normalised_definition_revalidates_to_the_same_digest()
    {
        var v = Check("""{"steps":[{"type":"approval","quorum":1},{"type":"action","actionKey":"ops.notice.publish"}]}""");
        var again = DefinitionValidator.Validate(v.Normalised, Registry, AllEnabled);
        Assert.True(again.Valid, string.Join("; ", again.Errors));
        Assert.Equal(v.Digest, again.Digest);
        var stale = Check("""{"steps":[{"type":"approval","quorum":1},{"type":"action","actionKey":"ops.notice.publish","actionVersion":7}]}""");
        Assert.Contains(stale.Errors, e => e.Contains("different version", StringComparison.Ordinal));
    }

    [Fact]
    public void Rejects_disabled_actions()
    {
        var v = Check("""{"steps":[{"type":"approval","quorum":1},{"type":"action","actionKey":"ops.service.probe"}]}""", new HashSet<string>());
        Assert.Contains(v.Errors, e => e.Contains("disabled", StringComparison.Ordinal));
    }

    [Fact]
    public void Templates_validate_for_every_composable_action()
    {
        foreach (var d in Registry.All.Select(a => a.Descriptor).Where(d => !DefinitionValidator.NonComposable.Contains(d.Key)))
        {
            var v = DefinitionValidator.Validate(DefinitionValidator.TemplateFor(d), Registry, AllEnabled);
            Assert.True(v.Valid, d.Key + ": " + string.Join("; ", v.Errors));
        }
    }

    [Fact]
    public void Publish_action_is_non_financial_and_needs_an_approval()
    {
        var d = Registry.Find(PublishDefinitionAction.ActionKey)!.Descriptor;
        Assert.False(d.HasFinancialEffect);
        Assert.True(d.RequiredApprovals >= 1);
        Assert.Equal(1, d.MaxAttempts);
    }

    [Theory]
    [InlineData("Ops notice v1", true)]
    [InlineData("ab", false)]
    [InlineData("<script>", false)]
    [InlineData(" leading", false)]
    public void Validates_names(string name, bool ok) => Assert.Equal(ok, DefinitionValidator.IsValidName(name));

    private sealed class NoHttp : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => throw new NotSupportedException();
    }
}
