using Xunit;

namespace CardManagementPortal.Module.Tests;

public sealed class CardIssuanceMetadataPolicyTests
{
    [Fact]
    public void RequestCard_DoesNotSendUnverifiedSecurityClaims()
    {
        var source = File.ReadAllText(FindControllerSource());
        var methodStart = source.IndexOf(
            "public async Task<IActionResult> RequestCard",
            StringComparison.Ordinal);
        var methodEnd = source.IndexOf("\n    /// <summary>", methodStart + 1, StringComparison.Ordinal);

        Assert.True(methodStart >= 0 && methodEnd > methodStart);
        var method = source[methodStart..methodEnd];

        Assert.DoesNotContain("omegaSecurityLevel", method);
        Assert.DoesNotContain("omegaCelestialUltraEnabled", method);
        Assert.DoesNotContain("quantumSecurityEnabled", method);
        Assert.Contains("holderKoreId = userEmail", method);
        Assert.Contains("{ \"requestedBy\", userEmail }", method);
    }

    private static string FindControllerSource()
    {
        var directory = new DirectoryInfo(AppContext.BaseDirectory);
        while (directory is not null)
        {
            var candidate = Path.Combine(
                directory.FullName,
                "CardManagementPortal.Module",
                "Controllers",
                "CardPortalBFFController.cs");
            if (File.Exists(candidate))
            {
                return candidate;
            }

            directory = directory.Parent;
        }

        throw new FileNotFoundException("Could not locate CardPortalBFFController.cs from the test output directory.");
    }
}