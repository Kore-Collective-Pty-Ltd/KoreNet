using System;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Reflection;
using System.Security.Claims;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Controllers;
using KoreReconcile.Services;
using KoreReconcile.Services.Connectors;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ModelBinding;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class BankObservationControllerTests
{
    private const string Uetr = "6f2d41d2-4abc-4aa6-9241-1cc82a3a76ef";
    private const string Sensitive = "private-account-name-reference-token";
    private static BankObservationInput Input() => new("entity-1", "BANKA", Uetr, 1.12345m, "ZAR");

    [Fact]
    public void Routes_AreExactlyFourFixedProtectedPosts()
    {
        var controller = typeof(BankObservationController);
        Assert.NotNull(controller.GetCustomAttribute<ApiControllerAttribute>());
        Assert.Equal("ZeroTrust", Assert.Single(controller.GetCustomAttributes<AuthorizeAttribute>()).Policy);
        Assert.Equal("api/bank-observations", Assert.Single(controller.GetCustomAttributes<RouteAttribute>()).Template);
        var limit = Assert.Single(controller.CustomAttributes, attribute => attribute.AttributeType == typeof(RequestSizeLimitAttribute));
        Assert.Equal(16384L, Assert.Single(limit.ConstructorArguments).Value);
        Assert.Empty(controller.GetCustomAttributes<AllowAnonymousAttribute>());
        var actions = controller.GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly);
        Assert.Equal(new[] { "ack", "gpi", "inbound", "nostro" }, actions.Select(action =>
            Assert.Single(action.GetCustomAttributes<HttpPostAttribute>()).Template).OrderBy(template => template));
        Assert.All(actions, action =>
        {
            Assert.Empty(action.GetCustomAttributes<AllowAnonymousAttribute>());
            Assert.Equal(new[] { typeof(BankObservationInput), typeof(CancellationToken) },
                action.GetParameters().Select(parameter => parameter.ParameterType));
            Assert.Equal(EmptyBodyBehavior.Allow,
                action.GetParameters()[0].GetCustomAttribute<FromBodyAttribute>()!.EmptyBodyBehavior);
        });
    }

    [Fact]
    public void Input_HasNoCallerTenantTraceOperationModeUrlOrCredentials()
    {
        Assert.Equal(new[] { "Amount", "BankCode", "Currency", "EntityId", "Uetr" },
            typeof(BankObservationInput).GetProperties().Select(property => property.Name).OrderBy(name => name));
        Assert.Equal(nameof(BankObservationInput), (Input() with { Uetr = Sensitive }).ToString());
    }

    [Theory]
    [InlineData("absent")]
    [InlineData("duplicate")]
    [InlineData("multiple")]
    [InlineData("unauthenticated")]
    [InlineData("unsafe")]
    public async Task Tenant_MustBeExactlyOneSafeAuthenticatedClaim(string mode)
    {
        using var fixture = new Fixture();
        var claims = mode switch
        {
            "absent" => Array.Empty<Claim>(),
            "duplicate" => new[] { new Claim("tenant", "tenant-1"), new Claim("tenant", "tenant-1") },
            "multiple" => new[] { new Claim("tenant", "tenant-1"), new Claim("tenant", "tenant-2") },
            "unsafe" => new[] { new Claim("tenant", "https://" + Sensitive) },
            _ => new[] { new Claim("tenant", "tenant-1") }
        };
        fixture.Controller.HttpContext.User = new ClaimsPrincipal(new ClaimsIdentity(claims,
            mode == "unauthenticated" ? null : "test"));
        Assert.IsType<ForbidResult>(await fixture.Controller.Ack(Input(), default));
        Assert.Empty(fixture.Entitlements.Requests);
        Assert.Empty(fixture.Handler.Requests);
        Assert.Null(Assert.Single(fixture.Sink.Events).Context.TenantId);
        AssertRejected(fixture, BankObservationOperation.Ack);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("entity")]
    [InlineData("bank")]
    [InlineData("operation")]
    public async Task EntitlementDenial_PrecedesCollectorAndHttp(string dimension)
    {
        using var fixture = new Fixture();
        fixture.Entitlements.Decide = request => dimension switch
        {
            "tenant" => request.TenantId == "other-tenant",
            "entity" => request.EntityId == "other-entity",
            "bank" => request.BankCode == "OTHERBANK",
            _ => request.Operation == BankObservationOperation.Inbound
        };
        Assert.IsType<ForbidResult>(await fixture.Controller.Ack(Input() with
        {
            EntityId = Sensitive, BankCode = Sensitive
        }, default));
        Assert.Single(fixture.Entitlements.Requests);
        Assert.Empty(fixture.Handler.Requests);
        AssertRejected(fixture, BankObservationOperation.Ack);
        Assert.Equal("tenant-1", fixture.Sink.Events[0].Context.TenantId);
    }

    [Theory]
    [InlineData(BankObservationOperation.Ack, "ack")]
    [InlineData(BankObservationOperation.Nostro, "nostro")]
    [InlineData(BankObservationOperation.Gpi, "gpi")]
    [InlineData(BankObservationOperation.Inbound, "inbound")]
    public async Task AllowedRequest_PerformsActualReadWithServerTrace(BankObservationOperation operation, string path)
    {
        using var fixture = new Fixture();
        fixture.Controller.HttpContext.User.AddIdentity(new ClaimsIdentity(new[] { new Claim("tenant", "untrusted") }));
        fixture.Controller.Request.Headers["X-Correlation-ID"] = Sensitive;
        fixture.Controller.Request.Headers["X-Causation-ID"] = Sensitive;
        fixture.Controller.HttpContext.TraceIdentifier = Sensitive;
        fixture.Entitlements.Decide = _ =>
        {
            Assert.Empty(fixture.Sink.Events);
            Assert.Empty(fixture.Handler.Requests);
            return true;
        };
        var result = Assert.IsType<OkObjectResult>(await fixture.Invoke(operation, Input()));
        var summary = Assert.IsType<BankObservationSummary>(result.Value);
        var request = Assert.Single(fixture.Entitlements.Requests);
        Assert.Equal("tenant-1", request.TenantId);
        Assert.Equal(operation, request.Operation);
        Assert.Equal(Input().Amount, request.Amount);
        Assert.Equal(Input().Currency, request.Currency);
        Assert.Equal(request.CorrelationId, fixture.Controller.Response.Headers["X-Correlation-ID"].ToString());
        Assert.True(Guid.TryParseExact(request.CorrelationId, "D", out var correlation));
        Assert.True(Guid.TryParseExact(request.CausationId, "D", out var causation));
        Assert.NotEqual(Guid.Empty, correlation);
        Assert.NotEqual(Guid.Empty, causation);
        Assert.NotEqual(correlation, causation);
        var uri = Assert.Single(fixture.Handler.Requests);
        Assert.Equal("banka.invalid", uri.Host);
        Assert.Equal("/api/" + path + "/" + Uetr, uri.AbsolutePath);
        if (operation is BankObservationOperation.Nostro or BankObservationOperation.Inbound)
            Assert.Equal("?amount=1.12345&currency=ZAR", uri.Query);
        Assert.True(summary.RetrievalSucceeded);
        Assert.False(summary.Source.AuthenticityVerified);
        Assert.False(summary.Source.SettlementVerified);
        Assert.Equal(new[] { BankObservationLifecycle.Started, BankObservationLifecycle.Retrieved },
            fixture.Sink.Events.Select(auditEvent => auditEvent.Lifecycle));
        Assert.All(fixture.Sink.Events, auditEvent => Assert.Equal(summary.Context, auditEvent.Context));
        Assert.DoesNotContain(Sensitive, JsonSerializer.Serialize(summary));
    }

    [Theory]
    [InlineData("invalid", 400, BankObservationFailure.InvalidRequest)]
    [InlineData("missing", 503, BankObservationFailure.UnknownBank)]
    [InlineData("record", 502, BankObservationFailure.InvalidRecord)]
    [InlineData("http", 502, BankObservationFailure.RetrievalFailed)]
    [InlineData("transport", 502, BankObservationFailure.RetrievalFailed)]
    [InlineData("provider-cancel", 502, BankObservationFailure.RetrievalFailed)]
    public async Task CollectionFailures_MapWithoutSuccessOrSecret(string mode, int status, BankObservationFailure failure)
    {
        using var fixture = new Fixture();
        var input = mode switch
        {
            "invalid" => Input() with { Amount = 0 },
            "missing" => Input() with { BankCode = "UNKNOWN" },
            _ => Input()
        };
        if (mode == "record") fixture.Handler.Json = Sensitive;
        if (mode == "http") fixture.Handler.StatusCode = HttpStatusCode.BadGateway;
        if (mode == "transport") fixture.Handler.OnSend = _ => throw new HttpRequestException(Sensitive);
        if (mode == "provider-cancel") fixture.Handler.OnSend = _ => throw new OperationCanceledException(Sensitive);
        AssertProblem(await fixture.Controller.Ack(input, default), status);
        Assert.Equal(failure, fixture.Sink.Events.Last().Failure);
        Assert.DoesNotContain(fixture.Sink.Events, auditEvent => auditEvent.Lifecycle == BankObservationLifecycle.Retrieved);
        if (mode is "invalid" or "missing") Assert.Empty(fixture.Handler.Requests);
    }

    [Theory]
    [InlineData("denial")]
    [InlineData("null")]
    [InlineData("started")]
    [InlineData("retrieved")]
    [InlineData("entitlements")]
    public async Task AuditFailure_Returns503NeverForbidOrSuccess(string phase)
    {
        using var fixture = new Fixture();
        if (phase == "denial") fixture.Entitlements.Decide = _ => false;
        if (phase == "entitlements") fixture.Entitlements.Decide = _ => throw new InvalidOperationException(Sensitive);
        fixture.Sink.OnWrite = (auditEvent, _) =>
            phase != "retrieved" || auditEvent.Lifecycle == BankObservationLifecycle.Retrieved
                ? throw new InvalidOperationException(Sensitive) : Task.CompletedTask;
        AssertProblem(await fixture.Controller.Ack(phase == "null" ? null : Input(), default), 503);
        Assert.NotEmpty(fixture.Sink.Events);
        if (phase != "retrieved") Assert.Empty(fixture.Handler.Requests);
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task CallerCancellation_PropagatesFreshExceptionWithCallerToken(bool beforeStart)
    {
        using var fixture = new Fixture();
        using var caller = new CancellationTokenSource();
        var original = new OperationCanceledException(Sensitive, caller.Token);
        if (beforeStart) caller.Cancel();
        else fixture.Handler.OnSend = _ =>
        {
            caller.Cancel();
            throw original;
        };
        var error = await Assert.ThrowsAsync<OperationCanceledException>(() => fixture.Controller.Ack(Input(), caller.Token));
        Assert.NotSame(original, error);
        Assert.Equal(caller.Token, error.CancellationToken);
        Assert.Null(error.InnerException);
        Assert.DoesNotContain(Sensitive, error.ToString());
        Assert.Equal(BankObservationLifecycle.Cancelled, fixture.Sink.Events.Last().Lifecycle);
        Assert.DoesNotContain(fixture.Sink.Events, auditEvent => auditEvent.Lifecycle == BankObservationLifecycle.Retrieved);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task DenialAudit_IsIndependentBoundedAndAwaited(bool uncooperative)
    {
        using var fixture = new Fixture();
        using var caller = new CancellationTokenSource();
        caller.Cancel();
        fixture.Entitlements.Decide = _ => false;
        var pending = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        CancellationToken auditToken = default;
        fixture.Sink.OnWrite = (_, token) =>
        {
            auditToken = token;
            Assert.True(token.CanBeCanceled);
            Assert.False(token.IsCancellationRequested);
            Assert.NotEqual(caller.Token, token);
            return pending.Task;
        };
        var result = fixture.Controller.Ack(Input(), caller.Token);
        Assert.False(result.IsCompleted);
        try
        {
            if (uncooperative)
            {
                AssertProblem(await result.WaitAsync(TimeSpan.FromSeconds(8)), 503);
                Assert.True(auditToken.IsCancellationRequested);
            }
            else
            {
                pending.SetResult(true);
                Assert.IsType<ForbidResult>(await result);
            }
            AssertRejected(fixture, BankObservationOperation.Ack);
            Assert.Empty(fixture.Handler.Requests);
        }
        finally
        {
            pending.TrySetResult(true);
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task NullBodyAndProviderFreeText_AreAuditedAndRedacted(bool nullBody)
    {
        using var fixture = new Fixture();
        fixture.Controller.HttpContext.TraceIdentifier = Sensitive;
        fixture.Handler.Json = "{\"ackReceived\":true,\"ackReference\":\"" + Sensitive + "\",\"uetr\":\"" + Uetr + "\"}";
        var result = await fixture.Controller.Ack(nullBody ? null : Input(), default);
        if (nullBody)
        {
            AssertProblem(result, 400);
            AssertRejected(fixture, BankObservationOperation.Ack);
            Assert.Empty(fixture.Entitlements.Requests);
            Assert.Empty(fixture.Handler.Requests);
        }
        else Assert.IsType<OkObjectResult>(result);
        var serialized = JsonSerializer.Serialize(new { value = Assert.IsAssignableFrom<ObjectResult>(result).Value, audit = fixture.Sink.Events });
        Assert.DoesNotContain(Sensitive, serialized);
        Assert.DoesNotContain(Uetr, serialized);
        Assert.DoesNotContain("https://", serialized);
    }

    private static void AssertProblem(IActionResult result, int status)
    {
        var response = Assert.IsType<ObjectResult>(result);
        Assert.Equal(status, response.StatusCode);
        var problem = Assert.IsType<ProblemDetails>(response.Value);
        Assert.Equal(status, problem.Status);
        Assert.Null(problem.Detail);
        Assert.Null(problem.Instance);
        Assert.True(Guid.TryParse(Assert.IsType<string>(problem.Extensions["correlationId"]), out _));
        Assert.DoesNotContain(Sensitive, JsonSerializer.Serialize(problem));
    }

    private static void AssertRejected(Fixture fixture, BankObservationOperation operation)
    {
        var auditEvent = Assert.Single(fixture.Sink.Events);
        Assert.Equal(BankObservationLifecycle.Rejected, auditEvent.Lifecycle);
        Assert.Equal(BankObservationFailure.InvalidRequest, auditEvent.Failure);
        Assert.Null(auditEvent.Context.EntityId);
        Assert.Null(auditEvent.Context.BankCode);
        Assert.Equal(operation, auditEvent.Context.Operation);
        Assert.Equal(fixture.Controller.Response.Headers["X-Correlation-ID"].ToString(), auditEvent.Context.CorrelationId);
        Assert.True(Guid.TryParseExact(auditEvent.Context.CorrelationId, "D", out _));
        Assert.True(Guid.TryParseExact(auditEvent.Context.CausationId, "D", out _));
        Assert.DoesNotContain(Sensitive, JsonSerializer.Serialize(auditEvent));
    }

    private sealed class Fixture : IDisposable
    {
        private readonly ServiceProvider _provider;
        private readonly IServiceScope _scope;
        public RecordingHandler Handler { get; } = new();
        public RecordingSink Sink { get; } = new();
        public Entitlements Entitlements { get; } = new();
        public BankObservationController Controller { get; }

        public Fixture()
        {
            var bank = new Dictionary<string, string?>
            {
                ["ConnectorName"] = "TestBank", ["BankCode"] = "BANKA", ["AuthType"] = "None",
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
            var collector = new BankObservationCollector(_scope.ServiceProvider.GetRequiredService<BankConnectorRegistry>(), Sink);
            Controller = new BankObservationController(collector, Entitlements, Sink)
            {
                ControllerContext = new ControllerContext
                {
                    HttpContext = new DefaultHttpContext
                    {
                        User = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim("tenant", "tenant-1") }, "test"))
                    }
                }
            };
        }

        public Task<IActionResult> Invoke(BankObservationOperation operation, BankObservationInput input) => operation switch
        {
            BankObservationOperation.Ack => Controller.Ack(input, default),
            BankObservationOperation.Nostro => Controller.Nostro(input, default),
            BankObservationOperation.Gpi => Controller.Gpi(input, default),
            BankObservationOperation.Inbound => Controller.Inbound(input, default),
            _ => throw new ArgumentOutOfRangeException(nameof(operation))
        };

        public void Dispose()
        {
            _scope.Dispose();
            _provider.Dispose();
            Handler.Dispose();
        }
    }

    private sealed class Entitlements : IBankObservationEntitlements
    {
        public List<BankObservationRequest> Requests { get; } = new();
        public Func<BankObservationRequest, bool> Decide { get; set; } = _ => true;
        public bool Allows(BankObservationRequest request)
        {
            Requests.Add(request);
            return Decide(request);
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

    private sealed class RecordingHandler : HttpMessageHandler
    {
        public List<Uri> Requests { get; } = new();
        public string Json { get; set; } = "{\"ackReceived\":false,\"debitConfirmed\":false,\"status\":\"RJCT\",\"onHold\":false,\"visible\":false,\"credited\":false}";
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
}