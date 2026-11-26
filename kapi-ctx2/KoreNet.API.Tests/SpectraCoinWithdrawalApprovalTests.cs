using System.Net;
using System.Text;
using System.Text.Json;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Messaging;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// The SpectraCoin exchange withdrawal is a crypto send like the vault relay, so it sits behind
/// the same maker-checker gate: nothing reaches SpectraCoin unless an approval for exactly this
/// account, asset, network, amount and destination is matched and consumed first.
/// </summary>
public sealed class SpectraCoinWithdrawalApprovalTests
{
    private const string ApprovalId = "appr-spectra-1";
    private const string Account = "sc-account-01";
    private const string Destination = "TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE";
    private const string TransactionId = "KID-TX-SPECTRA-1";
    private const string WithdrawalPath = "/api/public/withdrawals/crypto";

    private readonly RecordingSpectraCoinHandler _exchange = new();
    private readonly Mock<ICryptoWithdrawalApprovalGate> _gate = new(MockBehavior.Strict);

    private static IConfiguration ExchangeConfiguration(bool withCredentials = true)
    {
        var values = new Dictionary<string, string?>
        {
            ["Blockchain:Spectrocoin:BaseUrl"] = "https://spectrocoin.test/api/public",
        };
        if (withCredentials)
        {
            values["Blockchain:Spectrocoin:ClientId"] = "test-client";
            values["Blockchain:Spectrocoin:ClientSecret"] = "test-only";
        }

        return new ConfigurationBuilder().AddInMemoryCollection(values).Build();
    }

    private SpectraCoinService Service(ICryptoWithdrawalApprovalGate? gate = null, bool withCredentials = true) =>
        new(new HttpClient(_exchange),
            NullLogger<SpectraCoinService>.Instance,
            Mock.Of<IAuditTrail>(),
            ExchangeConfiguration(withCredentials),
            gate ?? _gate.Object);

    private static KoreNet.API.Controllers.SpectraCoinController Controller(ISpectraCoinService service)
    {
        var koreIds = new Mock<IKoreIdService>();
        koreIds.Setup(k => k.GenerateKoreId(KoreIdType.Transaction)).Returns(TransactionId);
        return new KoreNet.API.Controllers.SpectraCoinController(
            NullLogger<KoreNet.API.Controllers.SpectraCoinController>.Instance,
            Mock.Of<global::Common.Fabric.Services.IUniversalLickService>(),
            Mock.Of<global::Common.Fabric.Services.IUniversalVisibilityService>(),
            Mock.Of<IAuditTrail>(),
            service,
            koreIds.Object);
    }

    private static KoreNet.API.Controllers.SpectraCoinWithdrawRequest WithdrawRequest(string? approvalId = ApprovalId) => new()
    {
        AccountId = Account,
        CurrencyCode = "USDT",
        NetworkCode = "TRC20",
        ToAddress = Destination,
        Amount = 125.5m,
        ApprovalRequestId = approvalId,
    };

    private void GateReturns(CryptoWithdrawalApprovalDecision decision, Action<CryptoWithdrawalApprovalClaim>? onClaim = null) =>
        _gate.Setup(g => g.AuthorizeAndConsumeAsync(It.IsAny<CryptoWithdrawalApprovalClaim>(), It.IsAny<CancellationToken>()))
            .Callback<CryptoWithdrawalApprovalClaim, CancellationToken>((claim, _) => onClaim?.Invoke(claim))
            .ReturnsAsync(decision);

    private static CryptoWithdrawalApprovalDecision Authorised() =>
        new(true, "APPROVED", "Maker-checker approval verified.", ApprovalId, "maker@korenet.cloud");

    private static JsonElement Body(IActionResult result) =>
        JsonSerializer.SerializeToElement(Assert.IsAssignableFrom<ObjectResult>(result).Value);

    // ── Service: the exchange is only reached through the gate ─────────────────────────────

    [Theory]
    [InlineData("APPROVAL_REQUIRED")]
    [InlineData("APPROVAL_NOT_FOUND")]
    [InlineData("APPROVAL_NOT_GRANTED")]
    [InlineData("APPROVAL_ALREADY_CONSUMED")]
    [InlineData("APPROVAL_MISMATCH")]
    [InlineData("APPROVAL_CHECKER_MISSING")]
    [InlineData("APPROVAL_CONSUME_FAILED")]
    public async Task RefusedApprovalNeverContactsSpectraCoin(string code)
    {
        GateReturns(CryptoWithdrawalApprovalDecision.Deny(code, "refused", ApprovalId));

        var refused = await Assert.ThrowsAsync<CryptoWithdrawalApprovalRefusedException>(() =>
            Service().WithdrawCryptoAsync(Account, "USDT", "TRC20", Destination, 125.5m, ApprovalId, TransactionId));

        Assert.Equal(code, refused.Decision.Code);
        Assert.Empty(_exchange.Requests);
    }

    [Fact]
    public async Task GateReceivesTheExactWithdrawalBeforeSpectraCoinIsContacted()
    {
        CryptoWithdrawalApprovalClaim? seen = null;
        var exchangeCallsAtGate = -1;
        GateReturns(
            CryptoWithdrawalApprovalDecision.Deny("APPROVAL_MISMATCH", "stop", ApprovalId),
            claim => { seen = claim; exchangeCallsAtGate = _exchange.Requests.Count; });

        await Assert.ThrowsAsync<CryptoWithdrawalApprovalRefusedException>(() =>
            Service().WithdrawCryptoAsync(Account, "usdt", " trc20 ", Destination, 125.5m, ApprovalId, TransactionId));

        Assert.NotNull(seen);
        Assert.Equal(ApprovalId, seen!.ApprovalRequestId);
        Assert.Equal(Account, seen.VaultId);
        Assert.Equal("USDT", seen.Cryptocurrency);
        Assert.Equal("TRC20", seen.Network);
        Assert.Equal(125.5m, seen.Amount);
        Assert.Equal(Destination, seen.DestinationAddress);
        Assert.Equal(TransactionId, seen.TransactionId);
        Assert.Equal(CryptoWithdrawalApprovalGate.SpectraCoinVenue, seen.Venue);
        Assert.Equal(0, exchangeCallsAtGate);
        _gate.Verify(g => g.AuthorizeAndConsumeAsync(It.IsAny<CryptoWithdrawalApprovalClaim>(), It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task AuthorisedWithdrawalCallsSpectraCoinOnceWithTheApprovedTerms()
    {
        var exchangeCallsAtGate = -1;
        GateReturns(Authorised(), _ => exchangeCallsAtGate = _exchange.Requests.Count);

        var result = await Service().WithdrawCryptoAsync(Account, "usdt", "trc20", Destination, 125.5m, ApprovalId, TransactionId);

        Assert.Equal("SC-WD-1", result.WithdrawalId);
        Assert.Equal(0, exchangeCallsAtGate);
        _gate.Verify(g => g.AuthorizeAndConsumeAsync(It.IsAny<CryptoWithdrawalApprovalClaim>(), It.IsAny<CancellationToken>()), Times.Once);

        var withdrawal = Assert.Single(_exchange.Requests, r => r.Path == WithdrawalPath);
        Assert.Equal(HttpMethod.Post, withdrawal.Method);
        using var sent = JsonDocument.Parse(withdrawal.Body);
        Assert.Equal(Account, sent.RootElement.GetProperty("accountId").GetString());
        Assert.Equal("USDT", sent.RootElement.GetProperty("currencyCode").GetString());
        Assert.Equal("TRC20", sent.RootElement.GetProperty("networkCode").GetString());
        var receiver = Assert.Single(sent.RootElement.GetProperty("receivers").EnumerateArray());
        Assert.Equal(Destination, receiver.GetProperty("address").GetString());
        Assert.Equal(125.5m, receiver.GetProperty("amount").GetDecimal());
    }

    [Fact]
    public async Task MissingExchangeCredentialsFailBeforeAnApprovalIsConsumed()
    {
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            Service(withCredentials: false).WithdrawCryptoAsync(Account, "USDT", "TRC20", Destination, 125.5m, ApprovalId, TransactionId));

        _gate.VerifyNoOtherCalls();
        Assert.Empty(_exchange.Requests);
    }

    // ── Controller: refusals are 403 with the gate's code ──────────────────────────────────

    [Fact]
    public async Task ControllerReturns403WithTheGateCodeAndSendsNothing()
    {
        GateReturns(CryptoWithdrawalApprovalDecision.Deny("APPROVAL_NOT_GRANTED", "Approval is 'Pending', not 'Approved'.", ApprovalId));

        var result = await Controller(Service()).Withdraw(WithdrawRequest(), CancellationToken.None);

        Assert.Equal(403, Assert.IsAssignableFrom<ObjectResult>(result).StatusCode);
        var body = Body(result);
        Assert.Equal("APPROVAL_NOT_GRANTED", body.GetProperty("code").GetString());
        Assert.False(body.GetProperty("fundsMoved").GetBoolean());
        Assert.Empty(_exchange.Requests);
    }

    [Fact]
    public async Task ControllerWithoutAnApprovalIdIsRefusedByTheRealGate()
    {
        var approvals = new Mock<IApprovalWorkflowService>(MockBehavior.Strict);
        var events = new Mock<IEventPublisher>();
        var gate = new CryptoWithdrawalApprovalGate(
            approvals.Object, Mock.Of<IAuditTrail>(), events.Object, NullLogger<CryptoWithdrawalApprovalGate>.Instance);

        var result = await Controller(Service(gate)).Withdraw(WithdrawRequest(approvalId: null), CancellationToken.None);

        Assert.Equal(403, Assert.IsAssignableFrom<ObjectResult>(result).StatusCode);
        Assert.Equal("APPROVAL_REQUIRED", Body(result).GetProperty("code").GetString());
        approvals.VerifyNoOtherCalls();
        events.Verify(e => e.PublishAsync(
            CryptoWithdrawalApprovalGate.ErrorTopic, It.IsAny<object>(), It.IsAny<CancellationToken>()), Times.Once);
        Assert.Empty(_exchange.Requests);
    }

    [Fact]
    public async Task ControllerSubmitsAnAuthorisedWithdrawalOnce()
    {
        CryptoWithdrawalApprovalClaim? seen = null;
        GateReturns(Authorised(), claim => seen = claim);

        var result = await Controller(Service()).Withdraw(WithdrawRequest(), CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        Assert.Equal("SC-WD-1", Body(ok).GetProperty("withdrawalId").GetString());
        Assert.Equal(TransactionId, seen!.TransactionId);
        Assert.Single(_exchange.Requests, r => r.Path == WithdrawalPath);
    }

    [Theory]
    [InlineData("", "USDT", "TRC20", Destination, 1)]
    [InlineData(Account, "", "TRC20", Destination, 1)]
    [InlineData(Account, "USDT", "", Destination, 1)]
    [InlineData(Account, "USDT", "TRC20", "", 1)]
    [InlineData(Account, "USDT", "TRC20", Destination, 0)]
    [InlineData(Account, "USDT", "TRC20", Destination, -1)]
    public async Task ControllerRejectsMalformedWithdrawalsBeforeTheGate(
        string account, string currency, string network, string destination, int amount)
    {
        var request = new KoreNet.API.Controllers.SpectraCoinWithdrawRequest
        {
            AccountId = account,
            CurrencyCode = currency,
            NetworkCode = network,
            ToAddress = destination,
            Amount = amount,
            ApprovalRequestId = ApprovalId,
        };

        var result = await Controller(Service()).Withdraw(request, CancellationToken.None);

        Assert.IsType<BadRequestObjectResult>(result);
        _gate.VerifyNoOtherCalls();
        Assert.Empty(_exchange.Requests);
    }

    // ── Gate: venue and network are part of the exact match ────────────────────────────────

    private static ApprovalRequest ApprovedSpectraCoin(string metadata) => new()
    {
        RequestId = ApprovalId,
        PaymentId = "CWD-SC-1",
        PaymentType = CryptoWithdrawalApprovalGate.PaymentType,
        Amount = 125.5m,
        Currency = "USDT",
        FromVaultId = Account,
        ToAddress = Destination,
        InitiatedBy = "maker@korenet.cloud",
        Status = ApprovalStatus.Approved,
        RequiredApprovers = new[] { DelegatedAuthorityApprovalPolicy.CheckerRole },
        RequiredApprovalCount = 1,
        Metadata = metadata,
        Votes = new[] { new ApprovalVote { VoterId = "checker@korenet.cloud", Decision = VoteDecision.Approve } },
    };

    private static CryptoWithdrawalApprovalClaim SpectraCoinClaim(string network = "TRC20", string? venue = CryptoWithdrawalApprovalGate.SpectraCoinVenue) =>
        new(ApprovalId, Account, "USDT", 125.5m, Destination, TransactionId, network, venue);

    private static (CryptoWithdrawalApprovalGate Gate, Mock<IApprovalWorkflowService> Approvals) RealGate(ApprovalRequest approval)
    {
        var approvals = new Mock<IApprovalWorkflowService>(MockBehavior.Strict);
        approvals.Setup(a => a.GetApprovalRequestAsync(ApprovalId)).ReturnsAsync(approval);
        approvals.Setup(a => a.MarkApprovalExecutedAsync(ApprovalId, It.IsAny<CancellationToken>())).ReturnsAsync(true);
        return (new CryptoWithdrawalApprovalGate(
            approvals.Object, Mock.Of<IAuditTrail>(), Mock.Of<IEventPublisher>(), NullLogger<CryptoWithdrawalApprovalGate>.Instance),
            approvals);
    }

    public static TheoryData<string, CryptoWithdrawalApprovalClaim> MismatchedVenuesAndNetworks => new()
    {
        // A vault approval (explicit or legacy metadata) cannot authorise an exchange withdrawal.
        { "{\"venue\":\"vault\",\"network\":\"TRC20\"}", SpectraCoinClaim() },
        { "{\"network\":\"TRC20\"}", SpectraCoinClaim() },
        { string.Empty, SpectraCoinClaim() },
        // An exchange approval cannot authorise a vault-relay withdrawal.
        { "{\"venue\":\"spectracoin\",\"network\":\"TRC20\"}", SpectraCoinClaim(venue: null) },
        // The approved network is bound.
        { "{\"venue\":\"spectracoin\",\"network\":\"ERC20\"}", SpectraCoinClaim() },
        { "{\"venue\":\"spectracoin\",\"network\":null}", SpectraCoinClaim() },
        { "{\"venue\":\"spectracoin\"}", SpectraCoinClaim() },
        { "{\"venue\":\"spectracoin\",\"network\":\"\"}", SpectraCoinClaim(network: "") },
        // Unreadable terms are refused, not treated as permissive.
        { "not-json", SpectraCoinClaim() },
        { "[\"spectracoin\"]", SpectraCoinClaim() },
    };

    [Theory]
    [MemberData(nameof(MismatchedVenuesAndNetworks))]
    public async Task VenueAndNetworkMustMatchTheApproval(string metadata, CryptoWithdrawalApprovalClaim claim)
    {
        var (gate, approvals) = RealGate(ApprovedSpectraCoin(metadata));

        var decision = await gate.AuthorizeAndConsumeAsync(claim);

        Assert.False(decision.Authorized);
        Assert.Equal("APPROVAL_MISMATCH", decision.Code);
        approvals.Verify(a => a.MarkApprovalExecutedAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Theory]
    [InlineData("TRC20")]
    [InlineData(" trc20 ")]
    public async Task MatchingSpectraCoinApprovalIsConsumedOnce(string network)
    {
        var (gate, approvals) = RealGate(ApprovedSpectraCoin("{\"venue\":\"spectracoin\",\"network\":\"TRC20\"}"));

        var decision = await gate.AuthorizeAndConsumeAsync(SpectraCoinClaim(network));

        Assert.True(decision.Authorized);
        approvals.Verify(a => a.MarkApprovalExecutedAsync(ApprovalId, It.IsAny<CancellationToken>()), Times.Once);
    }

    // ── Approval creation: SpectraCoin approvals record their venue and network ────────────

    private static ApprovalWorkflowService ApprovalService() =>
        new(Mock.Of<IAuditTrail>(),
            Mock.Of<global::Common.Fabric.Security.IEncryptionService>(),
            Mock.Of<global::Common.Fabric.Messaging.IMessageBus>(),
            new Microsoft.Extensions.Caching.Distributed.MemoryDistributedCache(
                Microsoft.Extensions.Options.Options.Create(
                    new Microsoft.Extensions.Caching.Memory.MemoryDistributedCacheOptions())),
            NullLogger<ApprovalWorkflowService>.Instance,
            new ConfigurationBuilder().AddInMemoryCollection(
                new Dictionary<string, string?> { ["Approvals:RecordIntegrityKey"] = "test-approval-integrity-key" }).Build());

    [Fact]
    public async Task CreatedSpectraCoinApprovalAuthorisesOnlyTheExactExchangeWithdrawal()
    {
        var service = ApprovalService();
        var created = await service.CreateCryptoWithdrawalApprovalAsync(new CryptoWithdrawalApprovalCreateRequest
        {
            Venue = "SpectraCoin",
            VaultId = Account,
            Cryptocurrency = "usdt",
            Network = " trc20 ",
            Amount = 125.5m,
            DestinationAddress = Destination,
            Reason = "test",
        }, "maker@korenet.cloud");

        Assert.Equal(ApprovalStatus.Pending, created.Status);
        Assert.Equal("USDT", created.Currency);

        // The persisted record (not the in-memory return value) is what the gate reads.
        var stored = await service.GetApprovalRequestAsync(created.RequestId);
        stored.RequestId = ApprovalId;
        stored.Status = ApprovalStatus.Approved;
        stored.Votes = new[] { new ApprovalVote { VoterId = "checker@korenet.cloud", Decision = VoteDecision.Approve } };

        var (gate, _) = RealGate(stored);
        Assert.Equal("APPROVAL_MISMATCH", (await gate.AuthorizeAndConsumeAsync(SpectraCoinClaim(network: "ERC20"))).Code);
        Assert.Equal("APPROVAL_MISMATCH", (await gate.AuthorizeAndConsumeAsync(SpectraCoinClaim(venue: null))).Code);
        Assert.True((await gate.AuthorizeAndConsumeAsync(SpectraCoinClaim())).Authorized);
    }

    [Fact]
    public async Task SpectraCoinMayApproveExchangeListedAssetsTheVaultRelayCannotSend()
    {
        var created = await ApprovalService().CreateCryptoWithdrawalApprovalAsync(new CryptoWithdrawalApprovalCreateRequest
        {
            Venue = "spectracoin",
            VaultId = Account,
            Cryptocurrency = "xrp",
            Network = "XRP",
            Amount = 10m,
            DestinationAddress = "rDestinationAddress",
        }, "maker@korenet.cloud");

        Assert.Equal("XRP", created.Currency);
    }

    [Theory]
    [InlineData("spectracoin", "USDT", null)]
    [InlineData("spectracoin", "USDT", "  ")]
    [InlineData("spectracoin", "US-DT", "TRC20")]
    [InlineData("spectracoin", "X", "TRC20")]
    [InlineData(null, "XRP", "XRP")]
    [InlineData("vault", "XRP", "XRP")]
    [InlineData("binance", "USDT", "TRC20")]
    public async Task ApprovalCreationRejectsTermsTheGateCouldNotBind(string? venue, string asset, string? network)
    {
        await Assert.ThrowsAsync<ArgumentException>(() => ApprovalService().CreateCryptoWithdrawalApprovalAsync(
            new CryptoWithdrawalApprovalCreateRequest
            {
                Venue = venue,
                VaultId = Account,
                Cryptocurrency = asset,
                Network = network,
                Amount = 10m,
                DestinationAddress = Destination,
            }, "maker@korenet.cloud"));
    }

    private sealed class RecordingSpectraCoinHandler : HttpMessageHandler
    {
        public List<(HttpMethod Method, string Path, string Body)> Requests { get; } = new();

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            var body = request.Content is null ? string.Empty : await request.Content.ReadAsStringAsync(cancellationToken);
            var path = request.RequestUri!.AbsolutePath;
            Requests.Add((request.Method, path, body));

            var json = path.EndsWith("/oauth/token", StringComparison.Ordinal)
                ? "{\"access_token\":\"test-token\",\"expires_in\":3600}"
                : "{\"withdrawalId\":\"SC-WD-1\",\"status\":\"PENDING\"}";
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(json, Encoding.UTF8, "application/json"),
            };
        }
    }
}
