using System.Security.Claims;
using System.IdentityModel.Tokens.Jwt;
using System.Net;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using KoreNet.API.Auth;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Hosting.Server;
using Microsoft.AspNetCore.Hosting.Server.Features;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.IdentityModel.Tokens;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class TreasuryRequestAuthenticationTests
{
    [Theory]
    [InlineData("bryan-maiden")]
    [InlineData("service-signer")]
    [InlineData("SuperAdmin")]
    public void VerifiedLickIdentityDoesNotGrantAuthority(string signerId)
    {
        var identity = TreasuryRequestAuthentication.CreateVerifiedLickIdentity(signerId);
        var principal = new ClaimsPrincipal(identity);
        Assert.True(identity.IsAuthenticated);
        Assert.Equal(signerId, identity.Name);
        Assert.Equal(signerId, principal.FindFirst(ClaimTypes.NameIdentifier)?.Value);
        Assert.Equal(2, identity.Claims.Count());
        Assert.False(principal.IsInRole("SuperAdmin"));
        Assert.DoesNotContain(identity.Claims, claim =>
            claim.Type is "roles" or "scope" or "permissions" or "mfa_verified" or "zero_trust_bypass");
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    public void VerifiedLickIdentityRejectsBlankSigner(string signerId)
    {
        Assert.Throws<ArgumentException>(() => TreasuryRequestAuthentication.CreateVerifiedLickIdentity(signerId));
    }

    [Theory]
    [InlineData("banking-bff")]
    [InlineData("SuperAdmin")]
    public void VerifiedServiceIdentityDoesNotGrantAuthority(string serviceId)
    {
        var identity = TreasuryRequestAuthentication.CreateVerifiedServiceIdentity(serviceId);
        var principal = new ClaimsPrincipal(identity);

        Assert.True(identity.IsAuthenticated);
        Assert.Equal(serviceId, identity.Name);
        Assert.Equal(2, identity.Claims.Count());
        Assert.False(principal.IsInRole("SuperAdmin"));
        Assert.DoesNotContain(identity.Claims, claim =>
            claim.Type is "roles" or "scope" or "permissions" or "mfa_verified" or "zero_trust_bypass");
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    public void VerifiedServiceIdentityRejectsBlankServiceId(string serviceId)
    {
        Assert.Throws<ArgumentException>(() => TreasuryRequestAuthentication.CreateVerifiedServiceIdentity(serviceId));
    }

    [Fact]
    public async Task HttpPipelineRejectsForgedCredentialsAndDoesNotElevateValidUsers()
    {
        var signingKey = new SymmetricSecurityKey(RandomNumberGenerator.GetBytes(32));
        var unrelatedKey = new SymmetricSecurityKey(RandomNumberGenerator.GetBytes(32));
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions
        {
            EnvironmentName = "Testing"
        });
        builder.Logging.ClearProviders();
        builder.WebHost.ConfigureKestrel(options => options.Listen(IPAddress.Loopback, 0));
        builder.Services.AddAuthentication("Bearer").AddJwtBearer("Bearer", options =>
        {
            options.MapInboundClaims = false;
            options.TokenValidationParameters = new TokenValidationParameters
            {
                ValidateIssuer = true,
                ValidIssuer = "local-auth-test",
                ValidateAudience = true,
                ValidAudience = "local-treasury-test",
                ValidateIssuerSigningKey = true,
                IssuerSigningKey = signingKey,
                ValidateLifetime = true,
                RequireExpirationTime = true,
                RequireSignedTokens = true,
                ClockSkew = TimeSpan.Zero,
                RoleClaimType = "role"
            };
        });
        builder.Services.AddAuthorization();
        await using var app = builder.Build();
        app.UseRouting();
        app.Use(async (context, next) =>
        {
            if (context.Request.Path.StartsWithSegments("/lick"))
            {
                context.User = new ClaimsPrincipal(TreasuryRequestAuthentication.CreateVerifiedLickIdentity("service-signer"));
                await next(context);
                return;
            }
            context.User = new ClaimsPrincipal(new ClaimsIdentity(
                new[] { new Claim(ClaimTypes.Role, "SuperAdmin") }, "InternalTreasury"));
            context.Items["InternalTreasuryAutoApproval"] = true;
            context.Items["LICKBypassed"] = true;
            context.Items["LICKAuthenticated"] = true;
            if (await TreasuryRequestAuthentication.RequireBearerAsync(context))
                await next(context);
        });
        app.UseAuthentication();
        app.UseAuthorization();
        var reached = 0;
        app.MapGet("/lick/identity", (HttpContext context) =>
        {
            Assert.Equal("service-signer", context.User.Identity?.Name);
            Assert.False(context.User.IsInRole("SuperAdmin"));
            return Results.Ok();
        }).RequireAuthorization();
        app.MapPost("/lick/privileged", () =>
        {
            Interlocked.Increment(ref reached);
            return Results.Ok();
        }).RequireAuthorization(policy => policy.RequireRole("SuperAdmin"));
        app.MapPost("/lick/permission", () =>
        {
            Interlocked.Increment(ref reached);
            return Results.Ok();
        }).RequireAuthorization(policy => policy.RequireClaim("roles", "transfers.write"));
        app.MapGet("/ordinary", (HttpContext context) =>
        {
            Interlocked.Increment(ref reached);
            Assert.Equal("operator", context.User.FindFirst("sub")?.Value);
            Assert.False(context.User.IsInRole("SuperAdmin"));
            Assert.False(context.Items.ContainsKey("InternalTreasuryAutoApproval"));
            Assert.False(context.Items.ContainsKey("LICKBypassed"));
            Assert.False(context.Items.ContainsKey("LICKAuthenticated"));
            return Results.Ok();
        }).RequireAuthorization();
        app.MapGet("/privileged", () =>
        {
            Interlocked.Increment(ref reached);
            return Results.Ok();
        }).RequireAuthorization(policy => policy.RequireRole("SuperAdmin"));

        await app.StartAsync();
        try
        {
            var addresses = app.Services.GetRequiredService<IServer>().Features.Get<IServerAddressesFeature>();
            using var client = new HttpClient { BaseAddress = new Uri(Assert.Single(addresses!.Addresses)) };
            string Token(SecurityKey key, string audience, bool expired = false, string issuer = "local-auth-test") =>
                new JwtSecurityTokenHandler().WriteToken(new JwtSecurityToken(
                    issuer: issuer, audience: audience,
                    claims: new[] { new Claim("sub", "operator"), new Claim("role", "Reader") },
                    notBefore: DateTime.UtcNow.AddMinutes(-10),
                    expires: expired ? DateTime.UtcNow.AddMinutes(-1) : DateTime.UtcNow.AddMinutes(5),
                    signingCredentials: new SigningCredentials(key, SecurityAlgorithms.HmacSha256)));

            foreach (var token in new string?[]
            {
                null, "not-a-jwt", Token(unrelatedKey, "local-treasury-test"),
                Token(signingKey, "wrong-audience"), Token(signingKey, "local-treasury-test", expired: true),
                Token(signingKey, "local-treasury-test", issuer: "untrusted-issuer")
            })
            {
                using var request = new HttpRequestMessage(HttpMethod.Get, "/ordinary");
                request.Headers.Add("x-lick-ts", "123");
                request.Headers.Add("x-lick-sig", "forged");
                request.Headers.Add("X-KoreNet-Service-Key", "forged");
                if (token is not null) request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
                using var response = await client.SendAsync(request);
                Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
                Assert.Contains(response.Headers.WwwAuthenticate, header => header.Scheme == "Bearer");
                Assert.Equal(0, reached);
            }

            using var lickIdentity = await client.GetAsync("/lick/identity");
            Assert.Equal(HttpStatusCode.OK, lickIdentity.StatusCode);
            using var lickPrivileged = await client.PostAsync("/lick/privileged", null);
            Assert.Equal(HttpStatusCode.Forbidden, lickPrivileged.StatusCode);
            using var lickPermission = await client.PostAsync("/lick/permission", null);
            Assert.Equal(HttpStatusCode.Forbidden, lickPermission.StatusCode);
            Assert.Equal(0, reached);

            client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", Token(signingKey, "local-treasury-test"));
            using var ordinary = await client.GetAsync("/ordinary");
            Assert.Equal(HttpStatusCode.OK, ordinary.StatusCode);
            using var privileged = await client.GetAsync("/privileged");
            Assert.Equal(HttpStatusCode.Forbidden, privileged.StatusCode);
            Assert.Equal(1, reached);
        }
        finally
        {
            await app.StopAsync();
        }
    }

    [Fact]
    public async Task AutoExecuteNeverInvokesTheOrchestrator()
    {
        var orchestrator = new Mock<global::Common.Fabric.Services.TreasuryCryptoPurchase.ITreasuryCryptoPurchaseOrchestrator>(MockBehavior.Strict);
        var controller = new KoreNet.API.Controllers.TreasuryCryptoPurchaseController(
            Microsoft.Extensions.Logging.Abstractions.NullLogger<KoreNet.API.Controllers.TreasuryCryptoPurchaseController>.Instance,
            orchestrator.Object, Mock.Of<global::Common.Fabric.Services.IUniversalLickService>(),
            Mock.Of<global::Common.Fabric.Services.IUniversalVisibilityService>())
        {
            ControllerContext = new Microsoft.AspNetCore.Mvc.ControllerContext { HttpContext = new DefaultHttpContext() }
        };
        var request = new global::Common.Fabric.Services.TreasuryCryptoPurchase.CreateTreasuryCryptoIntentRequest();
        var result = Assert.IsType<Microsoft.AspNetCore.Mvc.ObjectResult>(await controller.InternalAutoExecute(request, default));
        Assert.Equal(410, result.StatusCode);
        orchestrator.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task HeadersAndSyntheticPrincipalCannotAuthenticate(bool failedToken)
    {
        var authentication = new Mock<IAuthenticationService>(MockBehavior.Strict);
        authentication.Setup(service => service.AuthenticateAsync(It.IsAny<HttpContext>(), "Bearer"))
            .ReturnsAsync(failedToken ? AuthenticateResult.Fail("invalid token") : AuthenticateResult.NoResult());
        authentication.Setup(service => service.ChallengeAsync(It.IsAny<HttpContext>(), "Bearer", null))
            .Returns(Task.CompletedTask);
        using var services = new ServiceCollection().AddSingleton(authentication.Object).BuildServiceProvider();
        var context = new DefaultHttpContext { RequestServices = services };
        context.User = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim(ClaimTypes.Role, "SuperAdmin") }, "InternalTreasury"));
        context.Request.Headers["x-lick-ts"] = "123";
        context.Request.Headers["x-lick-sig"] = "not-a-signature";
        context.Request.Headers["X-KoreNet-Service-Key"] = "untrusted";
        context.Items["InternalTreasuryAutoApproval"] = true;
        context.Items["LICKBypassed"] = true;
        context.Items["LICKAuthenticated"] = true;

        Assert.False(await TreasuryRequestAuthentication.RequireBearerAsync(context));
        Assert.False(context.User.Identity!.IsAuthenticated);
        Assert.Empty(context.User.Claims);
        Assert.Empty(context.Items);
        authentication.Verify(service => service.ChallengeAsync(context, "Bearer", null), Times.Once);
    }

    [Fact]
    public async Task ValidBearerRetainsOnlyValidatedClaimsWithoutApprovalFlags()
    {
        var principal = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim("sub", "operator") }, "Bearer"));
        var authentication = new Mock<IAuthenticationService>(MockBehavior.Strict);
        authentication.Setup(service => service.AuthenticateAsync(It.IsAny<HttpContext>(), "Bearer"))
            .ReturnsAsync(AuthenticateResult.Success(new AuthenticationTicket(principal, "Bearer")));
        using var services = new ServiceCollection().AddSingleton(authentication.Object).BuildServiceProvider();
        var context = new DefaultHttpContext { RequestServices = services };

        Assert.True(await TreasuryRequestAuthentication.RequireBearerAsync(context));
        Assert.Same(principal, context.User);
        Assert.False(context.User.IsInRole("SuperAdmin"));
        Assert.Empty(context.Items);
        authentication.Verify(service => service.ChallengeAsync(It.IsAny<HttpContext>(), It.IsAny<string>(), It.IsAny<AuthenticationProperties>()), Times.Never);
    }
}