using System.Reflection;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class PaymentRuntimeProbeTests
{
    private static readonly Type ProbeType = typeof(PaymentExecutionProbeController);

    // Inspect every API controller, including controllers with unrelated names sharing a prefix.
    private static readonly (string Path, MethodInfo Action)[] Routes = FindRoutes().ToArray();

    private static IEnumerable<(string Path, MethodInfo Action)> FindRoutes()
    {
        foreach (var type in ProbeType.Assembly.GetTypes().Where(t =>
                     !t.IsAbstract && typeof(ControllerBase).IsAssignableFrom(t)))
        foreach (var prefix in type.GetCustomAttributes<RouteAttribute>().Select(a => a.Template).DefaultIfEmpty(""))
        foreach (var action in type.GetMethods(BindingFlags.Instance | BindingFlags.Public))
        foreach (var get in action.GetCustomAttributes<HttpGetAttribute>())
        {
            var route = get.Template ?? "";
            var path = route.StartsWith('/') || route.StartsWith("~/", StringComparison.Ordinal)
                ? route.TrimStart('~', '/')
                : prefix.Replace("[controller]", type.Name.EndsWith("Controller", StringComparison.Ordinal)
                    ? type.Name[..^"Controller".Length] : type.Name) + "/" + route;
            yield return (path.Trim('/'), action);
        }
    }

    [Theory]
    [InlineData("api/payments", "Payments", false)]
    [InlineData("api/v1/payment", "PaymentExecution", false)]
    [InlineData("api/v1/payment/probes/payments", "Payments", true)]
    [InlineData("api/v1/payment/probes/post-settlement", "PostSettlement", true)]
    [InlineData("api/v1/payment/probes/mt199-nudge", "MT199Nudge", true)]
    public async Task EachProbeHasOneOwnerAndUsesTheRequestedService(string prefix, string service, bool secured)
    {
        var dependency = new Mock<ILiveDependencyHealthService>(MockBehavior.Strict);
        var ok = new LiveHealthProbeResult { Healthy = true, Ready = true, Payload = new { service } };
        dependency.Setup(p => p.ProbeHealthAsync(service, default)).ReturnsAsync(ok);
        dependency.Setup(p => p.ProbeReadinessAsync(service, default)).ReturnsAsync(ok);
        var services = new Mock<IServiceProvider>();
        services.Setup(p => p.GetService(typeof(ILiveDependencyHealthService))).Returns(dependency.Object);
        var probe = new PaymentExecutionProbeController(NullLogger<PaymentExecutionProbeController>.Instance)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext
                { RequestServices = services.Object } }
        };
        foreach (var endpoint in new[] { "health", "readiness", "metrics" })
        {
            var action = Assert.Single(Routes, r =>
                string.Equals(r.Path, prefix + "/" + endpoint, StringComparison.OrdinalIgnoreCase)).Action;
            Assert.Equal(ProbeType, action.DeclaringType);
            Assert.NotNull(ProbeType.GetCustomAttribute<AuthorizeAttribute>());
            Assert.Equal(!secured, action.IsDefined(typeof(AllowAnonymousAttribute)));
            var task = (Task<IActionResult>)action.Invoke(probe, new object[] { CancellationToken.None })!;
            Assert.IsType<OkObjectResult>(await task);
        }
        dependency.Verify(p => p.ProbeHealthAsync(service, default), Times.Exactly(2));
        dependency.Verify(p => p.ProbeReadinessAsync(service, default), Times.Once);
    }

    [Fact]
    public async Task MissingDependenciesOrNegativeReadinessCannotPass()
    {
        var services = new Mock<IServiceProvider>();
        var probe = new PaymentExecutionProbeController(NullLogger<PaymentExecutionProbeController>.Instance)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext
                { RequestServices = services.Object } }
        };
        Assert.Equal(503, Assert.IsType<ObjectResult>(await probe.PaymentsHealth(default)).StatusCode);
        Assert.Equal(503, Assert.IsType<ObjectResult>(await probe.PostSettlementHealth(default)).StatusCode);
        var dependency = new Mock<ILiveDependencyHealthService>();
        services.Setup(p => p.GetService(typeof(ILiveDependencyHealthService))).Returns(dependency.Object);
        dependency.Setup(p => p.ProbeReadinessAsync(It.IsAny<string>(), default))
            .ReturnsAsync(new LiveHealthProbeResult { Healthy = true, Ready = false });
        Assert.Equal(503, Assert.IsType<ObjectResult>(await probe.PaymentsReadiness(default)).StatusCode);
        Assert.Equal(503, Assert.IsType<ObjectResult>(await probe.PostSettlementReadiness(default)).StatusCode);
        Assert.Equal(503, Assert.IsType<ObjectResult>(await probe.Readiness(default)).StatusCode);
    }
}
