using System.Net;
using System.Security.Claims;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests;

public sealed class ZeroTrustGateProbeContinuousAuthTests
{
    private const string GateProbePath = "/api/v1/fleet/zero-trust/validate";

    [Theory]
    [InlineData("Bypass")]
    [InlineData("Audit")]
    public async Task GateProbe_CarryingExternalClientIp_IsAdmittedOutsideEnforce(string mode)
    {
        // nginx sets X-Real-IP to the public caller, so the trusted-CIDR check
        // can never pass; every gated dashboard 401s if the probe is not exempt.
        var context = CreateGateProbeContext(realIp: "172.176.140.129");
        var nextCalled = false;
        var middleware = CreateMiddleware(mode, _ =>
        {
            nextCalled = true;
            return Task.CompletedTask;
        });

        await middleware.InvokeAsync(context);

        Assert.True(nextCalled);
        Assert.Equal(StatusCodes.Status200OK, context.Response.StatusCode);
    }

    [Fact]
    public async Task GateProbe_CarryingExternalClientIp_IsDeniedUnderEnforce()
    {
        var context = CreateGateProbeContext(realIp: "172.176.140.129");
        var nextCalled = false;
        var middleware = CreateMiddleware("Enforce", _ =>
        {
            nextCalled = true;
            return Task.CompletedTask;
        });

        await middleware.InvokeAsync(context);

        Assert.False(nextCalled);
        Assert.Contains(
            context.Response.StatusCode,
            new[] { StatusCodes.Status401Unauthorized, StatusCodes.Status403Forbidden });
    }

    private static ZeroTrustMiddleware CreateMiddleware(string gateProbeMode, RequestDelegate next)
    {
        var security = new Mock<IMilitaryGradeSecurity>();
        security
            .Setup(service => service.LogSecurityEventAsync(
                It.IsAny<string>(),
                It.IsAny<string>(),
                It.IsAny<SecurityLevel>()))
            .Returns(Task.CompletedTask);

        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["ZeroTrust:Enabled"] = "true",
                ["ZeroTrust:UniversalMtlsEnabled"] = "false",
                ["ZeroTrust:GateProbeMode"] = gateProbeMode,
                ["ZeroTrust:TrustedCIDRs:0"] = "10.224.0.0/16"
            })
            .Build();

        return new ZeroTrustMiddleware(
            next,
            NullLogger<ZeroTrustMiddleware>.Instance,
            security.Object,
            configuration);
    }

    private static DefaultHttpContext CreateGateProbeContext(string realIp)
    {
        var context = new DefaultHttpContext
        {
            User = new ClaimsPrincipal(new ClaimsIdentity())
        };
        // the subrequest really does originate inside the cluster
        context.Connection.RemoteIpAddress = IPAddress.Parse("10.224.0.15");
        context.Request.Method = HttpMethods.Get;
        context.Request.Path = GateProbePath;
        context.Request.Headers["X-Real-IP"] = realIp;
        context.Request.Headers["X-Forwarded-For"] = realIp;
        context.Request.Headers["X-Sent-From"] = "nginx-ingress-controller";
        context.Request.Headers["X-Zero-Trust-Probe"] = "sovereign-gate";
        context.Request.Headers["X-Original-URI"] = "/";
        return context;
    }
}
