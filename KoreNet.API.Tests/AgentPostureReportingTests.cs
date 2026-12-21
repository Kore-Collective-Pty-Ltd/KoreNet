using System.Net.Http;
using System.Reflection;
using System.Security.Claims;
using System.Text.Json;
using Common.Fabric.Security;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.API.Services.Fleet;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class AgentPostureReportingTests
{
    private static JsonElement JwtBody(params ClaimsIdentity[] identities)
    {
        var controller = Controller(Mock.Of<ILickSigner>());
        controller.HttpContext.User = new ClaimsPrincipal(identities);
        var result = Assert.IsType<OkObjectResult>(controller.GetJwtSuperadminAccess());
        return JsonSerializer.SerializeToElement(result.Value);
    }

    private static string[] Scopes(JsonElement body) => body.GetProperty("scopes")
        .EnumerateArray().Select(scope => scope.GetString()!).ToArray();

    [Theory]
    [InlineData("superadmin", true)]
    [InlineData("not-superadmin", false)]
    [InlineData("superadministrator", false)]
    [InlineData("reader superadmin", false)]
    [InlineData("reader,superadmin", false)]
    [InlineData(" superadmin ", false)]
    public void P01_Role_value_requires_exact_match(string role, bool expected)
    {
        var body = JwtBody(new ClaimsIdentity(new[] { new Claim("role", role) }, "Bearer"));
        Assert.Equal(expected, body.GetProperty("superadminClaim").GetBoolean());
        Assert.Equal(expected ? "superadmin-claim-present" : "superadmin-claim-absent",
            body.GetProperty("posture").GetString());
        Assert.False(body.GetProperty("authorizationEvaluated").GetBoolean());
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void P02_Only_authenticated_identities_contribute_claims(bool anonymousFirst)
    {
        var anonymous = new ClaimsIdentity(new[]
        {
            new Claim(ClaimTypes.Role, "superadmin"),
            new Claim("scp", "settlement.write vault.write admin.full"),
            new Claim("email", "unverified@example.invalid"),
            new Claim(ClaimTypes.Name, "unverified-name"),
        });
        var authenticated = new ClaimsIdentity(new[]
        {
            new Claim("role", "reader"),
            new Claim("scope", "settlement.read"),
            new Claim(ClaimTypes.Name, "verified-name"),
        }, "Bearer");
        var body = JwtBody(anonymousFirst ? new[] { anonymous, authenticated } : new[] { authenticated, anonymous });
        Assert.True(body.GetProperty("principalAuthenticated").GetBoolean());
        Assert.False(body.GetProperty("superadminClaim").GetBoolean());
        Assert.Equal("verified-name", body.GetProperty("principal").GetString());
        Assert.Equal(new[] { "settlement.read" }, Scopes(body));
    }

    [Theory]
    [InlineData("purpose")]
    [InlineData("scp")]
    [InlineData("scope")]
    public void P03_Purpose_or_scope_is_not_a_role_even_when_mapped_as_role(string claimType)
    {
        var identity = new ClaimsIdentity(new[] { new Claim(claimType, "superadmin") },
            "Bearer", ClaimTypes.Name, claimType);
        Assert.True(new ClaimsPrincipal(identity).IsInRole("superadmin"));
        var body = JwtBody(identity);
        Assert.False(body.GetProperty("superadminClaim").GetBoolean());
        Assert.Equal("superadmin-claim-absent", body.GetProperty("posture").GetString());
    }

    [Theory]
    [InlineData(false, false)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(true, true)]
    public void Multiple_authenticated_identities_do_not_attribute_merged_claims_to_one_principal(
        bool reverseOrder, bool sameName)
    {
        var reader = new ClaimsIdentity(new[]
        {
            new Claim("email", "reader@example.invalid"),
            new Claim("role", "reader"),
            new Claim("scp", "custom.read"),
        }, "Bearer");
        var administrator = new ClaimsIdentity(new[]
        {
            new Claim("email", sameName ? "reader@example.invalid" : "admin@example.invalid"),
            new Claim("role", "superadmin"),
            new Claim("scope", "custom.write"),
        }, "AgentApiKey");
        var body = JwtBody(reverseOrder ? new[] { administrator, reader } : new[] { reader, administrator });

        Assert.Equal(JsonValueKind.Null, body.GetProperty("principal").ValueKind);
        Assert.True(body.GetProperty("principalAmbiguous").GetBoolean());
        Assert.True(body.GetProperty("principalAuthenticated").GetBoolean());
        Assert.True(body.GetProperty("superadminClaim").GetBoolean());
        Assert.Equal(new[] { "custom.read", "custom.write" }, Scopes(body));
        Assert.Equal("authenticated-principal", body.GetProperty("claimsSource").GetString());
        Assert.False(body.GetProperty("authorizationEvaluated").GetBoolean());
        Assert.False(JwtBody(reader).GetProperty("principalAmbiguous").GetBoolean());
        Assert.False(JwtBody().GetProperty("principalAmbiguous").GetBoolean());
    }

    [Theory]
    [InlineData("scp")]
    [InlineData("scope")]
    [InlineData("http://schemas.microsoft.com/identity/claims/scope")]
    public void P04_Scopes_are_observed_claims_not_fixed_grants(string claimType)
    {
        var body = JwtBody(new ClaimsIdentity(new[]
        {
            new Claim("roles", "superadmin"),
            new Claim(claimType, "custom.read"),
            new Claim("email", "operator@example.invalid"),
        }, "Bearer"));
        Assert.Equal(new[] { "custom.read" }, Scopes(body));
        Assert.Equal("operator@example.invalid", body.GetProperty("principal").GetString());
        Assert.Equal("authenticated-principal", body.GetProperty("claimsSource").GetString());
        Assert.False(body.GetProperty("authorizationEvaluated").GetBoolean());
    }

    [Fact]
    public void P05_Multi_value_scopes_are_space_delimited_combined_and_deduplicated()
    {
        var body = JwtBody(new ClaimsIdentity(new[]
        {
            new Claim("scp", "  settlement.read   vault.read "),
            new Claim("scp", "settlement.read"),
            new Claim("scope", "custom.read vault.read"),
            new Claim("http://schemas.microsoft.com/identity/claims/scope", "mapped.read"),
            new Claim("scope", ""),
            new Claim("scope", "   "),
        }, "Bearer"));
        Assert.Equal(new[] { "custom.read", "mapped.read", "settlement.read", "vault.read" }, Scopes(body));
    }

    [Theory]
    [InlineData("role")]
    [InlineData("roles")]
    [InlineData(ClaimTypes.Role)]
    public void P06_Known_role_aliases_accept_repeated_exact_role_claims(string claimType)
    {
        var body = JwtBody(new ClaimsIdentity(new[]
        {
            new Claim(claimType, "reader"),
            new Claim(claimType, "superadmin"),
        }, "Bearer"));
        Assert.True(body.GetProperty("superadminClaim").GetBoolean());
        Assert.Empty(Scopes(body));
    }

    [Theory]
    [InlineData("role", "SuperAdmin")]
    [InlineData("roles", "SUPERADMIN")]
    [InlineData("Role", "superadmin")]
    [InlineData("ROLES", "superadmin")]
    public void P07_Role_case_is_ordinal_and_scope_case_is_preserved(string claimType, string role)
    {
        var body = JwtBody(new ClaimsIdentity(new[]
        {
            new Claim(claimType, role),
            new Claim("scp", "Read read Read"),
            new Claim("SCP", "admin.full"),
            new Claim("Scope", "vault.write"),
        }, "Bearer"));
        Assert.False(body.GetProperty("superadminClaim").GetBoolean());
        Assert.Equal(new[] { "Read", "read" }, Scopes(body));
    }

    [Theory]
    [InlineData(null, "unauthenticated")]
    [InlineData("Bearer", "superadmin-claim-absent")]
    public void P08_Absent_claims_do_not_invent_identity_roles_or_scopes(string? authenticationType, string posture)
    {
        var body = JwtBody(new ClaimsIdentity(Array.Empty<Claim>(), authenticationType));
        Assert.Equal(authenticationType is not null, body.GetProperty("principalAuthenticated").GetBoolean());
        Assert.False(body.GetProperty("superadminClaim").GetBoolean());
        Assert.Equal(JsonValueKind.Null, body.GetProperty("principal").ValueKind);
        Assert.Empty(Scopes(body));
        Assert.Equal(posture, body.GetProperty("posture").GetString());
    }

    [Fact]
    public void P09_Anonymous_direct_call_is_not_an_HTTP_authorization_test_or_bearer_verification()
    {
        var controllerType = typeof(AgentPostureController);
        var method = controllerType.GetMethod(nameof(AgentPostureController.GetJwtSuperadminAccess))!;
        Assert.Equal("Bearer,AgentApiKey", Assert.Single(controllerType.GetCustomAttributes<AuthorizeAttribute>()).AuthenticationSchemes);
        Assert.Empty(controllerType.GetCustomAttributes<AllowAnonymousAttribute>());
        Assert.Empty(method.GetCustomAttributes<AllowAnonymousAttribute>());
        Assert.Equal("jwt-superadmin", Assert.Single(method.GetCustomAttributes<HttpGetAttribute>()).Template);
        var controller = Controller(Mock.Of<ILickSigner>());
        controller.Request.Headers.Authorization = "Bearer unvalidated-test-value";
        controller.Request.Headers["X-Correlation-Id"] = "posture-reporting-test";
        controller.HttpContext.User = new ClaimsPrincipal(new ClaimsIdentity(new[]
        {
            new Claim("roles", "superadmin"),
            new Claim("scope", "admin.full"),
            new Claim("email", "anonymous@example.invalid"),
        }));
        var result = Assert.IsType<OkObjectResult>(controller.GetJwtSuperadminAccess());
        var body = JsonSerializer.SerializeToElement(result.Value);
        Assert.True(body.GetProperty("bearerPresent").GetBoolean());
        Assert.False(body.GetProperty("principalAuthenticated").GetBoolean());
        Assert.False(body.GetProperty("superadminClaim").GetBoolean());
        Assert.Equal(JsonValueKind.Null, body.GetProperty("principal").ValueKind);
        Assert.Empty(Scopes(body));
        Assert.Equal("unauthenticated", body.GetProperty("posture").GetString());
        Assert.False(body.GetProperty("authorizationEvaluated").GetBoolean());
        Assert.Equal("posture-reporting-test", body.GetProperty("correlationId").GetString());
        Assert.Equal("validation-configuration-or-default", body.GetProperty("jwtAudienceSource").GetString());
    }

    [Fact]
    public void P09_AgentApiKey_principal_does_not_imply_bearer_presence_or_permissions()
    {
        var body = JwtBody(new ClaimsIdentity(new[] { new Claim("role", "superadmin") }, "AgentApiKey"));
        Assert.True(body.GetProperty("principalAuthenticated").GetBoolean());
        Assert.True(body.GetProperty("superadminClaim").GetBoolean());
        Assert.False(body.GetProperty("bearerPresent").GetBoolean());
        Assert.False(body.GetProperty("authorizationEvaluated").GetBoolean());
        Assert.Equal("authenticated-principal", body.GetProperty("claimsSource").GetString());
    }

    [Fact]
    public void P10_Malformed_LICK_timestamp_cannot_report_verified_signature()
    {
        var signer = new Mock<ILickSigner>(MockBehavior.Strict);
        var controller = Controller(signer.Object);
        controller.Request.Headers["x-lick-ts"] = "not-a-timestamp";
        controller.Request.Headers["x-lick-sig"] = "synthetic-signature";
        var result = Assert.IsType<OkObjectResult>(controller.GetLickSuperadminAccess());
        var body = JsonSerializer.SerializeToElement(result.Value);
        Assert.True(body.GetProperty("signaturePresent").GetBoolean());
        Assert.False(body.GetProperty("signatureVerified").GetBoolean());
        Assert.Equal("invalid-signature", body.GetProperty("posture").GetString());
        signer.VerifyNoOtherCalls();
    }

    private static AgentPostureController Controller(ILickSigner signer, string principals = "operator@example.invalid") => new(
        signer, new FleetRegistry(), Mock.Of<IHttpClientFactory>(), Mock.Of<IEventPublisher>(),
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreNet:SuperadminPrincipals"] = principals,
        }).Build(), NullLogger<AgentPostureController>.Instance)
    {
        ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() },
    };

    [Theory]
    [InlineData(false, false, "awaiting-signature")]
    [InlineData(true, false, "invalid-signature")]
    [InlineData(true, true, "healthy")]
    public void Signature_presence_does_not_establish_verification(bool present, bool valid, string posture)
    {
        var signer = new Mock<ILickSigner>();
        signer.Setup(value => value.Verify(It.IsAny<string>(), It.IsAny<long>(), It.IsAny<string>())).Returns(valid);
        var controller = Controller(signer.Object);
        if (present)
        {
            controller.Request.Headers["x-lick-ts"] = "123";
            controller.Request.Headers["x-lick-sig"] = "synthetic-signature";
        }
        var result = Assert.IsType<OkObjectResult>(controller.GetLickSuperadminAccess());
        var body = JsonSerializer.SerializeToElement(result.Value);
        Assert.Equal(posture, body.GetProperty("posture").GetString());
        Assert.Equal(present && valid, body.GetProperty("signatureVerified").GetBoolean());
    }

    [Fact]
    public void Empty_principal_configuration_does_not_throw_or_invent_identity()
    {
        var result = Assert.IsType<OkObjectResult>(Controller(Mock.Of<ILickSigner>(), ", ,").GetLickSuperadminAccess());
        var body = JsonSerializer.SerializeToElement(result.Value);
        Assert.Equal(JsonValueKind.Null, body.GetProperty("superadminPrincipal").ValueKind);
        Assert.Equal(0, body.GetProperty("superadminPrincipals").GetArrayLength());
    }

    [Fact]
    public void Bob_shared_signature_never_claims_per_agent_key_binding()
    {
        const string bobId = "8c8a3bd1-bb93-45a6-a495-380783e62b49";
        var signer = new Mock<ILickSigner>();
        signer.Setup(value => value.Sign(It.IsAny<string>(), It.IsAny<long>())).Returns("synthetic-shared-signature");
        var result = Assert.IsType<OkObjectResult>(Controller(signer.Object).GetAgentLickSignature(bobId));
        var body = JsonSerializer.SerializeToElement(result.Value);
        Assert.Equal(bobId, body.GetProperty("agentId").GetString());
        Assert.Equal(JsonValueKind.Null, body.GetProperty("lickHmacKeyRef").ValueKind);
        Assert.Equal("agents/bob-the-builder/lick-hmac-key", body.GetProperty("declaredLickHmacKeyRef").GetString());
        Assert.False(body.GetProperty("agentKeyBindingVerified").GetBoolean());
        Assert.Equal("shared-service-key", body.GetProperty("signingScope").GetString());
        Assert.Equal("agent-key-binding-unverified", body.GetProperty("posture").GetString());
        Assert.Equal("synthetic-shared-signature", body.GetProperty("signature").GetString());
        signer.Verify(value => value.Sign(It.Is<string>(payload => payload.Contains(bobId)), It.IsAny<long>()), Times.Once);
    }

    [Theory]
    [InlineData("http")]
    [InlineData("invalid-operation")]
    [InlineData("timeout")]
    public async Task D05_D06_D09_D10_Devin_probe_failure_redacts_response_logs_and_event(string failureKind)
    {
        const string secretMarker = "synthetic-devin-secret-must-not-leak";
        const string diagnostic = "https://probe.example.invalid/health?token=" + secretMarker;
        var inner = new Exception("Bearer " + secretMarker);
        Exception failure = failureKind switch
        {
            "http" => new HttpRequestException(diagnostic, inner),
            "invalid-operation" => new InvalidOperationException(diagnostic, inner),
            _ => new TaskCanceledException(diagnostic, inner),
        };
        failure.Data["authorization"] = "Bearer " + secretMarker;
        var factory = new Mock<IHttpClientFactory>(MockBehavior.Strict);
        factory.Setup(value => value.CreateClient("DevinPostureProbe")).Throws(failure);
        var logger = new Mock<ILogger<AgentPostureController>>();
        var publisher = new Mock<IEventPublisher>();
        var controller = new AgentPostureController(
            Mock.Of<ILickSigner>(), new FleetRegistry(), factory.Object, publisher.Object,
            new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Devin:ApiKey"] = secretMarker,
                ["Devin:BaseUrl"] = "https://api.example.invalid",
                ["Devin:HealthUrl"] = "https://health.example.invalid/health",
            }).Build(), logger.Object)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() },
        };
        controller.Request.Headers["X-Correlation-Id"] = "devin-redaction-test";

        var result = Assert.IsType<OkObjectResult>(await controller.GetDevinAccess());
        var body = JsonSerializer.SerializeToElement(result.Value);

        Assert.True(body.GetProperty("devinConfigured").GetBoolean());
        Assert.False(body.GetProperty("devinReachable").GetBoolean());
        Assert.Equal("configured-unreachable", body.GetProperty("posture").GetString());
        Assert.Equal("DEVIN_PROBE_FAILED", body.GetProperty("healthStatus").GetString());
        Assert.Equal("devin-redaction-test", body.GetProperty("correlationId").GetString());
        Assert.DoesNotContain(secretMarker, body.GetRawText());
        Assert.DoesNotContain("probe.example.invalid", body.GetRawText());
        Assert.False(body.TryGetProperty("apiKey", out _));
        Assert.False(body.TryGetProperty("token", out _));

        var log = Assert.Single(logger.Invocations, invocation => invocation.Method.Name == "Log");
        Assert.Equal(LogLevel.Warning, Assert.IsType<LogLevel>(log.Arguments[0]));
        Assert.Null(log.Arguments[3]);
        var logText = log.Arguments[2].ToString()!;
        Assert.Contains("DEVIN_PROBE_FAILED", logText);
        Assert.Contains("devin-redaction-test", logText);
        Assert.DoesNotContain(secretMarker, logText);
        Assert.DoesNotContain("probe.example.invalid", logText);

        var publication = Assert.Single(publisher.Invocations);
        Assert.Equal("PublishAsync", publication.Method.Name);
        Assert.Equal("korenet-infrastructure-errors", publication.Arguments[0]);
        var errorEvent = JsonSerializer.SerializeToElement(publication.Arguments[1]);
        Assert.Equal("DEVIN_PROBE_FAILED", errorEvent.GetProperty("error").GetProperty("code").GetString());
        Assert.Equal("devin-redaction-test", errorEvent.GetProperty("correlationId").GetString());
        Assert.DoesNotContain(secretMarker, errorEvent.GetRawText());
        Assert.DoesNotContain("probe.example.invalid", errorEvent.GetRawText());
        factory.Verify(value => value.CreateClient("DevinPostureProbe"), Times.Once);
        factory.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData(401, 200, false, true, "health-only-api-access-unverified")]
    [InlineData(403, 200, false, true, "health-only-api-access-unverified")]
    [InlineData(302, 302, false, false, "configured-unreachable")]
    [InlineData(500, 503, false, false, "configured-unreachable")]
    [InlineData(200, 200, true, false, "api-access-unverified")]
    public async Task Devin_health_responses_do_not_verify_API_access(
        int primaryStatus, int fallbackStatus, bool primaryReachable, bool fallbackReachable, string posture)
    {
        var calls = new List<(Uri Uri, string? Authorization)>();
        var contents = new List<ProbeContent>();
        using var handler = new DevinProbeHandler((request, token) =>
        {
            Assert.True(token.CanBeCanceled);
            calls.Add((request.RequestUri!, request.Headers.Authorization?.Scheme));
            var content = new ProbeContent();
            contents.Add(content);
            var response = new HttpResponseMessage((System.Net.HttpStatusCode)(calls.Count == 1 ? primaryStatus : fallbackStatus))
            {
                Content = content,
            };
            response.Headers.Location = new Uri("https://redirect.example.invalid");
            return Task.FromResult(response);
        });
        var controller = DevinController(handler);
        var result = Assert.IsType<OkObjectResult>(await controller.GetDevinAccess());
        var body = JsonSerializer.SerializeToElement(result.Value);

        Assert.Equal(primaryReachable ? 1 : 2, calls.Count);
        Assert.Equal("https://api.example.invalid/private-path/v1/health", calls[0].Uri.AbsoluteUri);
        Assert.Equal("Bearer", calls[0].Authorization);
        if (!primaryReachable)
        {
            Assert.Equal("https://health.example.invalid/private-path", calls[1].Uri.AbsoluteUri);
            Assert.Null(calls[1].Authorization);
            Assert.Equal(((System.Net.HttpStatusCode)fallbackStatus).ToString(), body.GetProperty("fallbackHealthStatus").GetString());
        }
        Assert.Equal(((System.Net.HttpStatusCode)primaryStatus).ToString(), body.GetProperty("healthStatus").GetString());
        Assert.Equal(primaryReachable, body.GetProperty("devinReachable").GetBoolean());
        Assert.Equal(fallbackReachable, body.GetProperty("devinHealthReachable").GetBoolean());
        Assert.False(body.GetProperty("authenticatedApiAccessVerified").GetBoolean());
        Assert.False(body.GetProperty("toolsVerified").GetBoolean());
        Assert.Equal(posture, body.GetProperty("posture").GetString());
        Assert.DoesNotContain("private-path", body.GetRawText());
        Assert.All(contents, content => Assert.True(content.Disposed));
    }

    [Theory]
    [InlineData("http://api.example.invalid")]
    [InlineData("https://user:synthetic-url-secret@api.example.invalid")]
    [InlineData("https://api.example.invalid?token=synthetic-url-secret")]
    [InlineData("https://api.example.invalid#synthetic-url-secret")]
    [InlineData("/synthetic-url-secret")]
    public async Task Devin_invalid_URLs_fail_before_HTTP_and_are_not_reported(string invalidUrl)
    {
        foreach (var invalidBase in new[] { true, false })
        {
            using var handler = new DevinProbeHandler((_, _) => throw new Xunit.Sdk.XunitException("Unexpected HTTP call"));
            var publisher = new Mock<IEventPublisher>();
            var logger = new Mock<ILogger<AgentPostureController>>();
            var controller = DevinController(handler,
                invalidBase ? invalidUrl : "https://api.example.invalid",
                invalidBase ? "https://health.example.invalid" : invalidUrl, publisher.Object, logger.Object);
            var result = Assert.IsType<OkObjectResult>(await controller.GetDevinAccess());
            var body = JsonSerializer.SerializeToElement(result.Value);
            Assert.Equal("invalid-configuration", body.GetProperty("posture").GetString());
            Assert.Equal("DEVIN_INVALID_PROBE_URL", body.GetProperty("healthStatus").GetString());
            Assert.Equal(JsonValueKind.Null, body.GetProperty(invalidBase ? "devinBaseUrl" : "devinHealthUrl").ValueKind);
            Assert.DoesNotContain("synthetic-url-secret", body.GetRawText());
            Assert.DoesNotContain("synthetic-url-secret", JsonSerializer.Serialize(Assert.Single(publisher.Invocations).Arguments[1]));
            Assert.DoesNotContain("synthetic-url-secret", Assert.Single(logger.Invocations).Arguments[2].ToString()!);
        }
    }

    [Fact]
    public void Devin_dedicated_transport_disables_redirects_and_cookies()
    {
        using var handler = AgentPostureController.CreateDevinProbeHandler();
        Assert.False(handler.AllowAutoRedirect);
        Assert.False(handler.UseCookies);
        Assert.False(handler.UseDefaultCredentials);
        Assert.Null(handler.Credentials);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Devin_caller_cancellation_stops_primary_or_fallback_without_failure_report(bool cancelFallback)
    {
        using var cancellation = new CancellationTokenSource();
        var entered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var calls = 0;
        using var handler = new DevinProbeHandler(async (_, token) =>
        {
            calls++;
            if (cancelFallback && calls == 1)
                return new HttpResponseMessage(System.Net.HttpStatusCode.Unauthorized);
            entered.SetResult();
            await Task.Delay(Timeout.InfiniteTimeSpan, token);
            throw new Xunit.Sdk.XunitException("Cancellation must stop the probe");
        });
        var publisher = new Mock<IEventPublisher>(MockBehavior.Strict);
        var operation = DevinController(handler, publisher: publisher.Object).GetDevinAccess(cancellation.Token);
        await entered.Task.WaitAsync(TimeSpan.FromSeconds(2));
        cancellation.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(async () => await operation.WaitAsync(TimeSpan.FromSeconds(2)));
        Assert.Equal(cancelFallback ? 2 : 1, calls);
        publisher.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Devin_probe_has_a_deadline_and_disposes_uncooperative_late_response(bool fallback)
    {
        var pending = new TaskCompletionSource<HttpResponseMessage>(TaskCreationOptions.RunContinuationsAsynchronously);
        var content = new ProbeContent();
        var calls = 0;
        using var handler = new DevinProbeHandler((_, _) =>
        {
            if (fallback && ++calls == 1)
                return Task.FromResult(new HttpResponseMessage(System.Net.HttpStatusCode.Unauthorized));
            return pending.Task;
        });
        try
        {
            var result = Assert.IsType<OkObjectResult>(await DevinController(handler).GetDevinAccess().WaitAsync(TimeSpan.FromSeconds(15)));
            var body = JsonSerializer.SerializeToElement(result.Value);
            Assert.Equal("DEVIN_PROBE_FAILED", body.GetProperty(fallback ? "fallbackHealthStatus" : "healthStatus").GetString());
            Assert.False(body.GetProperty("authenticatedApiAccessVerified").GetBoolean());
            Assert.False(content.Disposed);
        }
        finally
        {
            pending.SetResult(new HttpResponseMessage(System.Net.HttpStatusCode.OK) { Content = content });
        }
        await content.Disposal.Task.WaitAsync(TimeSpan.FromSeconds(2));
        Assert.Equal(1, content.DisposeCount);
    }

    [Theory]
    [InlineData(false, "response")]
    [InlineData(true, "response")]
    [InlineData(false, "fault")]
    [InlineData(true, "fault")]
    [InlineData(false, "dispose-fault")]
    [InlineData(true, "dispose-fault")]
    public async Task Devin_cancellation_returns_before_late_completion_and_supervises_cleanup(bool fallback, string completion)
    {
        const string marker = "synthetic-late-payload-must-not-leak";
        using var cancellation = new CancellationTokenSource();
        var pending = new TaskCompletionSource<HttpResponseMessage>(TaskCreationOptions.RunContinuationsAsynchronously);
        var entered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var audited = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var content = new ProbeContent(completion == "dispose-fault" ? marker : null);
        var calls = 0;
        using var handler = new DevinProbeHandler((_, _) =>
        {
            if (fallback && ++calls == 1)
                return Task.FromResult(new HttpResponseMessage(System.Net.HttpStatusCode.Unauthorized));
            entered.SetResult();
            return pending.Task;
        });
        var logger = new Mock<ILogger<AgentPostureController>>();
        var publisher = new Mock<IEventPublisher>(MockBehavior.Strict);
        publisher.Setup(value => value.PublishAsync("korenet-infrastructure-errors", It.IsAny<object>(), It.IsAny<CancellationToken>()))
            .Callback(() => audited.SetResult()).Returns(Task.CompletedTask);
        var controller = DevinController(handler, publisher: publisher.Object, logger: logger.Object);
        controller.Request.Headers["X-Correlation-Id"] = "late-probe-test";
        var operation = controller.GetDevinAccess(cancellation.Token);
        try
        {
            await entered.Task.WaitAsync(TimeSpan.FromSeconds(2));
            cancellation.Cancel();
            await Assert.ThrowsAnyAsync<OperationCanceledException>(async () => await operation.WaitAsync(TimeSpan.FromSeconds(2)));
            Assert.False(pending.Task.IsCompleted);
            publisher.VerifyNoOtherCalls();
        }
        finally
        {
            if (completion == "fault")
                pending.SetException(new HttpRequestException(marker));
            else
                pending.SetResult(new HttpResponseMessage(System.Net.HttpStatusCode.OK) { Content = content });
        }

        if (completion != "fault")
        {
            await content.Disposal.Task.WaitAsync(TimeSpan.FromSeconds(2));
            Assert.Equal(1, content.DisposeCount);
        }
        if (completion != "response")
        {
            await audited.Task.WaitAsync(TimeSpan.FromSeconds(2));
            var log = Assert.Single(logger.Invocations);
            Assert.Null(log.Arguments[3]);
            Assert.Contains("DEVIN_LATE_PROBE_CLEANUP_FAILED", log.Arguments[2].ToString());
            Assert.DoesNotContain(marker, log.Arguments[2].ToString());
            var errorEvent = JsonSerializer.SerializeToElement(Assert.Single(publisher.Invocations).Arguments[1]);
            Assert.Equal("late-probe-test", errorEvent.GetProperty("correlationId").GetString());
            Assert.Equal("DEVIN_LATE_PROBE_CLEANUP_FAILED", errorEvent.GetProperty("error").GetProperty("code").GetString());
            Assert.DoesNotContain(marker, errorEvent.GetRawText());
        }
        else
        {
            publisher.VerifyNoOtherCalls();
            Assert.Empty(logger.Invocations);
        }
        Assert.True(operation.IsCanceled);
    }

    [Theory]
    [InlineData(false, "sync")]
    [InlineData(false, "async")]
    [InlineData(false, "late")]
    [InlineData(true, "success")]
    [InlineData(true, "sync")]
    [InlineData(true, "async")]
    [InlineData(true, "late")]
    public async Task Devin_late_cleanup_attempts_audit_despite_logger_failure_and_contains_double_failure(
        bool loggerFails, string auditOutcome)
    {
        const string marker = "synthetic-diagnostic-must-not-leak";
        var logger = new Mock<ILogger<AgentPostureController>>();
        if (loggerFails)
            logger.Setup(value => value.Log(It.IsAny<LogLevel>(), It.IsAny<EventId>(),
                    It.IsAny<It.IsAnyType>(), It.IsAny<Exception?>(),
                    It.IsAny<Func<It.IsAnyType, Exception?, string>>()))
                .Throws(new InvalidOperationException(marker));
        var publication = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var publisher = new Mock<IEventPublisher>(MockBehavior.Strict);
        CancellationToken auditToken = default;
        publisher.Setup(value => value.PublishAsync("korenet-infrastructure-errors", It.IsAny<object>(), It.IsAny<CancellationToken>()))
            .Returns((string topic, object payload, CancellationToken token) =>
            {
                auditToken = token;
                return auditOutcome switch
                {
                    "sync" => throw new InvalidOperationException(marker),
                    "async" => Task.FromException(new InvalidOperationException(marker)),
                    "late" => publication.Task,
                    _ => Task.CompletedTask,
                };
            });
        using var handler = new DevinProbeHandler((_, _) => throw new Xunit.Sdk.XunitException("Unexpected HTTP call"));
        var controller = DevinController(handler, publisher: publisher.Object, logger: logger.Object);
        var originalError = Console.Error;
        using var fallback = new StringWriter();
        Console.SetError(fallback);
        try
        {
            var cleanup = controller.DisposeLateDevinResponseAsync(
                Task.FromException<HttpResponseMessage>(new HttpRequestException(marker)), "late-double-failure-test");
            await cleanup.WaitAsync(TimeSpan.FromSeconds(5));
            Assert.True(cleanup.IsCompletedSuccessfully);
            Assert.True(auditToken.CanBeCanceled);
            if (auditOutcome == "late")
            {
                Assert.True(auditToken.IsCancellationRequested);
                Assert.False(publication.Task.IsCompleted);
                publication.SetException(new InvalidOperationException(marker));
            }
            var errorEvent = JsonSerializer.SerializeToElement(Assert.Single(publisher.Invocations).Arguments[1]);
            Assert.Equal("late-double-failure-test", errorEvent.GetProperty("correlationId").GetString());
            Assert.Equal("DEVIN_LATE_PROBE_CLEANUP_FAILED", errorEvent.GetProperty("error").GetProperty("code").GetString());
            Assert.DoesNotContain(marker, errorEvent.GetRawText());
            Assert.Equal(auditOutcome == "success" ? 1 : 2, logger.Invocations.Count);
            Assert.All(logger.Invocations, invocation =>
            {
                Assert.Null(invocation.Arguments[3]);
                Assert.DoesNotContain(marker, invocation.Arguments[2].ToString());
            });
            if (loggerFails)
            {
                Assert.Contains("DEVIN_LATE_PROBE_CLEANUP_FAILED", fallback.ToString());
                Assert.Contains("DEVIN_LATE_PROBE_LOG_FAILED", fallback.ToString());
                if (auditOutcome != "success")
                    Assert.Contains("DEVIN_LATE_PROBE_AUDIT_FAILED", fallback.ToString());
                Assert.Contains("late-double-failure-test", fallback.ToString());
            }
            Assert.DoesNotContain(marker, fallback.ToString());
        }
        finally
        {
            publication.TrySetResult();
            Console.SetError(originalError);
        }
    }

    private static AgentPostureController DevinController(HttpMessageHandler handler,
        string baseUrl = "https://api.example.invalid/private-path",
        string healthUrl = "https://health.example.invalid/private-path",
        IEventPublisher? publisher = null, ILogger<AgentPostureController>? logger = null)
    {
        var factory = new Mock<IHttpClientFactory>(MockBehavior.Strict);
        factory.Setup(value => value.CreateClient("DevinPostureProbe")).Returns(() => new HttpClient(handler, false));
        return new AgentPostureController(Mock.Of<ILickSigner>(), new FleetRegistry(), factory.Object,
            publisher ?? Mock.Of<IEventPublisher>(), new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Devin:ApiKey"] = "synthetic-devin-test-key",
                ["Devin:BaseUrl"] = baseUrl,
                ["Devin:HealthUrl"] = healthUrl,
            }).Build(), logger ?? NullLogger<AgentPostureController>.Instance)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() },
        };
    }

    private sealed class DevinProbeHandler(Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> send) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken) =>
            send(request, cancellationToken);
    }

    private sealed class ProbeContent(string? disposalFailure = null) : HttpContent
    {
        public bool Disposed { get; private set; }
        public int DisposeCount { get; private set; }
        public TaskCompletionSource Disposal { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);
        protected override Task SerializeToStreamAsync(Stream stream, System.Net.TransportContext? context) =>
            throw new Xunit.Sdk.XunitException("Probe must not buffer response bodies");
        protected override bool TryComputeLength(out long length) { length = 0; return false; }
        protected override void Dispose(bool disposing)
        {
            DisposeCount++;
            Disposed = true;
            base.Dispose(disposing);
            Disposal.TrySetResult();
            if (disposalFailure is not null)
                throw new InvalidOperationException(disposalFailure);
        }
    }
}