using System;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class LedgerFinalityEndpointTests
{
    [Fact]
    public async Task FinalityQueryFailureFailsClosedAndPublishesSettlementError()
    {
        // The in-memory provider has no relational connection, so the finality query cannot run.
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .Options;
        await using var db = new FabricDbContext(options);
        var publisher = new Mock<IEventPublisher>();
        var controller = new LedgerMonitoringController(
            db,
            new ConfigurationBuilder().Build(),
            NullLogger<LedgerMonitoringController>.Instance,
            publisher.Object)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() }
        };
        controller.HttpContext.Request.Headers["X-Correlation-Id"] = "corr-finality-test";

        var result = await controller.GetFinality(CancellationToken.None);

        var status = Assert.IsType<ObjectResult>(result);
        Assert.Equal(503, status.StatusCode);
        publisher.Verify(
            p => p.PublishAsync("korenet-settlement-errors", It.IsAny<object>(), It.IsAny<CancellationToken>()),
            Times.Once);
    }
}
