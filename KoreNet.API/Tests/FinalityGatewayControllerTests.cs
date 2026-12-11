using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Moq;
using PaymentFinality.Module.Models;
using PaymentFinality.Module.Services;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class FinalityGatewayControllerTests
{
    [Fact]
    public async Task GetByUetr_ReturnsCanonicalFinalityStatus()
    {
        var uetr = Guid.Parse("480f3760-60a4-4e78-b2f3-66ab732fecc9");
        var service = new Mock<IPaymentFinalityService>();
        service.Setup(x => x.GetFinalityStatusByUetrAsync(uetr, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new PaymentFinalityStatus
            {
                KoreId = "KORE-TEST",
                UETR = uetr,
                CurrentState = "ECONOMICALLY_FINAL",
                EconomicallyFinal = true
            });

        var controller = new FinalityGatewayController(
            service.Object,
            Mock.Of<ILogger<FinalityGatewayController>>());
        controller.ControllerContext = new ControllerContext
        {
            HttpContext = new DefaultHttpContext()
        };

        var result = await controller.GetByUetr(uetr.ToString(), CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        Assert.NotNull(ok.Value);
        var json = System.Text.Json.JsonSerializer.Serialize(ok.Value);
        Assert.Contains("\"source\":\"PaymentFinality.Module\"", json);
        Assert.Contains("\"EconomicallyFinal\":true", json);
        Assert.Contains("\"CurrentState\":\"ECONOMICALLY_FINAL\"", json);
    }

    [Fact]
    public async Task GetByUetr_ReturnsBadRequestForInvalidUetr()
    {
        var controller = new FinalityGatewayController(
            Mock.Of<IPaymentFinalityService>(),
            Mock.Of<ILogger<FinalityGatewayController>>());
        controller.ControllerContext = new ControllerContext
        {
            HttpContext = new DefaultHttpContext()
        };

        var result = await controller.GetByUetr("not-a-uetr", CancellationToken.None);

        Assert.IsType<BadRequestObjectResult>(result);
    }

    [Fact]
    public async Task GetByUetr_ReturnsNotFoundWhenPaymentFinalityHasNoRecord()
    {
        var uetr = Guid.Parse("480f3760-60a4-4e78-b2f3-66ab732fecc9");
        var service = new Mock<IPaymentFinalityService>();
        service.Setup(x => x.GetFinalityStatusByUetrAsync(uetr, It.IsAny<CancellationToken>()))
            .ThrowsAsync(new KeyNotFoundException());

        var controller = new FinalityGatewayController(
            service.Object,
            Mock.Of<ILogger<FinalityGatewayController>>());
        controller.ControllerContext = new ControllerContext
        {
            HttpContext = new DefaultHttpContext()
        };

        var result = await controller.GetByUetr(uetr.ToString(), CancellationToken.None);

        Assert.IsType<NotFoundObjectResult>(result);
    }
}
