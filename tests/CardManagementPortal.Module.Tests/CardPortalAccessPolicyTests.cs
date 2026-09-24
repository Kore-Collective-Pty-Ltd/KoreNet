using System.Text.RegularExpressions;
using Xunit;

namespace CardManagementPortal.Module.Tests;

public sealed class CardPortalAccessPolicyTests
{
    [Theory]
    [InlineData("[HttpGet(\"bff/cards/managed/{ownerEmail}\")]")]
    [InlineData("[HttpGet(\"bff/cards/managed/{ownerEmail}/{cardId}\")]")]
    [InlineData("[HttpGet(\"bff/cards\")]")]
    [InlineData("[HttpPost(\"bff/cards\")]")]
    [InlineData("[HttpGet(\"bff/accounts\")]")]
    [InlineData("[HttpGet(\"bff/vaults\")]")]
    public void SensitivePortfolioRoutes_RequireAuthorization(string routeAttribute)
    {
        var source = File.ReadAllText(FindControllerSource());
        var pattern = $"{Regex.Escape(routeAttribute)}\\s*\\[Authorize(?:\\([^]]*\\))?\\]";

        Assert.Matches(new Regex(pattern, RegexOptions.CultureInvariant), source);
    }

    [Fact]
    public void ManagedCardRoutes_DoNotUseAnonymousOwnerWhitelist()
    {
        var source = File.ReadAllText(FindControllerSource());

        Assert.DoesNotContain("var allowedOwners", source);
        Assert.DoesNotContain("accessType = \"anonymous\"", source);
        Assert.Contains("ValidateOwnerAccess(ownerEmail)", source);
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