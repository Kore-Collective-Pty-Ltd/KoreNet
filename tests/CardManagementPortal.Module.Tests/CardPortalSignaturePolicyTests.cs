using System.Text.RegularExpressions;
using Xunit;

namespace CardManagementPortal.Module.Tests;

public sealed class CardPortalSignaturePolicyTests
{
    [Fact]
    public void Controller_UsesRegisteredSignerAndDoesNotFabricateSecurityEvidence()
    {
        var source = File.ReadAllText(FindControllerSource());

        Assert.Contains("ILickSigner lickSigner", source);
        Assert.Contains("_lickSigner.Sign(canonicalPayload, timestamp)", source);
        Assert.DoesNotMatch(new Regex("\\$\"LICK-", RegexOptions.CultureInvariant), source);
        Assert.DoesNotMatch(new Regex("\\$\"UV-", RegexOptions.CultureInvariant), source);
        Assert.DoesNotMatch(new Regex("\\$\"(?:OMEGA|QUANTUM|SOVEREIGN)-", RegexOptions.CultureInvariant), source);
        Assert.DoesNotContain("var uvSignature", source);
        Assert.DoesNotContain("var sentinelTrace", source);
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