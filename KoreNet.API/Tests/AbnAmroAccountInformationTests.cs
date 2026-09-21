using System.Net;
using System.Security.Cryptography;
using System.Text;
using KoreNet.API.Controllers;
using KoreNet.API.Messaging;
using KoreNet.API.Security;
using KoreNet.API.Services.AbnAmro;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class AbnAmroAccountInformationTests
{
    [Fact]
    public void Controller_HasExpectedAuthenticationBoundaries()
    {
        var controller = typeof(AbnAmroAccountInformationController);
        Assert.NotNull(controller.GetCustomAttributes(typeof(AuthorizeAttribute), true).SingleOrDefault());
        Assert.NotNull(controller.GetMethod(nameof(AbnAmroAccountInformationController.Health))!
            .GetCustomAttributes(typeof(AllowAnonymousAttribute), true).SingleOrDefault());
        Assert.NotNull(controller.GetMethod(nameof(AbnAmroAccountInformationController.CredentialStatus))!
            .GetCustomAttributes(typeof(AllowAnonymousAttribute), true).SingleOrDefault());
        var store = controller.GetMethod(nameof(AbnAmroAccountInformationController.StoreCredentials))!;
        Assert.NotNull(store.GetCustomAttributes(
            typeof(AbnAmroPortalCredentialAuthorizeAttribute), true).SingleOrDefault());
        Assert.NotNull(store.GetCustomAttributes(typeof(AllowAnonymousAttribute), true).SingleOrDefault());
    }

    [Fact]
    public async Task Controller_MissingRailFailsBeforeServiceCall()
    {
        var service = new Mock<IAbnAmroAccountInformationService>();
        var controller = new AbnAmroAccountInformationController(
            service.Object,
            Mock.Of<IAbnAmroAccountInformationCredentialsService>())
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext(),
            },
        };

        var result = await controller.Details(
            "NL12ABNA9999876523",
            null,
            CancellationToken.None);

        Assert.IsType<BadRequestObjectResult>(result);
        service.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task GetActivities_UsesReadOnlyBusinessAccountInsightContract()
    {
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.OK, "{\"accountNumber\":\"NL12ABNA9999876523\",\"activities\":{\"booked\":[]}}"));
        var service = CreateService(transport);

        var result = await service.GetActivitiesAsync(new AbnAmroAccountActivityRequest
        {
            AccountNumber = "NL12 ABNA 9999 8765 23",
            Rail = AbnAmroRail.Sandbox,
            DateFrom = new DateOnly(2026, 8, 1),
            DateTo = new DateOnly(2026, 8, 12),
            ActivityType = "booked",
            CorrelationId = "account-validation-001",
        });

        Assert.True(result.Success);
        Assert.True(result.Transmitted);
        Assert.Equal("NL12ABNA9999876523", result.AccountNumber);
        Assert.Equal(2, transport.Requests.Count);

        var token = transport.Requests[0];
        Assert.Equal(HttpMethod.Post, token.Method);
        Assert.Equal("https://auth-mtls-sandbox.abnamro.com/as/token.oauth2", token.Uri);
        Assert.Contains("scope=account%3Adetails%3Aread+account%3Abalance%3Aread+account%3Atransaction%3Aread", token.Body);
        Assert.DoesNotContain("payment%3A", token.Body, StringComparison.OrdinalIgnoreCase);

        var activities = transport.Requests[1];
        Assert.Equal(HttpMethod.Get, activities.Method);
        Assert.Equal(
            "https://api-sandbox.abnamro.com/v1/accounts/NL12ABNA9999876523/activities?dateFrom=2026-08-01&dateTo=2026-08-12&activityType=BOOKED",
            activities.Uri);
        Assert.Equal("Bearer insight-token", activities.Headers["Authorization"]);
        Assert.Equal("sandbox-api-key", activities.Headers["API-Key"]);
        Assert.Equal("account-validation-001", activities.Headers["X-Request-Id"]);
    }

    [Fact]
    public async Task GetBalances_InvalidAccountOrBalanceType_DoesNotTransmit()
    {
        var transport = new RecordingTransport();
        var service = CreateService(transport);

        var invalidAccount = await service.GetBalancesAsync(
            "not-an-iban",
            AbnAmroRail.Sandbox);
        var invalidType = await service.GetBalancesAsync(
            "NL12ABNA9999876523",
            AbnAmroRail.Sandbox,
            "AVAILABLE_BALANCE");

        Assert.False(invalidAccount.Success);
        Assert.False(invalidAccount.Transmitted);
        Assert.Contains("Dutch IBAN", invalidAccount.Error, StringComparison.Ordinal);
        Assert.False(invalidType.Success);
        Assert.False(invalidType.Transmitted);
        Assert.Contains("balanceType", invalidType.Error, StringComparison.Ordinal);
        Assert.Empty(transport.Requests);
    }

    [Fact]
    public async Task InvalidIbanChecksum_DoesNotTransmit()
    {
        var transport = new RecordingTransport();
        var service = CreateService(transport);

        var result = await service.GetDetailsAsync(
            "NL13ABNA9999876523",
            AbnAmroRail.Sandbox);

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Contains("Dutch IBAN", result.Error, StringComparison.Ordinal);
        Assert.Empty(transport.Requests);
    }

    [Fact]
    public async Task MissingCredentials_DoesNotTransmit()
    {
        var transport = new RecordingTransport();
        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        var service = new AbnAmroAccountInformationService(
            configuration,
            new StaticCredentialProvider(new AbnAmroAccountInformationCredentialSnapshot(
                null,
                null,
                AbnAmroApiCredentialResolver.DefaultSandboxBaseUrl,
                AbnAmroApiCredentialResolver.DefaultSandboxAuthUrl,
                AbnAmroAccountInformationAccessMode.Direct,
                AbnAmroAccountInformationCredentialResolver.DirectScope,
                null,
                null)),
            transport,
            Mock.Of<IEventPublisher>(),
            NullLogger<AbnAmroAccountInformationService>.Instance);

        var result = await service.GetDetailsAsync(
            "NL12ABNA9999876523",
            AbnAmroRail.Sandbox);

        Assert.False(result.Success);
        Assert.False(result.Transmitted);
        Assert.Contains("not configured", result.Error, StringComparison.OrdinalIgnoreCase);
        Assert.Empty(transport.Requests);
    }

    [Fact]
    public async Task GetBatchTransactions_UsesGetAndReturnsBankJson()
    {
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.OK, "{\"batchTransactionId\":\"GB036000001922220AP\",\"individualTransactions\":[]}"));
        var service = CreateService(transport);

        var result = await service.GetBatchTransactionsAsync(
            "NL62ABNA9999841479",
            "GB036000001922220AP",
            AbnAmroRail.Sandbox,
            nextPageKey: "page-key",
            correlationId: "batch-validation-001");

        Assert.True(result.Success);
        Assert.Equal(
            "GB036000001922220AP",
            result.BankData!.Value.GetProperty("batchTransactionId").GetString());
        Assert.Equal(HttpMethod.Get, transport.Requests[1].Method);
        Assert.EndsWith(
            "/v1/accounts/NL62ABNA9999841479/batch-transactions/GB036000001922220AP?nextPageKey=page-key",
            transport.Requests[1].Uri,
            StringComparison.Ordinal);
    }

    [Fact]
    public async Task BankFailure_IsFailClosedAndPublishesInfrastructureError()
    {
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.Forbidden, "{\"error\":\"forbidden\"}"));
        var events = new Mock<IEventPublisher>();
        var service = CreateService(transport, events.Object);

        var result = await service.GetDetailsAsync(
            "NL12ABNA9999876523",
            AbnAmroRail.Sandbox,
            "details-validation-001");

        Assert.False(result.Success);
        Assert.True(result.Transmitted);
        Assert.Null(result.BankData);
        Assert.Equal("ABN AMRO returned HTTP 403.", result.Error);
        events.Verify(publisher => publisher.PublishAsync(
            "korenet-infrastructure-errors",
            It.IsAny<object>(),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task TransientReadFailure_IsRetriedAndReturnsBankData()
    {
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.ServiceUnavailable, "{\"error\":\"temporary\"}"),
            Json(HttpStatusCode.OK, "{\"accountNumber\":\"NL12ABNA9999876523\",\"currency\":\"EUR\"}"));
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["AbnAmroAccountInformation:Retry:MaxAttempts"] = "3",
                ["AbnAmroAccountInformation:Retry:BaseDelayMilliseconds"] = "1",
            })
            .Build();
        var service = CreateService(transport, configuration: configuration);

        var result = await service.GetDetailsAsync(
            "NL12ABNA9999876523",
            AbnAmroRail.Sandbox,
            "retry-test-001");

        Assert.True(result.Success);
        Assert.Equal(3, transport.Requests.Count);
        Assert.Equal(HttpMethod.Get, transport.Requests[1].Method);
        Assert.Equal(HttpMethod.Get, transport.Requests[2].Method);
    }

    [Fact]
    public async Task ResponseForDifferentAccount_IsRejectedAndPublished()
    {
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.OK, "{\"accountNumber\":\"NL62ABNA9999841479\",\"currency\":\"EUR\"}"));
        var events = new Mock<IEventPublisher>();
        var service = CreateService(transport, events.Object);

        var result = await service.GetDetailsAsync(
            "NL12ABNA9999876523",
            AbnAmroRail.Sandbox,
            "account-mismatch-001");

        Assert.False(result.Success);
        Assert.True(result.Transmitted);
        Assert.Null(result.BankData);
        Assert.Contains("did not match", result.Error, StringComparison.Ordinal);
        events.Verify(publisher => publisher.PublishAsync(
            "korenet-infrastructure-errors",
            It.IsAny<object>(),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task FindPaymentActivity_FollowsPaginationAndReturnsHashedBankEvidence()
    {
        const string matchingRecord =
            "{\"id\":\"ABN-TXN-VALID-001\",\"amount\":1250.50,\"currency\":\"EUR\",\"bookDate\":\"2026-08-11\",\"creditDebitIndicator\":\"CRDT\",\"descriptionLines\":[\"PAYROLL VALIDATION 001\"]}";
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.OK, "{\"nextPageKey\":\"page-2\",\"activities\":{\"booked\":[{\"id\":\"OTHER\"}]}}"),
            Json(HttpStatusCode.OK, $"{{\"activities\":{{\"booked\":[{matchingRecord}]}}}}"));
        var service = CreateService(transport);

        var result = await service.FindPaymentActivityAsync(new AbnAmroPaymentActivityValidationRequest
        {
            AccountNumber = "NL12ABNA9999876523",
            Rail = AbnAmroRail.Sandbox,
            DateFrom = new DateOnly(2026, 8, 10),
            DateTo = new DateOnly(2026, 8, 12),
            Amount = 1250.50m,
            Currency = "EUR",
            BookDate = new DateOnly(2026, 8, 11),
            Reference = "PAYROLL VALIDATION 001",
            CreditDebitIndicator = "CRDT",
            CorrelationId = "validation-001",
        });

        Assert.True(result.Success);
        Assert.True(result.MatchFound);
        Assert.False(result.Ambiguous);
        Assert.Equal(1, result.MatchCount);
        Assert.Equal(2, result.PagesScanned);
        Assert.Equal(2, result.RecordsScanned);
        Assert.False(result.ProvesSettlementFinality);
        Assert.Equal("ABN-TXN-VALID-001", result.BankRecord!.Value.GetProperty("id").GetString());
        Assert.Equal(
            Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(matchingRecord))).ToLowerInvariant(),
            result.BankRecordSha256);
        Assert.Equal(3, transport.Requests.Count);
        Assert.Contains("nextPageKey=page-2", transport.Requests[2].Uri, StringComparison.Ordinal);
        Assert.Contains("dateFrom=2026-08-10", transport.Requests[2].Uri, StringComparison.Ordinal);
        Assert.Contains("dateTo=2026-08-12", transport.Requests[2].Uri, StringComparison.Ordinal);
    }

    [Fact]
    public async Task FindPaymentActivity_MultipleMatchesIsAmbiguousAndPublishesError()
    {
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.OK,
                "{\"activities\":{\"booked\":[{\"id\":\"DUPLICATE-ID\"},{\"transactionId\":\"DUPLICATE-ID\"}]}}"));
        var events = new Mock<IEventPublisher>();
        var service = CreateService(transport, events.Object);

        var result = await service.FindPaymentActivityAsync(new AbnAmroPaymentActivityValidationRequest
        {
            AccountNumber = "NL12ABNA9999876523",
            Rail = AbnAmroRail.Sandbox,
            DateFrom = new DateOnly(2026, 8, 10),
            DateTo = new DateOnly(2026, 8, 12),
            TransactionId = "DUPLICATE-ID",
        });

        Assert.False(result.Success);
        Assert.False(result.MatchFound);
        Assert.True(result.Ambiguous);
        Assert.Equal(2, result.MatchCount);
        Assert.Null(result.BankRecord);
        events.Verify(publisher => publisher.PublishAsync(
            "korenet-infrastructure-errors",
            It.IsAny<object>(),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task FindPaymentActivity_PaginationLimitFailsInsteadOfReturningFalseNegative()
    {
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.OK, "{\"nextPageKey\":\"page-2\",\"activities\":{\"booked\":[]}}"));
        var events = new Mock<IEventPublisher>();
        var service = CreateService(transport, events.Object);

        var result = await service.FindPaymentActivityAsync(new AbnAmroPaymentActivityValidationRequest
        {
            AccountNumber = "NL12ABNA9999876523",
            Rail = AbnAmroRail.Sandbox,
            DateFrom = new DateOnly(2026, 8, 10),
            DateTo = new DateOnly(2026, 8, 12),
            TransactionId = "NOT-ON-FIRST-PAGE",
            MaxPages = 1,
        });

        Assert.False(result.Success);
        Assert.False(result.MatchFound);
        Assert.Contains("evidence is incomplete", result.Error, StringComparison.Ordinal);
        events.Verify(publisher => publisher.PublishAsync(
            "korenet-infrastructure-errors",
            It.IsAny<object>(),
            It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task FindPaymentActivity_MalformedSchemaFailsClosed()
    {
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.OK, "[]"));
        var service = CreateService(transport);

        var result = await service.FindPaymentActivityAsync(new AbnAmroPaymentActivityValidationRequest
        {
            AccountNumber = "NL12ABNA9999876523",
            Rail = AbnAmroRail.Sandbox,
            DateFrom = new DateOnly(2026, 8, 10),
            DateTo = new DateOnly(2026, 8, 12),
            TransactionId = "ABN-TXN-001",
        });

        Assert.False(result.Success);
        Assert.False(result.MatchFound);
        Assert.Contains("activities.booked", result.Error, StringComparison.Ordinal);
    }

    [Fact]
    public async Task FindPaymentActivity_CompleteScanWithNoMatchReturnsNoEvidence()
    {
        var transport = new RecordingTransport(
            Json(HttpStatusCode.OK, "{\"access_token\":\"insight-token\",\"expires_in\":7199}"),
            Json(HttpStatusCode.OK, "{\"activities\":{\"booked\":[{\"id\":\"OTHER\"}]}}"));
        var service = CreateService(transport);

        var result = await service.FindPaymentActivityAsync(new AbnAmroPaymentActivityValidationRequest
        {
            AccountNumber = "NL12ABNA9999876523",
            Rail = AbnAmroRail.Sandbox,
            DateFrom = new DateOnly(2026, 8, 10),
            DateTo = new DateOnly(2026, 8, 12),
            TransactionId = "MISSING",
        });

        Assert.True(result.Success);
        Assert.False(result.MatchFound);
        Assert.Equal(0, result.MatchCount);
        Assert.Null(result.BankRecord);
        Assert.Null(result.BankRecordSha256);
    }

    private static AbnAmroAccountInformationService CreateService(
        RecordingTransport transport,
        IEventPublisher? events = null,
        IConfiguration? configuration = null)
    {
        return new AbnAmroAccountInformationService(
            configuration ?? new ConfigurationBuilder().AddInMemoryCollection().Build(),
            new StaticCredentialProvider(),
            transport,
            events ?? Mock.Of<IEventPublisher>(),
            NullLogger<AbnAmroAccountInformationService>.Instance);
    }

    private static HttpResponseMessage Json(HttpStatusCode statusCode, string body) => new(statusCode)
    {
        Content = new StringContent(body, Encoding.UTF8, "application/json"),
    };

    private sealed class StaticCredentialProvider
        : IAbnAmroAccountInformationCredentialProvider
    {
        private readonly AbnAmroAccountInformationCredentialSnapshot _snapshot;

        public StaticCredentialProvider(
            AbnAmroAccountInformationCredentialSnapshot? snapshot = null)
        {
            _snapshot = snapshot ?? new AbnAmroAccountInformationCredentialSnapshot(
                "test_client",
                "sandbox-api-key",
                AbnAmroApiCredentialResolver.DefaultSandboxBaseUrl,
                AbnAmroApiCredentialResolver.DefaultSandboxAuthUrl,
                AbnAmroAccountInformationAccessMode.Direct,
                AbnAmroAccountInformationCredentialResolver.DirectScope,
                "test-pfx",
                null);
        }

        public Task<AbnAmroAccountInformationCredentialSnapshot> GetAsync(
            AbnAmroRail rail,
            CancellationToken cancellationToken = default) =>
            Task.FromResult(_snapshot);

        public Task<string[]> StoreAsync(
            AbnAmroRail rail,
            string clientId,
            string apiKey,
            string baseUrl,
            string authUrl,
            AbnAmroAccountInformationAccessMode accessMode,
            string scope,
            string transportCertificateBase64,
            string? transportCertificatePassword,
            CancellationToken cancellationToken = default) =>
            throw new NotSupportedException();

        public void Invalidate(AbnAmroRail rail)
        {
        }
    }

    private sealed class RecordingTransport(params HttpResponseMessage[] responses) : IAbnAmroMtlsTransport
    {
        private readonly Queue<HttpResponseMessage> _responses = new(responses);

        public List<RecordedRequest> Requests { get; } = [];

        public async Task<HttpResponseMessage> SendAsync(
            AbnAmroRail rail,
            AbnAmroCredentialSnapshot credentials,
            HttpRequestMessage request,
            CancellationToken cancellationToken = default)
        {
            var headers = request.Headers.ToDictionary(
                header => header.Key,
                header => string.Join(",", header.Value),
                StringComparer.OrdinalIgnoreCase);
            Requests.Add(new RecordedRequest(
                request.Method,
                request.RequestUri!.ToString(),
                headers,
                request.Content is null
                    ? string.Empty
                    : await request.Content.ReadAsStringAsync(cancellationToken)));

            return _responses.Count > 0
                ? _responses.Dequeue()
                : throw new Xunit.Sdk.XunitException("Unexpected ABN AMRO transport call.");
        }
    }

    private sealed record RecordedRequest(
        HttpMethod Method,
        string Uri,
        Dictionary<string, string> Headers,
        string Body);
}