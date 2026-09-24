using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using FluentAssertions;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public class CoreBankingHealthCancellationTests
{
    private const string PrivateMessage = "private provider diagnostics: account=TEST-ACCOUNT credential=TEST-SECRET";

    [Fact]
    public async Task AlreadyCanceledCallerDoesNotProbeAuditOrLog()
    {
        using var fixture = new HealthFixture();
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();

        var exception = await Assert.ThrowsAsync<OperationCanceledException>(
            () => fixture.Connector.CheckHealthAsync(cancellation.Token));

        AssertSanitizedCancellation(exception, cancellation.Token);
        fixture.Connector.ProbeCalls.Should().Be(0);
        fixture.Audit.VerifyNoOtherCalls();
        fixture.Logger.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData("cancellation")]
    [InlineData("timeout")]
    [InlineData("provider")]
    public async Task CallerCancellationThrowsFreshSanitizedException(string failureKind)
    {
        using var fixture = new HealthFixture();
        using var cancellation = new CancellationTokenSource();
        var providerException = Failure(failureKind);
        providerException.Data["private"] = PrivateMessage;
        fixture.Connector.Probe = token =>
        {
            token.Should().Be(cancellation.Token);
            cancellation.Cancel();
            return Task.FromException<ConnectorHealthResult>(providerException);
        };

        var exception = await Assert.ThrowsAsync<OperationCanceledException>(
            () => fixture.Connector.CheckHealthAsync(cancellation.Token));

        exception.Should().NotBeSameAs(providerException);
        AssertSanitizedCancellation(exception, cancellation.Token);
        fixture.Connector.ProbeCalls.Should().Be(1);
        fixture.Audit.VerifyNoOtherCalls();
        AssertPrivateLogsAbsent(fixture.Logger, expectError: false);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task ProbeIgnoringCancellationCannotReturnHealthOrAuditSuccess(bool healthy)
    {
        using var fixture = new HealthFixture();
        using var cancellation = new CancellationTokenSource();
        fixture.Connector.Probe = _ =>
        {
            cancellation.Cancel();
            return Task.FromResult(fixture.Result with { IsHealthy = healthy });
        };

        var exception = await Assert.ThrowsAsync<OperationCanceledException>(
            () => fixture.Connector.CheckHealthAsync(cancellation.Token));

        AssertSanitizedCancellation(exception, cancellation.Token);
        fixture.Audit.VerifyNoOtherCalls();
        AssertPrivateLogsAbsent(fixture.Logger, expectError: false);
    }

    [Theory]
    [InlineData("cancellation")]
    [InlineData("timeout")]
    [InlineData("provider")]
    public async Task FailureWithoutCallerCancellationReturnsSanitizedUnhealthy(string failureKind)
    {
        using var fixture = new HealthFixture();
        using var cancellation = new CancellationTokenSource();
        fixture.Connector.Probe = _ => Task.FromException<ConnectorHealthResult>(Failure(failureKind));

        var result = await fixture.Connector.CheckHealthAsync(cancellation.Token);

        cancellation.IsCancellationRequested.Should().BeFalse();
        AssertSanitizedFailure(result, fixture.Connector);
        fixture.Audit.VerifyNoOtherCalls();
        AssertPrivateLogsAbsent(fixture.Logger, expectError: true);
    }

    [Fact]
    public async Task AuditFailureDoesNotExposePrivateExceptionDetails()
    {
        using var fixture = new HealthFixture();
        fixture.Audit.Setup(audit => audit.LogAsync("ConnectorHealthCheck", It.IsAny<object>()))
            .ThrowsAsync(new InvalidOperationException(PrivateMessage, new Exception(PrivateMessage)));

        var result = await fixture.Connector.CheckHealthAsync();

        AssertSanitizedFailure(result, fixture.Connector);
        fixture.Audit.Verify(audit => audit.LogAsync("ConnectorHealthCheck", It.IsAny<object>()), Times.Once);
        fixture.Audit.VerifyNoOtherCalls();
        AssertPrivateLogsAbsent(fixture.Logger, expectError: true);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task CancellationDuringAuditCannotReturnHealthOrExposeAuditException(bool auditThrows)
    {
        using var fixture = new HealthFixture();
        using var cancellation = new CancellationTokenSource();
        fixture.Audit.Setup(audit => audit.LogAsync("ConnectorHealthCheck", It.IsAny<object>()))
            .Returns(() =>
            {
                cancellation.Cancel();
                return auditThrows
                    ? Task.FromException(new OperationCanceledException(PrivateMessage))
                    : Task.CompletedTask;
            });

        var exception = await Assert.ThrowsAsync<OperationCanceledException>(
            () => fixture.Connector.CheckHealthAsync(cancellation.Token));

        AssertSanitizedCancellation(exception, cancellation.Token);
        fixture.Audit.Verify(audit => audit.LogAsync("ConnectorHealthCheck", It.IsAny<object>()), Times.Once);
        fixture.Audit.VerifyNoOtherCalls();
        AssertPrivateLogsAbsent(fixture.Logger, expectError: false);
    }

    [Fact]
    public async Task SuccessfulProbePreservesResultAndHealthAudit()
    {
        using var fixture = new HealthFixture();

        var result = await fixture.Connector.CheckHealthAsync();

        result.Should().BeSameAs(fixture.Result);
        fixture.Connector.ProbeCalls.Should().Be(1);
        fixture.Audit.Verify(audit => audit.LogAsync("ConnectorHealthCheck", It.Is<object>(
            payload => System.Text.Json.JsonSerializer.Serialize(payload, (System.Text.Json.JsonSerializerOptions?)null)
                .Contains("\"IsHealthy\":true"))), Times.Once);
        fixture.Audit.VerifyNoOtherCalls();
        AssertPrivateLogsAbsent(fixture.Logger, expectError: false);
    }

    private static Exception Failure(string kind) => kind switch
    {
        "cancellation" => new OperationCanceledException(PrivateMessage, new Exception(PrivateMessage)),
        "timeout" => new TaskCanceledException(PrivateMessage, new TimeoutException(PrivateMessage)),
        _ => new HttpRequestException(PrivateMessage, new Exception(PrivateMessage))
    };

    private static void AssertSanitizedCancellation(OperationCanceledException exception, CancellationToken token)
    {
        exception.CancellationToken.Should().Be(token);
        exception.InnerException.Should().BeNull();
        exception.Data.Count.Should().Be(0);
        exception.ToString().Should().NotContain(PrivateMessage);
    }

    private static void AssertSanitizedFailure(ConnectorHealthResult result, CoreBankingConnectorBase connector)
    {
        result.IsHealthy.Should().BeFalse();
        result.ConnectorId.Should().Be(connector.ConnectorId);
        result.SystemName.Should().Be(connector.SystemName);
        result.Version.Should().Be(connector.Version);
        result.ErrorMessage.Should().Be("Health check failed.");
        result.Diagnostics.Should().BeNull();
        result.ToString().Should().NotContain(PrivateMessage);
    }

    private static void AssertPrivateLogsAbsent(Mock<ILogger> logger, bool expectError)
    {
        var logs = logger.Invocations.Where(invocation => invocation.Method.Name == nameof(ILogger.Log)).ToList();
        logs.Count(invocation => (LogLevel)invocation.Arguments[0] == LogLevel.Error)
            .Should().Be(expectError ? 1 : 0);
        foreach (var log in logs)
        {
            log.Arguments[2].ToString().Should().NotContain(PrivateMessage);
            log.Arguments[3].Should().BeNull();
        }
    }

    private sealed class HealthFixture : IDisposable
    {
        private readonly HttpClient _client = new();
        public Mock<ILogger> Logger { get; } = new();
        public Mock<IAuditTrail> Audit { get; } = new(MockBehavior.Strict);
        public ConnectorHealthResult Result { get; } = new(true, "TEST", "Test system", "7.7.7", DateTime.UtcNow);
        public HealthConnector Connector { get; }

        public HealthFixture()
        {
            Audit.Setup(audit => audit.LogAsync("ConnectorHealthCheck", It.IsAny<object>()))
                .Returns(Task.CompletedTask);
            Connector = new HealthConnector(Logger.Object, Audit.Object, _client, _ => Task.FromResult(Result));
        }

        public void Dispose() => _client.Dispose();
    }

    private sealed class HealthConnector(
        ILogger logger, IAuditTrail audit, HttpClient client,
        Func<CancellationToken, Task<ConnectorHealthResult>> probe)
        : CoreBankingConnectorBase(logger, audit, Mock.Of<ILickSigner>(), client)
    {
        public override string ConnectorId => "TEST";
        public override string SystemName => "Test system";
        public int ProbeCalls { get; private set; }
        public Func<CancellationToken, Task<ConnectorHealthResult>> Probe { get; set; } = probe;

        protected override Task<ConnectorHealthResult> CheckHealthCoreAsync(CancellationToken ct)
        {
            ProbeCalls++;
            return Probe(ct);
        }

        protected override Task<AccountDiscoveryResult> DiscoverAccountsCoreAsync(AccountDiscoveryRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<LedgerStateResult> QueryLedgerStateCoreAsync(LedgerStateRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<TransactionRetrievalResult> RetrieveTransactionsCoreAsync(TransactionRetrievalRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<PostingStatusResult> QueryPostingStatusCoreAsync(PostingStatusRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<ArtifactRetrievalResult> RetrieveArtifactsCoreAsync(ArtifactRetrievalRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<PostingExecutionResult> ExecutePostingCoreAsync(PostingExecutionRequest request, CancellationToken ct)
            => throw new NotSupportedException();
        protected override Task<NostroQueryResult> QueryNostroCoreAsync(NostroQueryRequest request, CancellationToken ct)
            => throw new NotSupportedException();
    }
}