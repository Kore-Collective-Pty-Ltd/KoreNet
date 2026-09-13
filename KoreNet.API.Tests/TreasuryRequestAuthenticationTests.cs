using System.Security.Claims;
using KoreNet.API.Auth;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class TreasuryRequestAuthenticationTests
{
    [Fact]
    public async Task AutoExecuteNeverInvokesTheOrchestrator()
    {
        var orchestrator = new Mock<global::Common.Fabric.Services.TreasuryCryptoPurchase.ITreasuryCryptoPurchaseOrchestrator>(MockBehavior.Strict);
        var controller = new KoreNet.API.Controllers.TreasuryCryptoPurchaseController(
            Microsoft.Extensions.Logging.Abstractions.NullLogger<KoreNet.API.Controllers.TreasuryCryptoPurchaseController>.Instance,
            orchestrator.Object, Mock.Of<global::Common.Fabric.Services.IUniversalLickService>(),
            Mock.Of<global::Common.Fabric.Services.IUniversalVisibilityService>())
        {
            ControllerContext = new Microsoft.AspNetCore.Mvc.ControllerContext { HttpContext = new DefaultHttpContext() }
        };
        var request = new global::Common.Fabric.Services.TreasuryCryptoPurchase.CreateTreasuryCryptoIntentRequest();
        var result = Assert.IsType<Microsoft.AspNetCore.Mvc.ObjectResult>(await controller.InternalAutoExecute(request, default));
        Assert.Equal(410, result.StatusCode);
        orchestrator.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task HeadersAndSyntheticPrincipalCannotAuthenticate(bool failedToken)
    {
        var authentication = new Mock<IAuthenticationService>(MockBehavior.Strict);
        authentication.Setup(service => service.AuthenticateAsync(It.IsAny<HttpContext>(), "Bearer"))
            .ReturnsAsync(failedToken ? AuthenticateResult.Fail("invalid token") : AuthenticateResult.NoResult());
        authentication.Setup(service => service.ChallengeAsync(It.IsAny<HttpContext>(), "Bearer", null))
            .Returns(Task.CompletedTask);
        using var services = new ServiceCollection().AddSingleton(authentication.Object).BuildServiceProvider();
        var context = new DefaultHttpContext { RequestServices = services };
        context.User = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim(ClaimTypes.Role, "SuperAdmin") }, "InternalTreasury"));
        context.Request.Headers["x-lick-ts"] = "123";
        context.Request.Headers["x-lick-sig"] = "not-a-signature";
        context.Request.Headers["X-KoreNet-Service-Key"] = "untrusted";
        context.Items["InternalTreasuryAutoApproval"] = true;
        context.Items["LICKBypassed"] = true;
        context.Items["LICKAuthenticated"] = true;

        Assert.False(await TreasuryRequestAuthentication.RequireBearerAsync(context));
        Assert.False(context.User.Identity!.IsAuthenticated);
        Assert.Empty(context.User.Claims);
        Assert.Empty(context.Items);
        authentication.Verify(service => service.ChallengeAsync(context, "Bearer", null), Times.Once);
    }

    [Fact]
    public async Task ValidBearerRetainsOnlyValidatedClaimsWithoutApprovalFlags()
    {
        var principal = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim("sub", "operator") }, "Bearer"));
        var authentication = new Mock<IAuthenticationService>(MockBehavior.Strict);
        authentication.Setup(service => service.AuthenticateAsync(It.IsAny<HttpContext>(), "Bearer"))
            .ReturnsAsync(AuthenticateResult.Success(new AuthenticationTicket(principal, "Bearer")));
        using var services = new ServiceCollection().AddSingleton(authentication.Object).BuildServiceProvider();
        var context = new DefaultHttpContext { RequestServices = services };

        Assert.True(await TreasuryRequestAuthentication.RequireBearerAsync(context));
        Assert.Same(principal, context.User);
        Assert.False(context.User.IsInRole("SuperAdmin"));
        Assert.Empty(context.Items);
        authentication.Verify(service => service.ChallengeAsync(It.IsAny<HttpContext>(), It.IsAny<string>(), It.IsAny<AuthenticationProperties>()), Times.Never);
    }
}