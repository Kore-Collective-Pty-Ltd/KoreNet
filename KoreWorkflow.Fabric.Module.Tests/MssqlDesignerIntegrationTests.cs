using System.Net;
using System.Text.Json.Nodes;
using Xunit;

namespace KoreWorkflow.Fabric.Tests;

public sealed partial class MssqlIntegrationTests
{
    private static object NoticeDefinition(int quorum = 1) => new
    {
        steps = new object[]
        {
            new { type = "approval", quorum },
            new { type = "action", actionKey = "ops.notice.publish", parameters = new { severity = "info" } },
        },
    };

    [SqlFact]
    public async Task Designer_lists_non_financial_templates_and_validates()
    {
        var t = (await Call("alice", HttpMethod.Get, "designer/templates")).Body!;
        var keys = t["templates"]!.AsArray().Select(x => x!["key"]!.GetValue<string>()).ToList();
        Assert.Contains("ops.notice.publish", keys);
        Assert.DoesNotContain("workflow.definition.publish", keys);
        Assert.True(t["publishAction"]!["registered"]!.GetValue<bool>());
        Assert.Equal(1, t["publishAction"]!["requiredApprovals"]!.GetValue<int>());

        var ok = (await Call("alice", HttpMethod.Post, "designer/validate", new { definition = NoticeDefinition() })).Body!;
        Assert.True(ok["valid"]!.GetValue<bool>());
        var bad = (await Call("alice", HttpMethod.Post, "designer/validate", new { definition = new { steps = new object[] { new { type = "action", actionKey = "ops.notice.publish" } } } })).Body!;
        Assert.False(bad["valid"]!.GetValue<bool>());
        Assert.Equal(HttpStatusCode.Forbidden, (await Call("bob", HttpMethod.Post, "designer/validate", new { definition = NoticeDefinition() })).Status);
    }

    [SqlFact]
    public async Task Designer_versions_drafts_with_tenant_isolation_and_optimistic_concurrency()
    {
        var created = await Call("alice", HttpMethod.Post, "designer/definitions", new { name = "Notice flow", definition = NoticeDefinition(), changeNote = "first" });
        Assert.Equal(HttpStatusCode.Created, created.Status);
        var id = created.Body!["id"]!.GetValue<string>();
        Assert.Equal(HttpStatusCode.Conflict, (await Call("alice", HttpMethod.Post, "designer/definitions", new { name = "Notice flow", definition = NoticeDefinition() })).Status);
        Assert.Equal(HttpStatusCode.BadRequest, (await Call("alice", HttpMethod.Post, "designer/definitions",
            new { name = "Bad flow", definition = new { steps = new object[] { new { type = "action", actionKey = "ops.notice.publish" } } } })).Status);
        Assert.Equal(HttpStatusCode.Forbidden, (await Call("bob", HttpMethod.Post, "designer/definitions", new { name = "Bob flow", definition = NoticeDefinition() })).Status);

        Assert.Equal(HttpStatusCode.Created, (await Call("alice", HttpMethod.Post, $"designer/definitions/{id}/versions", new { expectedLatestVersion = 1, definition = NoticeDefinition(2) })).Status);
        Assert.Equal(HttpStatusCode.Conflict, (await Call("alice", HttpMethod.Post, $"designer/definitions/{id}/versions", new { expectedLatestVersion = 1, definition = NoticeDefinition(3) })).Status);

        var detail = (await Call("alice", HttpMethod.Get, $"designer/definitions/{id}")).Body!;
        Assert.Equal(2, detail["latestVersion"]!.GetValue<int>());
        Assert.All(detail["versions"]!.AsArray(), v => Assert.Equal("Draft", v!["status"]!.GetValue<string>()));
        Assert.Null(detail["publishedVersion"]?.GetValue<int?>());

        Assert.Equal(HttpStatusCode.NotFound, (await Call("mallory", HttpMethod.Get, $"designer/definitions/{id}")).Status);
        Assert.Equal(HttpStatusCode.NotFound, (await Call("mallory", HttpMethod.Post, $"designer/definitions/{id}/versions", new { expectedLatestVersion = 2, definition = NoticeDefinition() })).Status);
        Assert.Empty((await Call("mallory", HttpMethod.Get, "designer/definitions")).Body!.AsArray());
    }

    [SqlFact]
    public async Task Designer_publish_requires_independent_approval_and_supersedes_previous()
    {
        var created = (await Call("alice", HttpMethod.Post, "designer/definitions", new { name = "Publish flow", definition = NoticeDefinition() })).Body!;
        var id = created["id"]!.GetValue<string>();
        var digest1 = created["digest"]!.GetValue<string>();

        var run1 = await Start("workflow.definition.publish", new { definitionId = id, version = 1, definitionDigest = digest1 });
        await WaitForStatus(run1, "AwaitingApproval");
        var gate = (await OpenGate(run1, "Approval"))["id"]!.GetValue<string>();
        Assert.Equal(HttpStatusCode.Forbidden, (await Call("alice", HttpMethod.Post, $"gates/{gate}/decision", new { approve = true })).Status);
        var pending = (await Call("alice", HttpMethod.Get, $"designer/definitions/{id}")).Body!;
        Assert.Null(pending["publishedVersion"]?.GetValue<int?>());
        Assert.Equal("AwaitingApproval", pending["publishRuns"]!.AsArray().Single()!["status"]!.GetValue<string>());

        Assert.Equal(HttpStatusCode.OK, (await Call("bob", HttpMethod.Post, $"gates/{gate}/decision", new { approve = true })).Status);
        await WaitForStatus(run1, "Succeeded");
        var published = (await Call("alice", HttpMethod.Get, $"designer/definitions/{id}")).Body!;
        Assert.Equal(1, published["publishedVersion"]!.GetValue<int>());
        Assert.Equal(run1, published["versions"]!.AsArray().Single()!["publishRunId"]!.GetValue<string>());

        var v2 = (await Call("alice", HttpMethod.Post, $"designer/definitions/{id}/versions", new { expectedLatestVersion = 1, definition = NoticeDefinition(2) })).Body!;
        var wrongDigest = await Start("workflow.definition.publish", new { definitionId = id, version = 2, definitionDigest = digest1 });
        await WaitForStatus(wrongDigest, "AwaitingApproval");
        await Call("bob", HttpMethod.Post, $"gates/{(await OpenGate(wrongDigest, "Approval"))["id"]}/decision", new { approve = true });
        await WaitForStatus(wrongDigest, "DeadLettered");

        var run2 = await Start("workflow.definition.publish", new { definitionId = id, version = 2, definitionDigest = v2["digest"]!.GetValue<string>() });
        await WaitForStatus(run2, "AwaitingApproval");
        await Call("bob", HttpMethod.Post, $"gates/{(await OpenGate(run2, "Approval"))["id"]}/decision", new { approve = true });
        await WaitForStatus(run2, "Succeeded");
        var after = (await Call("alice", HttpMethod.Get, $"designer/definitions/{id}")).Body!;
        Assert.Equal(2, after["publishedVersion"]!.GetValue<int>());
        var statuses = after["versions"]!.AsArray().ToDictionary(v => v!["version"]!.GetValue<int>(), v => v!["status"]!.GetValue<string>());
        Assert.Equal("Published", statuses[2]);
        Assert.Equal("Superseded", statuses[1]);
        Assert.True((await Call("carol", HttpMethod.Get, "audit/verify")).Body!["valid"]!.GetValue<bool>());
    }
}
