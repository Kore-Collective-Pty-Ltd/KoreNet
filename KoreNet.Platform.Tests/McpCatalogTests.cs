using Microsoft.Extensions.DependencyInjection;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Mcp;
using KoreNet.Platform.ToolHub;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class McpCatalogTests
{
    private static (IToolRegistry Registry, IMcpCatalogGenerator Mcp) New()
    {
        var sp = TestHost.Build();
        return (sp.GetRequiredService<IToolRegistry>(), sp.GetRequiredService<IMcpCatalogGenerator>());
    }

    [Fact]
    public async Task Catalog_regenerates_when_a_tool_registers_with_no_restart()
    {
        var (registry, mcp) = New();
        var ctx = TestHost.Context();

        Assert.Empty(mcp.Generate(new ToolQuery()).Tools);

        await registry.RegisterAsync(TestHost.Tool("invoice.search"), ctx);

        var catalog = mcp.Generate(new ToolQuery());
        Assert.Single(catalog.Tools);
        Assert.Equal("invoice.search", catalog.Tools[0].Name);
        Assert.False(string.IsNullOrWhiteSpace(catalog.ProtocolVersion));
    }

    [Fact]
    public async Task Catalog_excludes_non_mcp_and_disabled_tools()
    {
        var (registry, mcp) = New();
        var ctx = TestHost.Context();

        await registry.RegisterAsync(TestHost.Tool("a.mcp"), ctx);
        await registry.RegisterAsync(TestHost.Tool("b.non-mcp", mcpEnabled: false), ctx);
        await registry.RegisterAsync(TestHost.Tool("c.disabled"), ctx);
        await registry.DisableAsync("c.disabled", ctx);

        var names = mcp.Generate(new ToolQuery()).Tools.Select(t => t.Name).ToArray();

        Assert.Contains("a.mcp", names);
        Assert.DoesNotContain("b.non-mcp", names);
        Assert.DoesNotContain("c.disabled", names);
    }

    [Fact]
    public async Task Generated_tool_carries_governance_metadata_and_input_schema()
    {
        var (registry, mcp) = New();
        var ctx = TestHost.Context();
        await registry.RegisterAsync(
            TestHost.Tool("invoice.search", version: "1.2.0", requiresApproval: true, permissions: new[] { "finance.read" }), ctx);

        var tool = mcp.Generate(new ToolQuery()).Tools.Single();

        Assert.Equal("object", tool.InputSchema["type"]!.GetValue<string>());
        Assert.Equal("1.2.0", tool.Meta["version"]!.GetValue<string>());
        Assert.True(tool.Meta["requiresApproval"]!.GetValue<bool>());
        Assert.Contains("finance.read", tool.Meta["permissions"]!.AsArray().Select(n => n!.GetValue<string>()));
    }

    [Fact]
    public async Task Catalog_honors_tenant_filtering()
    {
        var (registry, mcp) = New();
        var ctx = TestHost.Context();
        await registry.RegisterAsync(
            TestHost.Tool("t.tenant-only", tenants: new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "acme" }), ctx);

        Assert.Empty(mcp.Generate(new ToolQuery { TenantId = "other" }).Tools);
        Assert.Single(mcp.Generate(new ToolQuery { TenantId = "acme" }).Tools);
    }
}
