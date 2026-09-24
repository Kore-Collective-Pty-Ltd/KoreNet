using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Connectors;
using FluentAssertions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using System.Globalization;
using System.Net;
using Xunit;

namespace KORS.GoLive.Module.Tests;

public class CoreBankingReadEvidenceTests
{
    private static readonly string[] AmountFilterVendors =
    {
        "FIS", "Finacle", "Fiserv", "Flexcube", "Hogan", "Mambu", "SAPBanking", "Temenos"
    };

    private static readonly string[] LimitOnlyVendors =
    {
        "Avaloq", "Backbase", "Bantotal", "Finastra", "Nucleus", "OFSS", "Silverlake", "TCSBaNCS"
    };

    public static IEnumerable<object[]> CollectionPayloads()
    {
        foreach (var vendor in AmountFilterVendors.Concat(LimitOnlyVendors))
        {
            yield return new object[] { vendor, "null", false };
            yield return new object[] { vendor, " \r\nnull\t", false };
            yield return new object[] { vendor, "[]", true };
        }
    }

    public static IEnumerable<object[]> AmountFilterCases()
    {
        var amounts = new (string? Minimum, string? Maximum)[]
        {
            ("1234.5600", "1234567890.1234567890123456789"),
            ("0.0000000000000000000000000001", "79228162514264337593543950335"),
            ("-79228162514264337593543950335", "0"),
            ("0", null),
            (null, "100.0100"),
            (null, null)
        };

        foreach (var vendor in AmountFilterVendors)
        foreach (var culture in new[] { "en-US", "fr-FR", "de-DE" })
        foreach (var amount in amounts)
            yield return new object[] { vendor, culture, amount.Minimum!, amount.Maximum! };
    }

    public static IEnumerable<object[]> LimitOnlyCases()
        => LimitOnlyVendors.Select(vendor => new object[] { vendor });

    [Theory]
    [MemberData(nameof(CollectionPayloads))]
    public async Task DiscoveryDistinguishesNullFromEmptyArray(string vendor, string body, bool expectedSuccess)
    {
        using var handler = new ProviderHandler(body);
        using var client = new HttpClient(handler);
        var connector = CreateConnector(vendor, client);

        var result = await connector.DiscoverAccountsAsync(new AccountDiscoveryRequest("TEST-INSTITUTION"));

        result.Success.Should().Be(expectedSuccess);
        result.Accounts.Should().BeEmpty();
        result.TotalCount.Should().Be(0);
        result.ContinuationToken.Should().BeNull();
        result.ErrorMessage.Should().Be(expectedSuccess ? null : "Account discovery response was null; expected an array.");
        handler.Requests.Should().ContainSingle().Which.AbsolutePath.Should().Be("/api/v1/accounts/discover");
    }

    [Theory]
    [MemberData(nameof(CollectionPayloads))]
    public async Task TransactionsDistinguishNullFromEmptyArray(string vendor, string body, bool expectedSuccess)
    {
        using var handler = new ProviderHandler(body);
        using var client = new HttpClient(handler);
        var connector = CreateConnector(vendor, client);

        var result = await connector.RetrieveTransactionsAsync(new TransactionRetrievalRequest(
            "ACCOUNT-1", new DateTime(2026, 9, 1), new DateTime(2026, 9, 12)));

        result.Success.Should().Be(expectedSuccess);
        result.Transactions.Should().BeEmpty();
        result.TotalCount.Should().Be(0);
        result.ContinuationToken.Should().BeNull();
        result.ErrorMessage.Should().Be(expectedSuccess ? null : "Transaction response was null; expected an array.");
        handler.Requests.Should().ContainSingle().Which.AbsolutePath.Should().Be("/api/v1/accounts/ACCOUNT-1/transactions");
    }

    [Theory]
    [MemberData(nameof(CollectionPayloads))]
    public async Task ArtifactsDistinguishNullFromEmptyArray(string vendor, string body, bool expectedSuccess)
    {
        using var handler = new ProviderHandler(body);
        using var client = new HttpClient(handler);
        var connector = CreateConnector(vendor, client);

        var result = await connector.RetrieveArtifactsAsync(new ArtifactRetrievalRequest("TX-1", "CREDIT_ADVICE"));

        result.Success.Should().Be(expectedSuccess);
        result.Artifacts.Should().BeEmpty();
        result.ErrorMessage.Should().Be(expectedSuccess ? null : "Artifact response was null; expected an array.");
        handler.Requests.Should().ContainSingle().Which.PathAndQuery.Should()
            .Be("/api/v1/transactions/TX-1/artifacts?type=CREDIT_ADVICE");
    }

    [Theory]
    [MemberData(nameof(AmountFilterCases))]
    public async Task ExistingAmountFiltersUseExactInvariantDecimals(
        string vendor, string cultureName, string? minimum, string? maximum)
    {
        var originalCulture = CultureInfo.CurrentCulture;
        try
        {
            CultureInfo.CurrentCulture = CultureInfo.GetCultureInfo(cultureName);
            using var handler = new ProviderHandler("[]");
            using var client = new HttpClient(handler);
            var connector = CreateConnector(vendor, client);

            var result = await connector.RetrieveTransactionsAsync(new TransactionRetrievalRequest(
                "ACCOUNT-1", new DateTime(2026, 9, 1), new DateTime(2026, 9, 12),
                Currency: "USD",
                MinAmount: minimum is null ? null : decimal.Parse(minimum, CultureInfo.InvariantCulture),
                MaxAmount: maximum is null ? null : decimal.Parse(maximum, CultureInfo.InvariantCulture),
                Reference: "ref & + /?#%", MaxResults: 17, ContinuationToken: "next/+?&=%"));

            var expected = "/api/v1/accounts/ACCOUNT-1/transactions?fromDate=2026-09-01&toDate=2026-09-12&currency=USD";
            if (minimum is not null) expected += $"&minAmount={minimum}";
            if (maximum is not null) expected += $"&maxAmount={maximum}";
            expected += "&reference=ref%20%26%20%2B%20%2F%3F%23%25&maxResults=17";
            if (vendor == "Flexcube") expected += "&continuationToken=next%2F%2B%3F%26%3D%25";

            result.Success.Should().BeTrue();
            handler.Requests.Should().ContainSingle().Which.PathAndQuery.Should().Be(expected);
        }
        finally
        {
            CultureInfo.CurrentCulture = originalCulture;
        }
    }

    [Theory]
    [MemberData(nameof(LimitOnlyCases))]
    public async Task LimitOnlyWrappersKeepTheirExistingQueryContract(string vendor)
    {
        using var handler = new ProviderHandler("[]");
        using var client = new HttpClient(handler);
        var connector = CreateConnector(vendor, client);

        var result = await connector.RetrieveTransactionsAsync(new TransactionRetrievalRequest(
            "ACCOUNT-1", new DateTime(2026, 9, 1), new DateTime(2026, 9, 12),
            MinAmount: 1.23m, MaxAmount: 4.56m, MaxResults: 17));

        result.Success.Should().BeTrue();
        handler.Requests.Should().ContainSingle().Which.PathAndQuery.Should()
            .Be("/api/v1/accounts/ACCOUNT-1/transactions?from=2026-09-01&to=2026-09-12&limit=17");
    }

    private sealed class ProviderHandler(string body) : HttpMessageHandler
    {
        public List<Uri> Requests { get; } = new();

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            request.Method.Should().Be(HttpMethod.Get);
            request.RequestUri.Should().NotBeNull();
            Requests.Add(request.RequestUri!);
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent(body)
            });
        }
    }

    private static ICoreBankingConnector CreateConnector(string vendor, HttpClient client)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new[]
        {
            new KeyValuePair<string, string?>($"CoreBanking:{vendor}:GatewayUrl", "https://provider.example.invalid")
        }).Build();
        var audit = Mock.Of<IAuditTrail>();
        var signer = Mock.Of<ILickSigner>();

        return vendor switch
        {
            "Avaloq" => new AvaloqConnector(NullLogger<AvaloqConnector>.Instance, audit, signer, client, config),
            "Backbase" => new BackbaseConnector(NullLogger<BackbaseConnector>.Instance, audit, signer, client, config),
            "Bantotal" => new BantotalConnector(NullLogger<BantotalConnector>.Instance, audit, signer, client, config),
            "FIS" => new FISConnector(NullLogger<FISConnector>.Instance, audit, signer, client, config),
            "Finacle" => new FinacleConnector(NullLogger<FinacleConnector>.Instance, audit, signer, client, config),
            "Finastra" => new FinastraConnector(NullLogger<FinastraConnector>.Instance, audit, signer, client, config),
            "Fiserv" => new FiservConnector(NullLogger<FiservConnector>.Instance, audit, signer, client, config),
            "Flexcube" => new FlexcubeConnector(NullLogger<FlexcubeConnector>.Instance, audit, signer, client, config),
            "Hogan" => new HoganConnector(NullLogger<HoganConnector>.Instance, audit, signer, client, config),
            "Mambu" => new MambuConnector(NullLogger<MambuConnector>.Instance, audit, signer, client, config),
            "Nucleus" => new NucleusConnector(NullLogger<NucleusConnector>.Instance, audit, signer, client, config),
            "OFSS" => new OFSSConnector(NullLogger<OFSSConnector>.Instance, audit, signer, client, config),
            "SAPBanking" => new SAPBankingConnector(NullLogger<SAPBankingConnector>.Instance, audit, signer, client, config),
            "Silverlake" => new SilverlakeConnector(NullLogger<SilverlakeConnector>.Instance, audit, signer, client, config),
            "TCSBaNCS" => new TCSBaNCSConnector(NullLogger<TCSBaNCSConnector>.Instance, audit, signer, client, config),
            "Temenos" => new TemenosConnector(NullLogger<TemenosConnector>.Instance, audit, signer, client, config),
            _ => throw new ArgumentOutOfRangeException(nameof(vendor), vendor, "Unknown connector implementation.")
        };
    }
}