using FluentAssertions;
using KoreNet.Approvals.Core.Enums;
using KoreNet.Approvals.Host.Services;
using Xunit;

namespace KoreNet.Approvals.Host.Tests;

public class GraphApprovalMapperTests
{
    private static EventHubIngestorOptions Options(Action<EventHubIngestorOptions>? tune = null)
    {
        var o = new EventHubIngestorOptions();
        tune?.Invoke(o);
        return o;
    }

    [Fact]
    public void ParseBatch_reads_graph_value_array()
    {
        const string json = """
        {
          "value": [
            { "changeType": "created", "resource": "teams/1/channels/2/messages/3", "tenantId": "8c2e...", "clientState": "s1", "subscriptionId": "sub-1", "resourceData": { "id": "3" } },
            { "changeType": "updated", "resource": "users/9/mailFolders/inbox/messages/4", "clientState": "s1" }
          ]
        }
        """;

        var list = GraphChangeNotification.ParseBatch(json);

        list.Should().HaveCount(2);
        list[0].ChangeType.Should().Be("created");
        list[0].Resource.Should().Be("teams/1/channels/2/messages/3");
        list[0].ResourceDataJson.Should().Contain("\"id\"");
        list[1].ChangeType.Should().Be("updated");
    }

    [Fact]
    public void ParseBatch_accepts_single_bare_notification()
    {
        const string json = """{ "changeType": "created", "resource": "teams/1" }""";
        var list = GraphChangeNotification.ParseBatch(json);
        list.Should().ContainSingle();
        list[0].Resource.Should().Be("teams/1");
    }

    [Fact]
    public void Map_created_notification_produces_request()
    {
        var mapper = new GraphApprovalMapper(Options());
        var n = new GraphChangeNotification
        {
            ChangeType = "created",
            Resource = "teams/1/channels/2/messages/3",
            TenantId = "11111111-1111-1111-1111-111111111111",
            RawJson = "{}"
        };

        var req = mapper.Map(n);

        req.Should().NotBeNull();
        req!.TenantId.Should().Be(Guid.Parse("11111111-1111-1111-1111-111111111111"));
        req.PolicyKey.Should().Be("msgraph.teams.created");
        req.SubjectType.Should().Be(ApprovalSubjectType.EscalationAction); // default
        req.RequestedBy.Should().Be("msgraph:11111111-1111-1111-1111-111111111111");
        req.SubjectId.Should().NotBe(Guid.Empty);
    }

    [Fact]
    public void Map_ignores_changeType_not_in_include_list()
    {
        var mapper = new GraphApprovalMapper(Options());
        var n = new GraphChangeNotification { ChangeType = "deleted", Resource = "teams/1" };
        mapper.Map(n).Should().BeNull();
    }

    [Fact]
    public void Map_uses_resource_prefix_rule_for_subject_type()
    {
        var options = Options(o =>
            o.ResourceSubjectTypeMap["users/"] = ApprovalSubjectType.ComplianceOverride);
        var mapper = new GraphApprovalMapper(options);

        var n = new GraphChangeNotification
        {
            ChangeType = "updated",
            Resource = "users/9/mailFolders/inbox/messages/4"
        };

        var req = mapper.Map(n);
        req.Should().NotBeNull();
        req!.SubjectType.Should().Be(ApprovalSubjectType.ComplianceOverride);
        req.PolicyKey.Should().Be("msgraph.users.updated");
    }

    [Fact]
    public void SubjectId_is_deterministic_for_same_resource()
    {
        var mapper = new GraphApprovalMapper(Options());
        var n1 = new GraphChangeNotification { ChangeType = "created", Resource = "teams/1/messages/9" };
        var n2 = new GraphChangeNotification { ChangeType = "created", Resource = "teams/1/messages/9" };

        mapper.Map(n1)!.SubjectId.Should().Be(mapper.Map(n2)!.SubjectId);
    }

    [Fact]
    public void DeriveDeterministicGuid_is_stable()
    {
        GraphApprovalMapper.DeriveDeterministicGuid("abc")
            .Should().Be(GraphApprovalMapper.DeriveDeterministicGuid("abc"));
        GraphApprovalMapper.DeriveDeterministicGuid("abc")
            .Should().NotBe(GraphApprovalMapper.DeriveDeterministicGuid("xyz"));
    }
}
