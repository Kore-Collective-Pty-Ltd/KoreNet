using System.Security.Claims;
using Common.Fabric.Services;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class TrustTransparencyControllerTests
{
    [Fact]
    public void OrdinaryAuthenticatedUserReceivesPublicDisclosureOnly()
    {
        var controller = Controller("user");
        var request = new TrustTransparencyRequest("corr", "cause",
            [Item("PUB", EvidenceDisclosureClass.Public), Item("INT", EvidenceDisclosureClass.Internal)]);

        var result = controller.BuildCatalogue(request, new TrustTransparencyService());
        var catalogue = Assert.IsType<TrustTransparencyCatalogue>(Assert.IsType<OkObjectResult>(result.Result).Value);

        Assert.Equal("public", catalogue.ViewerRole);
        Assert.Single(catalogue.Items);
    }

    [Theory]
    [InlineData("partner", "partner")]
    [InlineData("compliance", "regulator")]
    [InlineData("regulator", "regulator")]
    [InlineData("internal_audit", "internal-audit")]
    [InlineData("superadmin", "internal-audit")]
    public void DisclosureRoleIsDerivedFromAuthenticatedClaims(string role, string expected)
    {
        var controller = Controller(role);
        var request = new TrustTransparencyRequest("corr", "cause",
            [Item("PUB", EvidenceDisclosureClass.Public)]);

        var result = controller.BuildCatalogue(request, new TrustTransparencyService());
        var catalogue = Assert.IsType<TrustTransparencyCatalogue>(Assert.IsType<OkObjectResult>(result.Result).Value);

        Assert.Equal(expected, catalogue.ViewerRole);
    }

    private static TrustTransparencyController Controller(string role)
    {
        var identity = new ClaimsIdentity(
            [new Claim(ClaimTypes.NameIdentifier, "KID-USER"), new Claim(ClaimTypes.Role, role)],
            "test");
        return new TrustTransparencyController
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext { User = new ClaimsPrincipal(identity) }
            }
        };
    }

    private static TransparencyEvidenceItem Item(string id, EvidenceDisclosureClass classification) => new()
    {
        EvidenceId = id,
        EvidenceType = "control",
        Status = "PASS",
        GeneratedAtUtc = new DateTime(2026, 7, 11, 12, 0, 0, DateTimeKind.Utc),
        EvidenceSha256 = new string('a', 64),
        DisclosureClass = classification,
        Attributes = new Dictionary<string, string>()
    };
}