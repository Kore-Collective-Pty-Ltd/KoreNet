using System.Reflection;
using System.Text.Json;
using System.Text.RegularExpressions;
using CardManagementPortal.Module.Controllers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace CardManagementPortal.Module.Tests;

public sealed class CardPortalSettingsPolicyTests
{
    [Fact]
    public void ReplacementController_RequiresAuthentication()
    {
        var authorize = typeof(CardPortalSettingsController)
            .GetCustomAttribute<AuthorizeAttribute>();

        Assert.NotNull(authorize);
    }

    [Fact]
    public void MissingSettingsAdapter_ReturnsExplicitServiceUnavailable()
    {
        var controller = CreateController();

        var result = Assert.IsType<ObjectResult>(controller.GetCardSettings("card-123"));
        var payload = JsonSerializer.Serialize(result.Value);

        Assert.Equal(StatusCodes.Status503ServiceUnavailable, result.StatusCode);
        Assert.Contains("INTEGRATION_ADAPTER_REQUIRED", payload);
        Assert.Contains("KoreCardAPI", payload);
        Assert.Contains("card-123", payload);
    }

    [Fact]
    public void LegacyOrchestrationRoute_ReturnsMigrationContract()
    {
        var controller = CreateController();

        var result = Assert.IsType<ObjectResult>(controller.ExecuteLegacyOrchestration());
        var payload = JsonSerializer.Serialize(result.Value);

        Assert.Equal(StatusCodes.Status410Gone, result.StatusCode);
        Assert.Contains("LEGACY_ROUTE_RETIRED", payload);
        Assert.Contains("/api/bff/orchestration/execute", payload);
    }

    [Theory]
    [InlineData("[HttpGet(\"bff/cards/{cardId}/settings\")]")]
    [InlineData("[HttpGet(\"bff/banks/{accountId}/settings\")]")]
    [InlineData("[HttpGet(\"bff/crypto/{walletId}/settings\")]")]
    [InlineData("[HttpGet(\"bff/payments/settings\")]")]
    [InlineData("[HttpGet(\"bff/passport/omniversal\")]")]
    [InlineData("[HttpGet(\"bff/orchestration/settings\")]")]
    [InlineData("[HttpPost(\"bff/cardportal-orchestration/execute\")]")]
    public void LegacySyntheticRoutes_AreNotActions(string routeAttribute)
    {
        var source = File.ReadAllText(FindLegacyControllerSource());
        var pattern = $"{Regex.Escape(routeAttribute)}\\s*\\[NonAction\\]";

        Assert.Matches(new Regex(pattern, RegexOptions.CultureInvariant), source);
    }

    private static CardPortalSettingsController CreateController() =>
        new(new ThrowingHttpClientFactory(), NullLogger<CardPortalSettingsController>.Instance);

    private static string FindLegacyControllerSource()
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

    private sealed class ThrowingHttpClientFactory : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) =>
            throw new InvalidOperationException($"HTTP client {name} was not expected in this test.");
    }
}
