using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using Azure;
using Azure.Core;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Sentinel.Core.Services;
using Xunit;

namespace Sentinel.DatabaseRotation.Tests;

public sealed class DatabaseCredentialRotationProviderTests
{
    [Theory]
    [InlineData(null)]
    [InlineData("rotation.internal/api")]
    [InlineData("http://rotation.internal/api")]
    public void ConstructorRejectsNonHttpsEndpoint(string? endpoint)
    {
        var configuration = CreateConfiguration(endpoint, "api://database-rotation");

        var exception = Assert.Throws<InvalidOperationException>(() =>
            CreateProvider(configuration, new RecordingHandler(), new FakeTokenCredential()));

        Assert.Contains("absolute HTTPS", exception.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void ConstructorRejectsMissingAudience()
    {
        var configuration = CreateConfiguration("https://rotation.internal/api", null);

        var exception = Assert.Throws<InvalidOperationException>(() =>
            CreateProvider(configuration, new RecordingHandler(), new FakeTokenCredential()));

        Assert.Contains("Audience is required", exception.Message, StringComparison.Ordinal);
    }

    [Theory]
    [InlineData("https://user:password@rotation.internal/api")]
    [InlineData("https://rotation.internal/api?secret=value")]
    [InlineData("https://rotation.internal/api#fragment")]
    public void ConstructorRejectsEndpointMetadata(string endpoint)
    {
        var exception = Assert.Throws<InvalidOperationException>(() =>
            CreateProvider(CreateConfiguration(endpoint), new RecordingHandler(), new FakeTokenCredential()));

        Assert.Contains("without credentials", exception.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task RotateAsyncAuthenticatesAndSendsOnlyApprovedRequestFields()
    {
        var correlationId = Guid.Parse("0d82eb8e-4269-4baf-a3ef-b69de3bfe913");
        var requestedAt = DateTimeOffset.Parse("2026-07-31T12:30:00Z");
        var credential = new FakeTokenCredential();
        var handler = new RecordingHandler(
            _ => JsonResponse(HttpStatusCode.OK, """
                {"success":true,"operationId":"rotation-42","status":"Succeeded","errorCode":null}
                """));
        var provider = CreateProvider(
            CreateConfiguration("https://rotation.internal/api", "api://database-rotation"),
            handler,
            credential);

        var receipt = await provider.RotateAsync(
            "KoreData-ConnString",
            correlationId,
            requestedAt);

        Assert.True(receipt.Success);
        Assert.Equal("rotation-42", receipt.OperationId);
        Assert.Equal("api://database-rotation/.default", Assert.Single(credential.Scopes));
        Assert.Equal(new AuthenticationHeaderValue("Bearer", "managed-identity-token"), handler.Authorization);

        using var body = JsonDocument.Parse(Assert.IsType<string>(handler.RequestBody));
        var properties = body.RootElement.EnumerateObject().ToArray();
        Assert.Equal(3, properties.Length);
        Assert.Equal("KoreData-ConnString", body.RootElement.GetProperty("secretName").GetString());
        Assert.Equal(correlationId, body.RootElement.GetProperty("correlationId").GetGuid());
        Assert.Equal(requestedAt, body.RootElement.GetProperty("requestedAt").GetDateTimeOffset());
    }

    [Fact]
    public async Task RotateAsyncRetriesTransientStatusesAtMostThreeAttempts()
    {
        var responses = new Queue<HttpResponseMessage>(
        [
            JsonResponse(HttpStatusCode.InternalServerError, FailureReceipt("upstream-error")),
            JsonResponse((HttpStatusCode)429, FailureReceipt("throttled")),
            JsonResponse(HttpStatusCode.OK, """
                {"success":true,"operationId":"rotation-43","status":"Succeeded","errorCode":null}
                """)
        ]);
        var handler = new RecordingHandler(_ => responses.Dequeue());
        var provider = CreateProvider(CreateConfiguration(), handler, new FakeTokenCredential());

        var receipt = await provider.RotateAsync("DatabaseConnectionString", Guid.NewGuid(), DateTimeOffset.UtcNow);

        Assert.True(receipt.Success);
        Assert.Equal(3, handler.CallCount);
    }

    [Fact]
    public async Task RotateAsyncDoesNotRetryOtherClientErrors()
    {
        var handler = new RecordingHandler(
            _ => JsonResponse(HttpStatusCode.BadRequest, FailureReceipt("invalid-request")));
        var provider = CreateProvider(CreateConfiguration(), handler, new FakeTokenCredential());

        var receipt = await provider.RotateAsync("DatabaseConnectionString", Guid.NewGuid(), DateTimeOffset.UtcNow);

        Assert.False(receipt.Success);
        Assert.Equal("invalid-request", receipt.ErrorCode);
        Assert.Equal(1, handler.CallCount);
    }

    [Theory]
    [InlineData("")]
    [InlineData("database/connection")]
    [InlineData("database_connection")]
    public async Task RotateAsyncRejectsUnsafeSecretNames(string secretName)
    {
        var provider = CreateProvider(CreateConfiguration(), new RecordingHandler(), new FakeTokenCredential());

        await Assert.ThrowsAsync<ArgumentException>(() =>
            provider.RotateAsync(secretName, Guid.NewGuid(), DateTimeOffset.UtcNow));
    }

    [Fact]
    public async Task RotateAsyncRejectsEmptyCorrelationId()
    {
        var provider = CreateProvider(CreateConfiguration(), new RecordingHandler(), new FakeTokenCredential());

        await Assert.ThrowsAsync<ArgumentException>(() =>
            provider.RotateAsync("DatabaseConnectionString", Guid.Empty, DateTimeOffset.UtcNow));
    }

    [Theory]
    [InlineData("")]
    [InlineData("not-json")]
    public async Task RotateAsyncReturnsOpaqueFailureForMalformedClientError(string body)
    {
        var handler = new RecordingHandler(_ => JsonResponse(HttpStatusCode.BadGateway, body));
        var provider = CreateProvider(CreateConfiguration(), handler, new FakeTokenCredential());

        var receipt = await provider.RotateAsync(
            "DatabaseConnectionString", Guid.NewGuid(), DateTimeOffset.UtcNow);

        Assert.False(receipt.Success);
        Assert.Equal("HTTP_502", receipt.Status);
        Assert.Equal("ROTATION_ENDPOINT_HTTP_ERROR", receipt.ErrorCode);
    }

    [Theory]
    [InlineData(false, "operation-1")]
    [InlineData(true, null)]
    public async Task RotationServiceFailsClosedForFailedOrIncompleteReceipt(
        bool success,
        string? operationId)
    {
        var provider = new StubDatabaseRotationProvider(
            new DatabaseCredentialRotationReceipt(success, operationId, "Failed", "rotation-failed"));
        var service = new AutomatedSecretRotationService(
            new Mock<SecretClient>().Object,
            NullLogger<AutomatedSecretRotationService>.Instance,
            new Mock<IEnhancedKeyVaultMonitoringService>().Object,
            provider);

        await Assert.ThrowsAsync<InvalidOperationException>(
            service.RotateDatabaseConnectionStringAsync);
    }

    [Fact]
    public async Task RotationServiceWritesOnlyApprovedReceiptMetadataOnSuccess()
    {
        string? writtenName = null;
        string? writtenValue = null;
        var secretClient = new Mock<SecretClient>();
        secretClient
            .Setup(client => client.SetSecretAsync(
                It.IsAny<string>(),
                It.IsAny<string>(),
                It.IsAny<CancellationToken>()))
            .Callback<string, string, CancellationToken>((name, value, _) =>
            {
                writtenName = name;
                writtenValue = value;
            })
            .ReturnsAsync(Response.FromValue(
                new KeyVaultSecret("DatabaseConnectionString-LastRotationReceipt", "stored"),
                Mock.Of<Response>()));
        var provider = new StubDatabaseRotationProvider(
            new DatabaseCredentialRotationReceipt(true, "operation-44", "Succeeded", null));
        var service = new AutomatedSecretRotationService(
            secretClient.Object,
            NullLogger<AutomatedSecretRotationService>.Instance,
            new Mock<IEnhancedKeyVaultMonitoringService>().Object,
            provider);

        await service.RotateDatabaseConnectionStringAsync();

        Assert.Equal("DatabaseConnectionString-LastRotationReceipt", writtenName);
        using var metadata = JsonDocument.Parse(Assert.IsType<string>(writtenValue));
        var properties = metadata.RootElement.EnumerateObject().ToArray();
        Assert.Equal(4, properties.Length);
        Assert.Equal("operation-44", metadata.RootElement.GetProperty("operationId").GetString());
        Assert.Equal("Succeeded", metadata.RootElement.GetProperty("status").GetString());
        Assert.True(metadata.RootElement.TryGetProperty("timestamp", out _));
        Assert.True(metadata.RootElement.TryGetProperty("correlationId", out _));
    }

    [Fact]
    public void RotationServiceHasNoTimerField()
    {
        var fields = typeof(AutomatedSecretRotationService).GetFields(
            System.Reflection.BindingFlags.Instance |
            System.Reflection.BindingFlags.NonPublic |
            System.Reflection.BindingFlags.Public);

        Assert.DoesNotContain(fields, field => field.FieldType == typeof(Timer));
    }

    private static ManagedIdentityDatabaseCredentialRotationProvider CreateProvider(
        IConfiguration configuration,
        HttpMessageHandler handler,
        TokenCredential credential) =>
        new(
            new HttpClient(handler),
            credential,
            configuration,
            NullLogger<ManagedIdentityDatabaseCredentialRotationProvider>.Instance);

    private static IConfiguration CreateConfiguration(
        string? endpoint = "https://rotation.internal/api",
        string? audience = "api://database-rotation") =>
        new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["DatabaseRotation:Endpoint"] = endpoint,
                ["DatabaseRotation:Audience"] = audience,
                ["DatabaseRotation:TimeoutSeconds"] = "5"
            })
            .Build();

    private static HttpResponseMessage JsonResponse(HttpStatusCode statusCode, string body) =>
        new(statusCode)
        {
            Content = new StringContent(body, System.Text.Encoding.UTF8, "application/json")
        };

    private static string FailureReceipt(string errorCode) =>
        $$"""{"success":false,"operationId":null,"status":"Failed","errorCode":"{{errorCode}}"}""";

    private sealed class FakeTokenCredential : TokenCredential
    {
        public string[] Scopes { get; private set; } = [];

        public override AccessToken GetToken(
            TokenRequestContext requestContext,
            CancellationToken cancellationToken)
        {
            Scopes = requestContext.Scopes;
            return new AccessToken("managed-identity-token", DateTimeOffset.UtcNow.AddMinutes(5));
        }

        public override ValueTask<AccessToken> GetTokenAsync(
            TokenRequestContext requestContext,
            CancellationToken cancellationToken)
        {
            Scopes = requestContext.Scopes;
            return ValueTask.FromResult(
                new AccessToken("managed-identity-token", DateTimeOffset.UtcNow.AddMinutes(5)));
        }
    }

    private sealed class RecordingHandler : HttpMessageHandler
    {
        private readonly Func<HttpRequestMessage, HttpResponseMessage> _responseFactory;

        public RecordingHandler(Func<HttpRequestMessage, HttpResponseMessage>? responseFactory = null)
        {
            _responseFactory = responseFactory ?? (_ => JsonResponse(HttpStatusCode.OK, "{}"));
        }

        public int CallCount { get; private set; }
        public AuthenticationHeaderValue? Authorization { get; private set; }
        public string? RequestBody { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            CallCount++;
            Authorization = request.Headers.Authorization;
            RequestBody = request.Content is null
                ? null
                : await request.Content.ReadAsStringAsync(cancellationToken);
            return _responseFactory(request);
        }
    }

    private sealed class StubDatabaseRotationProvider : IDatabaseCredentialRotationProvider
    {
        private readonly DatabaseCredentialRotationReceipt _receipt;

        public StubDatabaseRotationProvider(DatabaseCredentialRotationReceipt receipt)
        {
            _receipt = receipt;
        }

        public Task<DatabaseCredentialRotationReceipt> RotateAsync(
            string secretName,
            Guid correlationId,
            DateTimeOffset requestedAt,
            CancellationToken cancellationToken = default) =>
            Task.FromResult(_receipt);
    }
}