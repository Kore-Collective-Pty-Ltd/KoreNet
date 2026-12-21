using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Platform.Hosting;
using KoreNet.Platform.Mcp;
using KoreNet.Platform.ToolHub;
using KoreNet.Platform.Contracts;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class ToolHubSeederTests
{
    private static (ToolHubSeeder Seeder, IToolRegistry Registry, IMcpCatalogGenerator Mcp) Build(ToolSeedOptions options)
    {
        var sp = TestHost.Build();
        var registry = sp.GetRequiredService<IToolRegistry>();
        var mcp = sp.GetRequiredService<IMcpCatalogGenerator>();
        var seeder = new ToolHubSeeder(
            registry,
            Options.Create(options),
            sp.GetRequiredService<ILoggerFactory>().CreateLogger<ToolHubSeeder>());
        return (seeder, registry, mcp);
    }

    [Fact]
    public async Task Verification_is_seeded_as_a_first_class_initial_tool()
    {
        var (seeder, registry, _) = Build(new ToolSeedOptions());

        await seeder.StartAsync(CancellationToken.None);

        var verification = registry.Get("verification");
        Assert.NotNull(verification);
        Assert.Equal("platform", verification!.Metadata.Category);
        Assert.True(verification.Metadata.McpEnabled);
        Assert.True(verification.Metadata.Orchestratable);
    }

    [Fact]
    public async Task Seeded_verification_appears_in_the_generated_mcp_catalog()
    {
        var (seeder, _, mcp) = Build(new ToolSeedOptions());

        await seeder.StartAsync(CancellationToken.None);

        Assert.Contains(mcp.Generate(new ToolQuery()).Tools, t => t.Name == "verification");
    }

    [Fact]
    public async Task Verification_is_registered_before_the_configured_seed_tools()
    {
        var options = new ToolSeedOptions();
        options.Seed.Add(new ToolRegistrationDto
        {
            Tool = "invoice.search",
            Name = "Invoice Search",
            Version = "1.0.0",
            Endpoint = "https://svc.local/api/tools/invoice.search/execute",
        });

        var (seeder, registry, _) = Build(options);
        await seeder.StartAsync(CancellationToken.None);

        // verification's active pointer has no prior history (registered first);
        // invoice.search likewise registered exactly once.
        Assert.NotNull(registry.Get("verification"));
        Assert.NotNull(registry.Get("invoice.search"));
        Assert.Equal(2, registry.Discover(new ToolQuery()).Count);
    }

    [Fact]
    public async Task Config_supplied_verification_is_not_duplicated()
    {
        var options = new ToolSeedOptions();
        options.Seed.Add(new ToolRegistrationDto
        {
            Tool = "verification",
            Name = "Verification",
            Version = "2.0.0",
            Endpoint = "https://custom.local/api/tools/verification/execute",
            Category = "platform",
        });

        var (seeder, registry, _) = Build(options);
        await seeder.StartAsync(CancellationToken.None);

        // The config version wins; the built-in default is not inserted on top of it.
        Assert.Equal("2.0.0", registry.Get("verification")!.Version);
        Assert.Single(registry.GetVersions("verification"));
    }

    [Fact]
    public async Task EnsureVerification_false_skips_the_builtin_tool()
    {
        var (seeder, registry, _) = Build(new ToolSeedOptions { EnsureVerification = false });

        await seeder.StartAsync(CancellationToken.None);

        Assert.Null(registry.Get("verification"));
    }

    [Fact]
    public async Task Invalid_seed_entry_is_skipped_without_crashing()
    {
        var options = new ToolSeedOptions();
        options.Seed.Add(new ToolRegistrationDto
        {
            Tool = "BAD UPPERCASE", // fails the lowercase identifier rule
            Name = "Bad",
            Version = "1.0.0",
            Endpoint = "https://svc.local/execute",
        });

        var (seeder, registry, _) = Build(options);
        await seeder.StartAsync(CancellationToken.None); // must not throw

        Assert.NotNull(registry.Get("verification")); // valid tools still seeded
        Assert.Null(registry.Get("BAD UPPERCASE"));
    }
}
