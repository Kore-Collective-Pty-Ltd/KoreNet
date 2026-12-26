using System.Reflection;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using PaymentFinality.Module.Services;
using PaymentFinality.Module.Workers;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class RtnAckProjectionConsumerRegressionTests
{
    private static Task InvokeAsync(RtnAckProjectionConsumer consumer, string methodName, bool flag, string? correlationOverride = null)
    {
        var method = typeof(RtnAckProjectionConsumer).GetMethod(methodName, BindingFlags.NonPublic | BindingFlags.Instance)!;
        var parameters = method.GetParameters();
        var payload = Activator.CreateInstance(parameters[0].ParameterType, nonPublic: true)!;
        foreach (var name in new[] { "WatchedRef", "KoreId", "OutboundMessageId", "Source" })
            payload.GetType().GetProperty(name)?.SetValue(payload, "SYNTHETIC-RETRY-CORRELATION");
        payload.GetType().GetProperty("Source")?.SetValue(payload, "synthetic-observer-source");
        payload.GetType().GetProperty("CorrelationId")?.SetValue(payload, correlationOverride);
        return (Task)method.Invoke(consumer, parameters.Length == 1 ? new[] { payload } : new object[] { payload, flag })!;
    }

    [Theory]
    [InlineData("OnAckAsync", false)]
    [InlineData("OnAckAsync", true)]
    [InlineData("OnOverdueAsync", false)]
    [InlineData("OnTruthVerdictAsync", false)]
    [InlineData("OnTruthVerdictAsync", true)]
    public async Task FailedProjectionEscapesHandlerSoBrokerCanRedeliver(string methodName, bool flag)
    {
        var failure = new IOException("synthetic persistence failure");
        var projection = new Mock<IRtnFinalityProjectionService>(MockBehavior.Strict);
        projection.Setup(p => p.EnsureTrackedAsync(It.IsAny<RtnFinalityProjectionInput>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(failure);
        projection.Setup(p => p.ProjectPostingAcceptanceAsync(It.IsAny<RtnFinalityProjectionInput>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(failure);
        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        var bus = new Mock<IMessageBus>();
        using var services = new ServiceCollection()
            .AddSingleton(projection.Object).AddSingleton(audit.Object).BuildServiceProvider();
        using var consumer = new RtnAckProjectionConsumer(bus.Object, services.GetRequiredService<IServiceScopeFactory>(),
            NullLogger<RtnAckProjectionConsumer>.Instance);

        var actual = await Assert.ThrowsAsync<InvalidOperationException>(() => InvokeAsync(consumer, methodName, flag));

        Assert.Same(failure, actual.InnerException);
        audit.Verify(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>()), Times.Once);
    }

    [Theory]
    [InlineData("OnAckAsync", false)]
    [InlineData("OnAckAsync", true)]
    [InlineData("OnOverdueAsync", false)]
    [InlineData("OnTruthVerdictAsync", false)]
    [InlineData("OnTruthVerdictAsync", true)]
    public async Task MissingCorrelatedRecordMustNotBeAcknowledgedAsProcessed(string methodName, bool flag)
    {
        var projection = new Mock<IRtnFinalityProjectionService>();
        var missing = new RtnFinalityProjectionResult { EntityFound = false, BlockReason = "synthetic instruction not yet available" };
        projection.Setup(p => p.EnsureTrackedAsync(It.IsAny<RtnFinalityProjectionInput>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(missing);
        projection.Setup(p => p.ProjectPostingAcceptanceAsync(It.IsAny<RtnFinalityProjectionInput>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(missing);
        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        using var services = new ServiceCollection()
            .AddSingleton(projection.Object).AddSingleton(audit.Object).BuildServiceProvider();
        using var consumer = new RtnAckProjectionConsumer(Mock.Of<IMessageBus>(), services.GetRequiredService<IServiceScopeFactory>(),
            NullLogger<RtnAckProjectionConsumer>.Instance);

        await Assert.ThrowsAsync<InvalidOperationException>(() => InvokeAsync(consumer, methodName, flag));

        audit.Verify(a => a.LogAsync(It.Is<string>(s => s.EndsWith("ProjectionFailed")), It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task NonPromotingObservationRemainsAuditVisibleWithoutClaimingCredit()
    {
        var projection = new Mock<IRtnFinalityProjectionService>();
        projection.Setup(p => p.ProjectPostingAcceptanceAsync(It.IsAny<RtnFinalityProjectionInput>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new RtnFinalityProjectionResult
            {
                EntityFound = true, Projected = false, KoreId = "SYNTHETIC-RETRY-CORRELATION",
                FinalState = "INITIATED", BlockReason = "synthetic institutional attestation absent"
            });
        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        using var services = new ServiceCollection()
            .AddSingleton(projection.Object).AddSingleton(audit.Object).BuildServiceProvider();
        using var consumer = new RtnAckProjectionConsumer(Mock.Of<IMessageBus>(), services.GetRequiredService<IServiceScopeFactory>(),
            NullLogger<RtnAckProjectionConsumer>.Instance);

        await InvokeAsync(consumer, "OnAckAsync", false);

        audit.Verify(a => a.LogAsync("RtnProjectionObservedWithoutPromotion", It.IsAny<object>()), Times.Once);
        projection.Verify(p => p.ProjectBeneficiaryCreditAsync(It.IsAny<RtnFinalityProjectionInput>(),
            It.IsAny<CancellationToken>()), Times.Never);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("synthetic-wire-correlation")]
    public async Task TruthObservationPreservesCorrelationRatherThanUsingSourceLabel(string? wireCorrelation)
    {
        RtnFinalityProjectionInput? captured = null;
        var projection = new Mock<IRtnFinalityProjectionService>();
        projection.Setup(p => p.EnsureTrackedAsync(It.IsAny<RtnFinalityProjectionInput>(), It.IsAny<CancellationToken>()))
            .Callback<RtnFinalityProjectionInput, CancellationToken>((input, _) => captured = input)
            .ReturnsAsync(new RtnFinalityProjectionResult { EntityFound = true });
        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        using var services = new ServiceCollection()
            .AddSingleton(projection.Object).AddSingleton(audit.Object).BuildServiceProvider();
        using var consumer = new RtnAckProjectionConsumer(Mock.Of<IMessageBus>(), services.GetRequiredService<IServiceScopeFactory>(),
            NullLogger<RtnAckProjectionConsumer>.Instance);

        await InvokeAsync(consumer, "OnTruthVerdictAsync", true, wireCorrelation);

        Assert.NotNull(captured);
        Assert.Equal(wireCorrelation ?? "SYNTHETIC-RETRY-CORRELATION", captured.CorrelationId);
        projection.Verify(p => p.ProjectBeneficiaryCreditAsync(It.IsAny<RtnFinalityProjectionInput>(),
            It.IsAny<CancellationToken>()), Times.Never);
    }

    [Theory]
    [InlineData("accepted")]
    [InlineData("skipped")]
    [InlineData("brokerFailure")]
    [InlineData("auditFailure")]
    public async Task FailureReportingIsCorrelatedSanitizedAndCannotAcknowledgeFailedProcessing(string mode)
    {
        var failure = new IOException("SYNTHETIC-PRIVATE-ERROR-CONTENT");
        var projection = new Mock<IRtnFinalityProjectionService>();
        projection.Setup(p => p.EnsureTrackedAsync(It.IsAny<RtnFinalityProjectionInput>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(failure);
        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
            .Returns(() => mode == "auditFailure" ? Task.FromException(new IOException("synthetic audit outage")) : Task.CompletedTask);
        var events = new List<System.Text.Json.JsonElement>();
        var messageIds = new List<string>();
        var bus = new Mock<IMessageBus>();
        bus.Setup(b => b.TryPublishAsync(It.IsAny<string>(), It.IsAny<It.IsAnyType>(), It.IsAny<string?>()))
            .Callback(new InvocationAction(i =>
            {
                Assert.Equal("korenet-settlement-errors", i.Arguments[0]);
                events.Add(System.Text.Json.JsonSerializer.SerializeToElement(i.Arguments[1]));
                messageIds.Add((string)i.Arguments[2]);
            }))
            .Returns(() => mode == "brokerFailure" ? Task.FromException<bool>(new IOException("synthetic broker outage"))
                : Task.FromResult(mode != "skipped"));
        using var services = new ServiceCollection()
            .AddSingleton(projection.Object).AddSingleton(audit.Object).BuildServiceProvider();
        using var consumer = new RtnAckProjectionConsumer(bus.Object, services.GetRequiredService<IServiceScopeFactory>(),
            NullLogger<RtnAckProjectionConsumer>.Instance);

        for (var delivery = 0; delivery < 2; delivery++)
        {
            var actual = await Assert.ThrowsAsync<InvalidOperationException>(() => InvokeAsync(consumer, "OnOverdueAsync", false));
            Assert.Same(failure, actual.InnerException);
            Assert.DoesNotContain("SYNTHETIC-PRIVATE-ERROR-CONTENT", actual.Message);
        }

        Assert.Equal(2, events.Count);
        Assert.Equal(messageIds[0], messageIds[1]);
        foreach (var item in events)
        {
            Assert.Equal("RtnOverdueProjectionFailed", item.GetProperty("eventType").GetString());
            Assert.Equal("SYNTHETIC-RETRY-CORRELATION", item.GetProperty("correlationId").GetString());
            Assert.False(string.IsNullOrWhiteSpace(item.GetProperty("causationId").GetString()));
            Assert.NotEqual(default, item.GetProperty("timestampUtc").GetDateTime());
            Assert.Equal(nameof(IOException), item.GetProperty("errorType").GetString());
            Assert.DoesNotContain("SYNTHETIC-PRIVATE-ERROR-CONTENT", item.GetRawText());
        }
    }
}
