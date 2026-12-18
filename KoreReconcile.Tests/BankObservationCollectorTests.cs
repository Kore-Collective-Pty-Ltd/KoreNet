using System.Net;
using System.Text.Json;
using KoreReconcile.Services;
using KoreReconcile.Services.Connectors;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreReconcile.Tests
{
    public class BankObservationCollectorTests
    {
        private const string Uetr = "6f2d41d2-4abc-4aa6-9241-1cc82a3a76ef";
        private const string OtherUetr = "881748db-97f6-4528-9023-54b9ff629b28";
        private const string Sensitive = "private-account-name-reference-token";
        private const string Negative = "{\"ackReceived\":false,\"debitConfirmed\":false,\"status\":\"RJCT\",\"onHold\":false,\"visible\":false,\"credited\":false}";

        [Fact]
        public void Constructor_RequiresRegistryAndAuditSink()
        {
            using var fixture = new Fixture();
            Assert.Throws<ArgumentNullException>(() => new BankObservationCollector(null!, fixture.Sink));
            Assert.Throws<ArgumentNullException>(() => new BankObservationCollector(fixture.Registry, null!));
        }

        [Theory]
        [InlineData(BankObservationOperation.Ack, "ack")]
        [InlineData(BankObservationOperation.Nostro, "nostro")]
        [InlineData(BankObservationOperation.Gpi, "gpi")]
        [InlineData(BankObservationOperation.Inbound, "inbound")]
        public async Task EveryOperation_UsesRegisteredGetAndAuditsBeforeResult(BankObservationOperation operation, string path)
        {
            using var fixture = new Fixture();
            fixture.Sink.OnWrite = (auditEvent, _) =>
            {
                Assert.Equal(auditEvent.Lifecycle == BankObservationLifecycle.Started ? 0 : 1, fixture.Handler.Requests.Count);
                return Task.CompletedTask;
            };
            var result = await fixture.Collector.CollectAsync(Request(operation));

            Assert.True(result.RetrievalSucceeded);
            Assert.False(result.Source.AuthenticityVerified);
            Assert.False(result.Source.SettlementVerified);
            Assert.Equal("BANKA", result.Source.BankCode);
            Assert.Equal(operation, result.Source.Operation);
            Assert.Equal(nameof(GenericHttpBankConnector), result.Source.Provider);
            Assert.Equal("GET", result.Source.Method);
            Assert.Equal("banka.invalid", Assert.Single(fixture.Handler.Requests).Host);
            Assert.Equal("/api/" + path + "/" + Uetr, fixture.Handler.Requests[0].AbsolutePath);
            Assert.Equal(new[] { BankObservationLifecycle.Started, BankObservationLifecycle.Retrieved },
                fixture.Sink.Events.Select(auditEvent => auditEvent.Lifecycle));
            Assert.All(fixture.Sink.Events, auditEvent =>
            {
                Assert.Equal(result.Context, auditEvent.Context);
                Assert.Equal("tenant-1", auditEvent.Context.TenantId);
                Assert.Equal("entity-1", auditEvent.Context.EntityId);
                Assert.Equal("correlation-1", auditEvent.Context.CorrelationId);
                Assert.Equal("causation-1", auditEvent.Context.CausationId);
                Assert.Equal(fixture.Clock.Now, auditEvent.TimestampUtc);
                Assert.Equal(nameof(BankObservationCollector), auditEvent.Source);
                Assert.StartsWith("bank.observation.", auditEvent.EventType);
            });
            Assert.Equal(fixture.Clock.Now, result.CollectedAtUtc);
            Assert.Equal(TimeSpan.Zero, result.Context.CollectionStartedAtUtc.Offset);
            Assert.Null(result.Facts.IdentifiersMatch);
            Assert.Null(result.Facts.ProviderReportedAmount);
            Assert.Null(result.Facts.ProviderReportedCurrency);
            Assert.Null(result.Facts.ProviderReportedTimestampUtc);
            Assert.Null(result.Facts.ProviderReportedCompletionTimestampUtc);
            Assert.Equal(operation == BankObservationOperation.Ack ? false : (bool?)null, result.Facts.ProviderReportedAckReceived);
            Assert.Equal(operation == BankObservationOperation.Nostro ? false : (bool?)null, result.Facts.ProviderReportedDebitConfirmed);
            Assert.Equal(operation == BankObservationOperation.Gpi ? BankObservedGpiStatus.RJCT : (BankObservedGpiStatus?)null,
                result.Facts.ProviderReportedGpiStatus);
            Assert.Equal(operation == BankObservationOperation.Gpi ? false : (bool?)null, result.Facts.ProviderReportedCorrespondentHold);
            Assert.Equal(operation == BankObservationOperation.Inbound ? false : (bool?)null, result.Facts.ProviderReportedInboundVisible);
            Assert.Equal(operation == BankObservationOperation.Inbound ? false : (bool?)null, result.Facts.ProviderReportedCreditPosted);
        }

        [Theory]
        [InlineData(BankObservationOperation.Nostro)]
        [InlineData(BankObservationOperation.Inbound)]
        public async Task AmountAndCurrency_AreExactQueryValuesNotFallbackEvidence(BankObservationOperation operation)
        {
            using var fixture = new Fixture();
            fixture.Handler.Json = Negative[..^1] + ",\"amount\":0,\"currency\":\"USD\"}";
            var result = await fixture.Collector.CollectAsync(Request(operation) with { Amount = 1234.56789m });
            Assert.Equal("?amount=1234.56789&currency=ZAR", Assert.Single(fixture.Handler.Requests).Query);
            Assert.Equal(0m, result.Facts.ProviderReportedAmount);
            Assert.Equal("USD", result.Facts.ProviderReportedCurrency);
            Assert.Null(result.Facts.IdentifiersMatch);
        }

        [Theory]
        [InlineData(BankObservationOperation.Nostro)]
        [InlineData(BankObservationOperation.Gpi)]
        [InlineData(BankObservationOperation.Inbound)]
        [InlineData(BankObservationOperation.Ack)]
        public async Task IdentifierComparison_IsTriStateAndNeverFinality(BankObservationOperation operation)
        {
            using var fixture = new Fixture();
            foreach (var observed in new string?[] { null, Uetr, Uetr.ToUpperInvariant(), OtherUetr })
            {
                fixture.Handler.Json = observed is null ? Negative : Negative[..^1] + ",\"uetr\":\"" + observed + "\"}";
                var result = await fixture.Collector.CollectAsync(Request(operation));
                Assert.Equal(observed is null ? (bool?)null : !string.Equals(observed, OtherUetr, StringComparison.Ordinal), result.Facts.IdentifiersMatch);
                Assert.False(result.Source.SettlementVerified);
                Assert.False(result.Source.AuthenticityVerified);
            }
        }

        public static IEnumerable<object[]> InvalidRequests()
        {
            yield return new object[] { null! };
            yield return new object[] { Request() with { TenantId = "" } };
            yield return new object[] { Request() with { EntityId = new string('e', 129) } };
            yield return new object[] { Request() with { CorrelationId = "bad\r\n" + Sensitive } };
            yield return new object[] { Request() with { CausationId = "https://caller.invalid/" } };
            yield return new object[] { Request() with { BankCode = new string('B', 33) } };
            yield return new object[] { Request() with { BankCode = "BANKA " } };
            yield return new object[] { Request() with { Uetr = Sensitive } };
            yield return new object[] { Request() with { Uetr = Guid.Empty.ToString("D") } };
            yield return new object[] { Request() with { Uetr = new string('u', 1000) } };
            yield return new object[] { Request() with { Amount = 0 } };
            yield return new object[] { Request() with { Amount = -1 } };
            yield return new object[] { Request() with { Currency = "zar" } };
            yield return new object[] { Request() with { Currency = "ZAR&secret=" + Sensitive } };
            yield return new object[] { Request() with { Operation = (BankObservationOperation)99 } };
        }

        [Theory]
        [MemberData(nameof(InvalidRequests))]
        public async Task InvalidInput_IsRejectedAndSanitizedWithoutHttp(BankObservationRequest request)
        {
            using var fixture = new Fixture();
            var error = await Assert.ThrowsAsync<BankObservationCollectionException>(() => fixture.Collector.CollectAsync(request));
            Assert.Equal(BankObservationFailure.InvalidRequest, error.Failure);
            Assert.Null(error.InnerException);
            Assert.Empty(fixture.Handler.Requests);
            Assert.Equal(BankObservationLifecycle.Rejected, Assert.Single(fixture.Sink.Events).Lifecycle);
            Assert.DoesNotContain(Sensitive, JsonSerializer.Serialize(fixture.Sink.Events));
            Assert.DoesNotContain(Sensitive, error.ToString());
        }

        [Theory]
        [InlineData("UNKNOWN")]
        [InlineData("banka")]
        public async Task UnknownOrNonExactBank_RefusesWithoutFallback(string bankCode)
        {
            using var fixture = new Fixture();
            var error = await Assert.ThrowsAsync<BankObservationCollectionException>(() =>
                fixture.Collector.CollectAsync(Request() with { BankCode = bankCode }));
            Assert.Equal(BankObservationFailure.UnknownBank, error.Failure);
            Assert.Empty(fixture.Handler.Requests);
            Assert.Equal(BankObservationLifecycle.Rejected, fixture.Sink.Events.Last().Lifecycle);
        }

        [Theory]
        [InlineData(BankObservationOperation.Ack, "not-json")]
        [InlineData(BankObservationOperation.Ack, "{\"ackReceived\":\"false\"}")]
        [InlineData(BankObservationOperation.Nostro, "{\"debitConfirmed\":true,\"amount\":-1}")]
        [InlineData(BankObservationOperation.Nostro, "{\"debitConfirmed\":true,\"currency\":\"usd\"}")]
        [InlineData(BankObservationOperation.Nostro, "{\"debitConfirmed\":true,\"uetr\":\"truncated\"}")]
        [InlineData(BankObservationOperation.Gpi, "{\"status\":\"0\",\"onHold\":false}")]
        [InlineData(BankObservationOperation.Gpi, "{\"status\":\"private-account-name-reference-token\",\"onHold\":false}")]
        [InlineData(BankObservationOperation.Gpi, "{\"status\":\"ACSP\",\"onHold\":false,\"legs\":[null]}")]
        [InlineData(BankObservationOperation.Inbound, "{\"visible\":false}")]
        [InlineData(BankObservationOperation.Inbound, "{\"visible\":true,\"credited\":true,\"creditedAt\":\"yesterday\"}")]
        public async Task MalformedRecords_RefuseWithFreshSanitizedException(BankObservationOperation operation, string json)
        {
            using var fixture = new Fixture();
            fixture.Handler.Json = json;
            var error = await Assert.ThrowsAsync<BankObservationCollectionException>(() => fixture.Collector.CollectAsync(Request(operation)));
            Assert.Equal(BankObservationFailure.InvalidRecord, error.Failure);
            Assert.Null(error.InnerException);
            Assert.DoesNotContain(Sensitive, error.ToString());
            Assert.DoesNotContain(Sensitive, JsonSerializer.Serialize(fixture.Sink.Events));
            Assert.Equal(BankObservationLifecycle.Rejected, fixture.Sink.Events.Last().Lifecycle);
        }

        [Theory]
        [InlineData(false)]
        [InlineData(true)]
        public async Task HttpAndTransportFailures_RefuseWithoutLeakingDetails(bool throwTransport)
        {
            using var fixture = new Fixture();
            fixture.Handler.StatusCode = HttpStatusCode.BadGateway;
            if (throwTransport)
                fixture.Handler.OnSend = _ => throw new HttpRequestException(Sensitive);
            var error = await Assert.ThrowsAsync<BankObservationCollectionException>(() => fixture.Collector.CollectAsync(Request()));
            Assert.Equal(BankObservationFailure.RetrievalFailed, error.Failure);
            Assert.Null(error.InnerException);
            Assert.DoesNotContain(Sensitive, error.ToString());
            Assert.Equal(BankObservationLifecycle.Rejected, fixture.Sink.Events.Last().Lifecycle);
        }

        [Theory]
        [InlineData(BankObservationOperation.Ack)]
        [InlineData(BankObservationOperation.Nostro)]
        [InlineData(BankObservationOperation.Gpi)]
        [InlineData(BankObservationOperation.Inbound)]
        public async Task OutputAndAudit_ExcludeRawIdentifiersAndFreeText(BankObservationOperation operation)
        {
            using var fixture = new Fixture();
            var fields = new Dictionary<string, object?>
            {
                ["ackReceived"] = true, ["debitConfirmed"] = true, ["status"] = "ACCC", ["onHold"] = false,
                ["visible"] = true, ["credited"] = true, ["uetr"] = Uetr,
                ["ackReference"] = Sensitive, ["ackType"] = Sensitive, ["ackStatus"] = Sensitive,
                ["nostroReference"] = Sensitive, ["mt900Reference"] = Sensitive, ["accountNumber"] = Sensitive,
                ["correspondentName"] = Sensitive, ["correspondentBic"] = Sensitive, ["holdReason"] = Sensitive,
                ["inboundRef"] = Sensitive, ["creditRef"] = Sensitive,
                ["beneficiaryName"] = Sensitive, ["statusCode"] = Sensitive,
                ["legs"] = new[] { new { bankName = Sensitive, reference = Sensitive } },
                ["extra"] = Sensitive
            };
            fixture.Handler.Json = JsonSerializer.Serialize(fields);
            var result = await fixture.Collector.CollectAsync(Request(operation));
            var serialized = JsonSerializer.Serialize(new { result, audit = fixture.Sink.Events });
            Assert.DoesNotContain(Sensitive, serialized);
            Assert.DoesNotContain(Uetr, serialized);
            Assert.DoesNotContain("RawPayload", serialized);
            Assert.DoesNotContain("ParsedFields", serialized);
            Assert.DoesNotContain("https://", serialized);
            Assert.DoesNotContain("Uetr", serialized);
            Assert.False(result.Source.SettlementVerified);
            Assert.Equal(nameof(BankObservationRequest), Request().ToString());
        }

        [Theory]
        [InlineData(BankObservationOperation.Ack)]
        [InlineData(BankObservationOperation.Nostro)]
        [InlineData(BankObservationOperation.Gpi)]
        [InlineData(BankObservationOperation.Inbound)]
        public async Task ProviderTimestamps_AreDistinctFromServerCollectionTime(BankObservationOperation operation)
        {
            using var fixture = new Fixture();
            var fields = JsonSerializer.Deserialize<Dictionary<string, object?>>(Negative)!;
            foreach (var field in new[] { "ackTimestamp", "debitTimestamp", "lastUpdate", "settledAt", "visibleAt", "creditedAt" })
                fields[field] = "2026-09-12T12:30:00.1234567+02:00";
            fixture.Handler.Json = JsonSerializer.Serialize(fields);
            var result = await fixture.Collector.CollectAsync(Request(operation));
            var expected = new DateTime(2026, 9, 12, 10, 30, 0, DateTimeKind.Utc).AddTicks(1234567);
            Assert.Equal(expected, result.Facts.ProviderReportedTimestampUtc);
            Assert.Equal(DateTimeKind.Utc, result.Facts.ProviderReportedTimestampUtc!.Value.Kind);
            Assert.Equal(operation is BankObservationOperation.Gpi or BankObservationOperation.Inbound ? expected : (DateTime?)null,
                result.Facts.ProviderReportedCompletionTimestampUtc);
            Assert.Equal(fixture.Clock.Now, result.CollectedAtUtc);
        }

        [Theory]
        [InlineData(BankObservationLifecycle.Started)]
        [InlineData(BankObservationLifecycle.Retrieved)]
        public async Task CancellationDuringAudit_NeverReturnsResult(BankObservationLifecycle cancelAt)
        {
            using var fixture = new Fixture();
            using var caller = new CancellationTokenSource();
            fixture.Sink.OnWrite = (auditEvent, token) =>
            {
                if (auditEvent.Lifecycle == cancelAt) caller.Cancel();
                if (auditEvent.Lifecycle == BankObservationLifecycle.Cancelled)
                    Assert.False(token.IsCancellationRequested);
                return Task.CompletedTask;
            };
            await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Collector.CollectAsync(Request(), caller.Token));
            Assert.Equal(cancelAt == BankObservationLifecycle.Started ? 0 : 1, fixture.Handler.Requests.Count);
            Assert.Equal(BankObservationLifecycle.Cancelled, fixture.Sink.Events.Last().Lifecycle);
        }

        [Theory]
        [InlineData(false)]
        [InlineData(true)]
        public async Task Cancellation_UsesIndependentTerminalAuditToken(bool beforeStart)
        {
            using var fixture = new Fixture();
            using var caller = new CancellationTokenSource();
            fixture.Sink.OnWrite = (auditEvent, token) =>
            {
                if (auditEvent.Lifecycle == BankObservationLifecycle.Cancelled)
                {
                    Assert.True(caller.IsCancellationRequested);
                    Assert.False(token.IsCancellationRequested);
                    Assert.True(token.CanBeCanceled);
                    Assert.NotEqual(caller.Token, token);
                }
                return Task.CompletedTask;
            };
            if (beforeStart) caller.Cancel();
            else fixture.Handler.OnSend = _ =>
            {
                caller.Cancel();
                throw new OperationCanceledException(Sensitive, caller.Token);
            };
            var error = await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Collector.CollectAsync(Request(), caller.Token));
            Assert.Equal(caller.Token, error.CancellationToken);
            Assert.Null(error.InnerException);
            Assert.DoesNotContain(Sensitive, error.ToString());
            Assert.Equal(BankObservationLifecycle.Cancelled, fixture.Sink.Events.Last().Lifecycle);
            Assert.Equal(beforeStart ? 0 : 1, fixture.Handler.Requests.Count);
        }

        [Theory]
        [InlineData(BankObservationLifecycle.Started)]
        [InlineData(BankObservationLifecycle.Retrieved)]
        [InlineData(BankObservationLifecycle.Rejected)]
        [InlineData(BankObservationLifecycle.Cancelled)]
        public async Task SinkFailure_AlwaysRefusesIncludingCancellation(BankObservationLifecycle failingLifecycle)
        {
            using var fixture = new Fixture();
            using var caller = new CancellationTokenSource();
            fixture.Sink.OnWrite = (auditEvent, _) => auditEvent.Lifecycle == failingLifecycle
                ? throw new InvalidOperationException(Sensitive) : Task.CompletedTask;
            if (failingLifecycle == BankObservationLifecycle.Cancelled) caller.Cancel();
            var request = failingLifecycle == BankObservationLifecycle.Rejected ? Request() with { BankCode = "UNKNOWN" } : Request();
            var error = await Assert.ThrowsAsync<BankObservationCollectionException>(() => fixture.Collector.CollectAsync(request, caller.Token));
            Assert.Equal(BankObservationFailure.AuditUnavailable, error.Failure);
            Assert.Null(error.InnerException);
            Assert.DoesNotContain(Sensitive, error.ToString());
            if (failingLifecycle == BankObservationLifecycle.Started) Assert.Empty(fixture.Handler.Requests);
        }

        [Fact]
        public async Task Result_WaitsForTerminalAuditAcknowledgement()
        {
            using var fixture = new Fixture();
            var completion = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            var entered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            fixture.Sink.OnWrite = (auditEvent, _) =>
            {
                if (auditEvent.Lifecycle != BankObservationLifecycle.Retrieved) return Task.CompletedTask;
                entered.SetResult();
                return completion.Task;
            };
            var collection = fixture.Collector.CollectAsync(Request());
            await entered.Task.WaitAsync(TimeSpan.FromSeconds(2));
            Assert.False(collection.IsCompleted);
            completion.SetResult();
            Assert.True((await collection).RetrievalSucceeded);
        }

        [Fact]
        public async Task UncooperativeTerminalSink_IsBoundedToFiveSeconds()
        {
            using var fixture = new Fixture();
            using var caller = new CancellationTokenSource();
            caller.Cancel();
            var entered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            var pending = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            CancellationToken terminalToken = default;
            fixture.Sink.OnWrite = (_, token) =>
            {
                terminalToken = token;
                entered.SetResult();
                return pending.Task;
            };
            var collection = fixture.Collector.CollectAsync(Request(), caller.Token);
            await entered.Task.WaitAsync(TimeSpan.FromSeconds(2));
            Assert.False(terminalToken.IsCancellationRequested);
            Assert.Equal(TimeSpan.FromSeconds(5), Assert.Single(fixture.Clock.ActiveTimers).DueTime);
            fixture.Clock.FireTimers();
            var error = await Assert.ThrowsAsync<BankObservationCollectionException>(() => collection.WaitAsync(TimeSpan.FromSeconds(2)));
            Assert.Equal(BankObservationFailure.AuditUnavailable, error.Failure);
            Assert.True(terminalToken.IsCancellationRequested);
            pending.SetResult();
        }

        [Fact]
        public async Task ThrowingLogger_CannotSuppressAuditOrExposeException()
        {
            using var fixture = new Fixture();
            var collector = new BankObservationCollector(fixture.Registry, fixture.Sink, fixture.Clock, new ThrowingLogger());
            var loggingError = await Assert.ThrowsAsync<BankObservationCollectionException>(() => collector.CollectAsync(Request()));
            Assert.Equal(BankObservationFailure.AuditUnavailable, loggingError.Failure);
            Assert.DoesNotContain(Sensitive, loggingError.ToString());
            Assert.All(fixture.Sink.Events, auditEvent => Assert.True(auditEvent.LoggingFailed));
            Assert.Equal(BankObservationLifecycle.Rejected, Assert.Single(fixture.Sink.Events).Lifecycle);
            fixture.Sink.OnWrite = (_, _) => throw new InvalidOperationException(Sensitive);
            var error = await Assert.ThrowsAsync<BankObservationCollectionException>(() => collector.CollectAsync(Request()));
            Assert.Equal(BankObservationFailure.AuditUnavailable, error.Failure);
            Assert.DoesNotContain(Sensitive, error.ToString());
        }

        private static BankObservationRequest Request(BankObservationOperation operation = BankObservationOperation.Ack) =>
            new("tenant-1", "entity-1", "correlation-1", "causation-1", "BANKA", Uetr, 1m, "ZAR", operation);

        private sealed class Fixture : IDisposable
        {
            private readonly ServiceProvider _provider;
            private readonly IServiceScope _scope;
            public RecordingHandler Handler { get; } = new();
            public RecordingSink Sink { get; } = new();
            public ManualClock Clock { get; } = new();
            public BankConnectorRegistry Registry { get; }
            public BankObservationCollector Collector { get; }

            public Fixture()
            {
                var bank = new Dictionary<string, string?>
                {
                    ["ConnectorName"] = Sensitive, ["BankCode"] = "BANKA", ["AuthType"] = "None",
                    ["BaseUrl"] = "https://banka.invalid/api/", ["RetryCount"] = "0",
                    ["MessageAckEndpoint:Path"] = "ack/{uetr}",
                    ["NostroEndpoint:Path"] = "nostro/{uetr}?amount={amount}&currency={currency}",
                    ["GpiEndpoint:Path"] = "gpi/{uetr}",
                    ["InboundVisibilityEndpoint:Path"] = "inbound/{uetr}?amount={amount}&currency={currency}"
                };
                var configuration = new ConfigurationBuilder().AddInMemoryCollection(bank.ToDictionary(
                    entry => "KoreReconcile:Connectors:Banks:0:" + entry.Key, entry => entry.Value)).Build();
                var services = new ServiceCollection().AddKoreReconcileConnectors(configuration);
                services.AddHttpClient("BankConnector_BANKA").ConfigurePrimaryHttpMessageHandler(() => Handler);
                _provider = services.BuildServiceProvider(new ServiceProviderOptions { ValidateScopes = true, ValidateOnBuild = true });
                _scope = _provider.CreateScope();
                Registry = _scope.ServiceProvider.GetRequiredService<BankConnectorRegistry>();
                Collector = new BankObservationCollector(Registry, Sink, Clock);
            }

            public void Dispose()
            {
                _scope.Dispose();
                _provider.Dispose();
                Handler.Dispose();
            }
        }

        private sealed class RecordingHandler : HttpMessageHandler
        {
            public List<Uri> Requests { get; } = new();
            public string Json { get; set; } = Negative;
            public HttpStatusCode StatusCode { get; set; } = HttpStatusCode.OK;
            public Action<CancellationToken>? OnSend { get; set; }

            protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
            {
                Assert.Equal(HttpMethod.Get, request.Method);
                Assert.Null(request.Content);
                Requests.Add(request.RequestUri!);
                OnSend?.Invoke(cancellationToken);
                return Task.FromResult(new HttpResponseMessage(StatusCode)
                {
                    RequestMessage = request, Content = new StringContent(Json)
                });
            }
        }

        private sealed class RecordingSink : IBankObservationAuditSink
        {
            public List<BankObservationAuditEvent> Events { get; } = new();
            public Func<BankObservationAuditEvent, CancellationToken, Task>? OnWrite { get; set; }

            public Task WriteAsync(BankObservationAuditEvent auditEvent, CancellationToken cancellationToken)
            {
                Events.Add(auditEvent);
                return OnWrite?.Invoke(auditEvent, cancellationToken) ?? Task.CompletedTask;
            }
        }

        private sealed class ThrowingLogger : ILogger<BankObservationCollector>
        {
            public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
            public bool IsEnabled(LogLevel logLevel) => true;
            public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception,
                Func<TState, Exception?, string> formatter) => throw new InvalidOperationException(Sensitive);
        }

        private sealed class ManualClock : TimeProvider
        {
            private readonly List<ManualTimer> _timers = new();
            public DateTimeOffset Now { get; } = new(2026, 9, 13, 10, 0, 0, TimeSpan.Zero);
            public IEnumerable<ManualTimer> ActiveTimers => _timers.Where(timer => !timer.Disposed);
            public override DateTimeOffset GetUtcNow() => Now;

            public override ITimer CreateTimer(TimerCallback callback, object? state, TimeSpan dueTime, TimeSpan period)
            {
                var timer = new ManualTimer(callback, state, dueTime);
                _timers.Add(timer);
                return timer;
            }

            public void FireTimers()
            {
                foreach (var timer in ActiveTimers.ToArray()) timer.Fire();
            }

            public sealed class ManualTimer(TimerCallback callback, object? state, TimeSpan dueTime) : ITimer
            {
                public TimeSpan DueTime { get; private set; } = dueTime;
                public bool Disposed { get; private set; }
                public bool Change(TimeSpan newDueTime, TimeSpan period)
                {
                    DueTime = newDueTime;
                    return !Disposed;
                }
                public void Fire() => callback(state);
                public void Dispose() => Disposed = true;
                public ValueTask DisposeAsync()
                {
                    Dispose();
                    return ValueTask.CompletedTask;
                }
            }
        }
    }
}