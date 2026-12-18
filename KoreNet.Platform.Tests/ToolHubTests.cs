using Microsoft.Extensions.DependencyInjection;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;
using KoreNet.Platform.ToolHub;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class ToolHubTests
{
    private static (IToolRegistry Registry, IEventSubscriber Events) NewHub()
    {
        var sp = TestHost.Build();
        return (sp.GetRequiredService<IToolRegistry>(), sp.GetRequiredService<IEventSubscriber>());
    }

    [Fact]
    public async Task Register_new_tool_publishes_ToolRegistered_and_is_discoverable()
    {
        var (registry, events) = NewHub();
        var ctx = TestHost.Context();

        await registry.RegisterAsync(TestHost.Tool("invoice.search", category: "finance"), ctx);

        Assert.NotNull(registry.Get("invoice.search"));
        Assert.Contains("finance", registry.Categories());
        Assert.Single(registry.Discover(new ToolQuery()));
        Assert.Contains(events.Snapshot, e => e is ToolRegistered { Tool: "invoice.search" });
    }

    [Fact]
    public async Task Registering_same_tool_again_is_an_update_not_a_new_registration()
    {
        var (registry, events) = NewHub();
        var ctx = TestHost.Context();

        await registry.RegisterAsync(TestHost.Tool("invoice.search", version: "1.0.0"), ctx);
        await registry.RegisterAsync(TestHost.Tool("invoice.search", version: "1.1.0"), ctx);

        Assert.Equal("1.1.0", registry.Get("invoice.search")!.Version);
        Assert.Single(events.Snapshot.OfType<ToolRegistered>());
        Assert.Contains(events.Snapshot, e => e is ToolUpdated { Change: "version-activated" });
        Assert.Equal(2, registry.GetVersions("invoice.search").Count);
    }

    [Fact]
    public async Task Versions_are_returned_newest_first_by_semver()
    {
        var (registry, _) = NewHub();
        var ctx = TestHost.Context();

        await registry.RegisterAsync(TestHost.Tool("t.x", version: "1.0.0"), ctx);
        await registry.RegisterAsync(TestHost.Tool("t.x", version: "2.3.0"), ctx);
        await registry.RegisterAsync(TestHost.Tool("t.x", version: "1.5.0"), ctx);

        var versions = registry.GetVersions("t.x").Select(v => v.Version).ToArray();
        Assert.Equal(new[] { "2.3.0", "1.5.0", "1.0.0" }, versions);
    }

    [Fact]
    public async Task Rollback_restores_previous_active_version_without_restart()
    {
        var (registry, _) = NewHub();
        var ctx = TestHost.Context();

        await registry.RegisterAsync(TestHost.Tool("t.x", version: "1.0.0"), ctx);
        await registry.RegisterAsync(TestHost.Tool("t.x", version: "2.0.0"), ctx);
        Assert.Equal("2.0.0", registry.Get("t.x")!.Version);

        var rolledBack = await registry.RollbackAsync("t.x", ctx);

        Assert.NotNull(rolledBack);
        Assert.Equal("1.0.0", registry.Get("t.x")!.Version);
    }

    [Fact]
    public async Task Disable_hides_the_tool_from_discovery_then_Enable_restores_it()
    {
        var (registry, _) = NewHub();
        var ctx = TestHost.Context();
        await registry.RegisterAsync(TestHost.Tool("t.x"), ctx);

        await registry.DisableAsync("t.x", ctx);
        Assert.Empty(registry.Discover(new ToolQuery()));
        Assert.Single(registry.Discover(new ToolQuery { IncludeDisabled = true }));

        await registry.EnableAsync("t.x", ctx);
        Assert.Single(registry.Discover(new ToolQuery()));
    }

    [Fact]
    public async Task Promote_moves_a_version_onto_a_release_channel()
    {
        var (registry, _) = NewHub();
        var ctx = TestHost.Context();
        await registry.RegisterAsync(TestHost.Tool("t.x", version: "1.0.0", channel: ReleaseChannel.Preview), ctx);

        var promoted = await registry.PromoteAsync("t.x", "1.0.0", ReleaseChannel.Stable, ctx);

        Assert.NotNull(promoted);
        Assert.Equal(ReleaseChannel.Stable, promoted!.Channel);
    }

    [Fact]
    public async Task Discovery_filters_by_tenant_category_and_mcp()
    {
        var (registry, _) = NewHub();
        var ctx = TestHost.Context();
        await registry.RegisterAsync(TestHost.Tool("a.public", category: "finance"), ctx);
        await registry.RegisterAsync(
            TestHost.Tool("b.tenant-only", category: "finance", tenants: new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "acme" }), ctx);
        await registry.RegisterAsync(TestHost.Tool("c.non-mcp", category: "ops", mcpEnabled: false), ctx);

        // Without a tenant, the tenant-scoped tool is not servable, so only the public one shows.
        Assert.Single(registry.Discover(new ToolQuery { Category = "finance" }));
        // With the owning tenant, both the public and tenant-scoped finance tools are visible.
        Assert.Equal(2, registry.Discover(new ToolQuery { TenantId = "acme", Category = "finance" }).Count);
        Assert.Contains(registry.Discover(new ToolQuery { TenantId = "acme", Category = "finance" }),
            d => d.Tool == "b.tenant-only");
        Assert.DoesNotContain(registry.Discover(new ToolQuery { TenantId = "other" }), d => d.Tool == "b.tenant-only");
        Assert.DoesNotContain(registry.Discover(new ToolQuery { McpOnly = true }), d => d.Tool == "c.non-mcp");
    }

    [Fact]
    public async Task Remove_deletes_the_tool_and_publishes_ToolRemoved()
    {
        var (registry, events) = NewHub();
        var ctx = TestHost.Context();
        await registry.RegisterAsync(TestHost.Tool("t.x"), ctx);

        Assert.True(await registry.RemoveAsync("t.x", ctx));
        Assert.Null(registry.Get("t.x"));
        Assert.Contains(events.Snapshot, e => e is ToolRemoved { Tool: "t.x" });
    }

    [Fact]
    public async Task Registering_invalid_metadata_is_rejected()
    {
        var (registry, _) = NewHub();
        var ctx = TestHost.Context();
        var bad = TestHost.Tool("InvalidUppercaseTool");

        await Assert.ThrowsAsync<ArgumentException>(() => registry.RegisterAsync(bad, ctx));
    }
}
