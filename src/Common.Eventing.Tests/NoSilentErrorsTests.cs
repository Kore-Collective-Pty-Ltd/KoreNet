using Azure.Messaging.ServiceBus;
using FluentAssertions;
using KoreNet.Common.Eventing;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Moq;
using System.Net;
using Xunit;

namespace KoreNet.Common.Eventing.Tests;

/// <summary>
/// "No silent errors" tests: verifies that every unhandled exception path publishes
/// an ErrorEvent via IEventPublisher.
/// </summary>
public class NoSilentErrorsTests
{
    [Fact]
    public async Task ErrorEventMiddleware_OnUnhandledException_PublishesErrorEvent()
    {
        // Arrange
        var publisherMock = new Mock<IEventPublisher>();
        var publishedErrors = new List<(ErrorEvent evt, string topic)>();
        publisherMock
            .Setup(p => p.PublishErrorAsync(
                It.IsAny<ErrorEvent>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
            .Callback<ErrorEvent, string, CancellationToken>((e, t, _) => publishedErrors.Add((e, t)))
            .Returns(Task.CompletedTask);

        var logMock = new Mock<ILogger>();

        // Act: invoke middleware with a handler that throws
        RequestDelegate throwingNext = _ => throw new InvalidOperationException("Test explosion");
        var mw = new ErrorEventMiddleware(
            throwingNext, publisherMock.Object,
            logMock.Object,
            "TestComponent",
            ServiceBusTopics.InfrastructureErrors);

        var httpCtx = new DefaultHttpContext();
        httpCtx.Response.Body = new MemoryStream();

        await mw.InvokeAsync(httpCtx);

        // Assert
        httpCtx.Response.StatusCode.Should().Be(500);
        publishedErrors.Should().HaveCount(1);
        publishedErrors[0].evt.ErrorCode.Should().Be(ErrorCodes.UnhandledException);
        publishedErrors[0].evt.Component.Should().Be("TestComponent");
        publishedErrors[0].topic.Should().Be(ServiceBusTopics.InfrastructureErrors);
    }

    [Fact]
    public async Task ErrorEventMiddleware_OnSuccess_DoesNotPublishErrorEvent()
    {
        var publisherMock = new Mock<IEventPublisher>();
        var logMock2 = new Mock<ILogger>();

        RequestDelegate okNext = ctx =>
        {
            ctx.Response.StatusCode = 200;
            return Task.CompletedTask;
        };

        var mw = new ErrorEventMiddleware(
            okNext, publisherMock.Object,
            logMock2.Object,
            "TestComponent",
            ServiceBusTopics.InfrastructureErrors);

        var httpCtx = new DefaultHttpContext();
        httpCtx.Response.Body = new MemoryStream();

        await mw.InvokeAsync(httpCtx);

        publisherMock.Verify(
            p => p.PublishErrorAsync(
                It.IsAny<ErrorEvent>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()),
            Times.Never);
    }

    [Fact]
    public void EventEnvelope_Create_SetsAllFields()
    {
        var payload = new { Value = 42 };
        var env = EventEnvelope.Create("test.event.fired", payload,
            correlationId: "corr-1", causationId: "cause-1", tenantId: "tenant-1");

        env.Type.Should().Be("test.event.fired");
        env.CorrelationId.Should().Be("corr-1");
        env.CausationId.Should().Be("cause-1");
        env.TenantId.Should().Be("tenant-1");
        env.SchemaVersion.Should().Be(1);
        env.Id.Should().NotBe(Guid.Empty);
        env.Ts.Should().BeCloseTo(DateTimeOffset.UtcNow, precision: TimeSpan.FromSeconds(5));
    }

    [Fact]
    public void ErrorCodes_AllDefined_AreNonEmpty()
    {
        var codes = new[]
        {
            ErrorCodes.RoutingNoEligibleRoute,
            ErrorCodes.RoutingPolicyConflict,
            ErrorCodes.LiquidityInsufficient,
            ErrorCodes.ReservationConflict,
            ErrorCodes.FinalityTimeout,
            ErrorCodes.FinalityReorg,
            ErrorCodes.BankCutoffMissed,
            ErrorCodes.BridgeProofInvalid,
            ErrorCodes.MintCapExceeded,
            ErrorCodes.ReconMismatch,
            ErrorCodes.UnhandledException
        };

        codes.Should().OnlyContain(c => !string.IsNullOrEmpty(c));
        codes.Should().OnlyHaveUniqueItems();
    }

    [Fact]
    public void ServiceBusTopics_AllDefined_AreNonEmpty()
    {
        var topics = new[]
        {
            ServiceBusTopics.PaymentErrors,
            ServiceBusTopics.SettlementErrors,
            ServiceBusTopics.ComplianceErrors,
            ServiceBusTopics.InfrastructureErrors,
            ServiceBusTopics.VaultErrors
        };

        topics.Should().OnlyContain(t => !string.IsNullOrEmpty(t));
        topics.Should().OnlyHaveUniqueItems();
    }
}
