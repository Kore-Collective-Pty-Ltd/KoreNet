using System;
using System.Text.Json;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class BankingLedgerReadIsolationTests
{
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task ServiceCredentialCannotReadUnscopedLedger(bool statements)
    {
        var bus = new Mock<IMessageBus>();
        bus.SetReturnsDefault(Task.CompletedTask);
        using var services = new ServiceCollection().AddSingleton(bus.Object).BuildServiceProvider();
        var controller = Controller(services);

        var action = statements
            ? await controller.BankingStatements("fixture@example.test")
            : await controller.BankingTransactionsQuery("fixture@example.test");

        var response = Assert.IsType<ObjectResult>(action);
        Assert.Equal(503, response.StatusCode);
        var body = JsonSerializer.SerializeToElement(response.Value);
        Assert.Equal("customer_ledger_scope_unavailable", body.GetProperty("error").GetString());
        Assert.Equal("no-store", controller.Response.Headers.CacheControl.ToString());
        Assert.False(body.TryGetProperty("items", out _));
        Assert.False(body.TryGetProperty("transactions", out _));
        Assert.False(body.TryGetProperty("statements", out _));
        var publication = Assert.Single(bus.Invocations);
        Assert.Equal("korenet-infrastructure-errors", publication.Arguments[0]);
        var audit = JsonSerializer.SerializeToElement(publication.Arguments[1]);
        Assert.Equal("banking.customer_ledger_scope.unavailable", audit.GetProperty("eventType").GetString());
        Assert.Equal("isolation-test", audit.GetProperty("correlationId").GetString());
        Assert.Equal("isolation-test", audit.GetProperty("causationId").GetString());
        Assert.DoesNotContain("fixture@example.test", audit.GetRawText());
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task AuditFailureNeverReturnsLedgerData(bool statements)
    {
        var bus = new Mock<IMessageBus>();
        bus.SetReturnsDefault(Task.FromException(new InvalidOperationException("audit unavailable")));
        using var services = new ServiceCollection().AddSingleton(bus.Object).BuildServiceProvider();
        var controller = Controller(services);

        await Assert.ThrowsAsync<InvalidOperationException>(async () =>
        {
            if (statements) await controller.BankingStatements("fixture@example.test");
            else await controller.BankingTransactionsByEmail("fixture@example.test");
        });
        Assert.Equal("no-store", controller.Response.Headers.CacheControl.ToString());
    }

    private static CoreLedgerAccountsController Controller(IServiceProvider services)
    {
        var context = new DefaultHttpContext { RequestServices = services };
        context.Items["LICKAuthenticated"] = true;
        context.Request.Headers["X-Correlation-ID"] = "isolation-test";
        return new CoreLedgerAccountsController(null!, new ConfigurationBuilder().Build(), null!,
            NullLogger<CoreLedgerAccountsController>.Instance, null!, null!)
        {
            ControllerContext = new ControllerContext { HttpContext = context }
        };
    }
}