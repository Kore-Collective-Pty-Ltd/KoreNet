using Microsoft.Extensions.Logging.Abstractions;
using Sentinel.Krpt.Api.Config;
using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// The KRPT trigger registry is a security control. An empty registry must refuse to start,
/// not report healthy. Production ran with triggersConfigured=0 while /health returned "ok".
/// </summary>
public sealed class KrptTriggerRegistryFailClosedTests
{
    private static string RepoConfigRoot()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null)
        {
            var candidate = Path.Combine(dir.FullName, "config", "sentinel", "sentinel.core.yaml");
            if (File.Exists(candidate))
                return Path.Combine(dir.FullName, "config");

            dir = dir.Parent;
        }

        throw new InvalidOperationException("Could not locate config/sentinel from the test output directory.");
    }

    [Fact]
    public void Load_FromRepositoryConfig_PopulatesTiersAndTriggers()
    {
        var loader = new SentinelConfigLoader(
            NullLogger<SentinelConfigLoader>.Instance,
            Path.Combine(RepoConfigRoot(), "sentinel"));

        var config = loader.Load();

        Assert.NotEmpty(config.EscalationPolicy.Sentinel.Tiers);
        Assert.NotEmpty(config.KrptTriggers.Krpt.Triggers);
    }

    [Fact]
    public void Load_WhenTriggerFileAbsent_ThrowsRatherThanStartingUnarmed()
    {
        var temp = Path.Combine(Path.GetTempPath(), "krpt-failclosed-" + Guid.NewGuid().ToString("N"));
        var sentinelDir = Path.Combine(temp, "sentinel");
        Directory.CreateDirectory(sentinelDir);

        try
        {
            foreach (var file in Directory.GetFiles(Path.Combine(RepoConfigRoot(), "sentinel")))
                File.Copy(file, Path.Combine(sentinelDir, Path.GetFileName(file)));

            // No krpt/ sibling directory, so the trigger registry resolves to nothing.
            var loader = new SentinelConfigLoader(
                NullLogger<SentinelConfigLoader>.Instance,
                sentinelDir);

            var ex = Assert.Throws<ConfigValidationException>(() => loader.Load());
            Assert.Contains(ex.Errors, e => e.Contains("KRPT trigger", StringComparison.OrdinalIgnoreCase));
        }
        finally
        {
            if (Directory.Exists(temp))
                Directory.Delete(temp, recursive: true);
        }
    }
}
