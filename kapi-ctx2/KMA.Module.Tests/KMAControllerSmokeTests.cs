using System.Text.Json;
using KMA.Module.Controllers;
using KMA.Module.Models;
using KMA.Module.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KMA.Module.Tests;

public class KMAControllerSmokeTests
{
    private readonly Mock<IKMAService> _kmaService = new();
    private readonly KMAController _controller;

    public KMAControllerSmokeTests()
    {
        _controller = new KMAController(NullLogger<KMAController>.Instance, _kmaService.Object)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    RequestServices = new ServiceCollection().BuildServiceProvider()
                }
            }
        };
    }

    [Fact]
    public async Task RegisterAddress_WhenUsernameMissing_ReturnsBadRequest()
    {
        var result = await _controller.RegisterAddress(new KMAAddressRegistrationRequest(), CancellationToken.None);

        var badRequest = Assert.IsType<BadRequestObjectResult>(result);
        Assert.Equal("Username is required", ToJsonElement(badRequest.Value).GetProperty("error").GetString());
    }

    [Fact]
    public async Task RegisterAddress_WhenServiceSucceeds_ReturnsRegistrationResult()
    {
        var request = new KMAAddressRegistrationRequest { Username = "alice", KoreId = "KORE-1" };
        var expected = new KMAAddressRegistrationResult
        {
            Success = true,
            KmaAddress = "$alice@kma.korenet.cloud",
            KoreId = "KORE-1"
        };

        _kmaService
            .Setup(service => service.RegisterAddressAsync(request, It.IsAny<CancellationToken>()))
            .ReturnsAsync(expected);

        var result = await _controller.RegisterAddress(request, CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = Assert.IsType<KMAAddressRegistrationResult>(ok.Value);
        Assert.True(payload.Success);
        Assert.Equal(expected.KmaAddress, payload.KmaAddress);
    }

    [Fact]
    public async Task GetTotalBalanceUsd_WhenMoneySourcesExist_ReturnsAggregatedBreakdown()
    {
        _kmaService
            .Setup(service => service.GetMoneySourcesAsync("$alice@kma.korenet.cloud", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new List<MoneySource>
            {
                new() { SourceType = "Vault", Currency = "USD", UsdValue = 10m },
                new() { SourceType = "Infinity", Currency = "USD", UsdValue = 20m },
                new() { SourceType = "Treasury", Currency = "USD", UsdValue = 30m },
                new() { SourceType = "Exchange", Currency = "BTC", UsdValue = 40m },
                new() { SourceType = "Bank", Currency = "USD", UsdValue = 50m }
            });

        var result = await _controller.GetTotalBalanceUsd("$alice@kma.korenet.cloud", CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = ToJsonElement(ok.Value);
        Assert.Equal(150m, payload.GetProperty("totalValueUsd").GetDecimal());
        Assert.Equal(10m, payload.GetProperty("vaultBalance").GetDecimal());
        Assert.Equal(20m, payload.GetProperty("infinityBalance").GetDecimal());
        Assert.Equal(30m, payload.GetProperty("treasuryBalance").GetDecimal());
        Assert.Equal(40m, payload.GetProperty("cryptoBalance").GetDecimal());
        Assert.Equal(50m, payload.GetProperty("bankBalance").GetDecimal());
        Assert.Equal("success", payload.GetProperty("status").GetString());
    }

    [Fact]
    public async Task GetTotalBalanceUsd_WhenSourceLookupFails_ReturnsDefaultResponse()
    {
        _kmaService
            .Setup(service => service.GetMoneySourcesAsync("$alice@kma.korenet.cloud", It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("downstream unavailable"));

        var result = await _controller.GetTotalBalanceUsd("$alice@kma.korenet.cloud", CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = ToJsonElement(ok.Value);
        Assert.Equal(0m, payload.GetProperty("totalValueUsd").GetDecimal());
        Assert.Equal(0, payload.GetProperty("sourceCount").GetInt32());
        Assert.Equal("default", payload.GetProperty("status").GetString());
    }

    [Fact]
    public async Task ExecuteTransfer_WhenAmountIsInvalid_ReturnsBadRequest()
    {
        var request = new KMATransferRequest
        {
            SenderKmaAddress = "$alice@kma.korenet.cloud",
            ReceiverKmaAddress = "$bob@kma.korenet.cloud",
            Amount = 0m,
            Currency = "USD"
        };

        var result = await _controller.ExecuteTransfer(request, CancellationToken.None);

        var badRequest = Assert.IsType<BadRequestObjectResult>(result);
        Assert.Equal("Amount must be greater than zero", ToJsonElement(badRequest.Value).GetProperty("error").GetString());
    }

    [Fact]
    public async Task ExecuteInfinityPull_MapsFrontendFieldsAndAddsAutoApprovalSigners()
    {
        InfinityPullRequest? captured = null;
        _kmaService
            .Setup(service => service.ExecuteInfinityPullAsync(It.IsAny<InfinityPullRequest>(), It.IsAny<CancellationToken>()))
            .Callback<InfinityPullRequest, CancellationToken>((request, _) => captured = request)
            .ReturnsAsync(new InfinityPullResult { Success = true, PullId = "PULL-1" });

        var request = new InfinityPullRequest
        {
            KmaAddress = "$alice@kma.korenet.cloud",
            SourceAccount = "INF-PRIMARY",
            Amount = 125m,
            Currency = "USD"
        };

        var result = await _controller.ExecuteInfinityPull(request, CancellationToken.None);

        Assert.IsType<OkObjectResult>(result);
        Assert.NotNull(captured);
        Assert.Equal("INF-PRIMARY", captured!.InfinityAccountId);
        Assert.Equal(2, captured.Signers.Count);
        Assert.Contains("system-auto-approval", captured.Signers);
    }

    [Fact]
    public async Task ExecuteTreasuryPull_DefaultsTreasuryAndAddsAutoApprovalSigners()
    {
        TreasuryPullRequest? captured = null;
        _kmaService
            .Setup(service => service.ExecuteTreasuryPullAsync(It.IsAny<TreasuryPullRequest>(), It.IsAny<CancellationToken>()))
            .Callback<TreasuryPullRequest, CancellationToken>((request, _) => captured = request)
            .ReturnsAsync(new TreasuryPullResult { Success = true, PullId = "TREASURY-1" });

        var request = new TreasuryPullRequest
        {
            KmaAddress = "$alice@kma.korenet.cloud",
            Amount = 250m,
            Currency = "GBP"
        };

        var result = await _controller.ExecuteTreasuryPull(request, CancellationToken.None);

        Assert.IsType<OkObjectResult>(result);
        Assert.NotNull(captured);
        Assert.Equal("BARC-TREASURY-GBP-001", captured!.TreasuryId);
        Assert.Equal(2, captured.AuthorizedSigners.Count);
        Assert.Contains("system-auto-approval", captured.AuthorizedSigners);
    }

    [Fact]
    public async Task ExecuteConversion_WhenServiceFails_ReturnsBadRequestWithConversionId()
    {
        var request = new CryptoConversionRequest
        {
            KmaAddress = "$alice@kma.korenet.cloud",
            FromCurrency = "USD",
            ToCurrency = "BTC",
            Amount = 500m
        };

        _kmaService
            .Setup(service => service.ExecuteConversionAsync(request, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new CryptoConversionResult
            {
                Success = false,
                ConversionId = "CONV-1",
                ErrorMessage = "conversion window closed"
            });

        var result = await _controller.ExecuteConversion(request, CancellationToken.None);

        var badRequest = Assert.IsType<BadRequestObjectResult>(result);
        var payload = ToJsonElement(badRequest.Value);
        Assert.Equal("conversion window closed", payload.GetProperty("error").GetString());
        Assert.Equal("CONV-1", payload.GetProperty("conversionId").GetString());
    }

    [Fact]
    public async Task GetAllFXRates_ReturnsConfiguredRates()
    {
        _kmaService
            .Setup(service => service.GetAllFXRatesAsync("USD", It.IsAny<CancellationToken>()))
            .ReturnsAsync(new List<FXRateResult>
            {
                new() { FromCurrency = "USD", ToCurrency = "ZAR", Rate = 18.4m },
                new() { FromCurrency = "USD", ToCurrency = "EUR", Rate = 0.92m }
            });

        var result = await _controller.GetAllFXRates("USD", CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = Assert.IsType<List<FXRateResult>>(ok.Value);
        Assert.Equal(2, payload.Count);
        Assert.Contains(payload, rate => rate.ToCurrency == "ZAR");
    }

    [Fact]
    public async Task VerifyCompliance_ReturnsServiceResult()
    {
        var request = new KMAComplianceRequest
        {
            SenderKmaAddress = "$alice@kma.korenet.cloud",
            ReceiverKmaAddress = "$bob@kma.korenet.cloud",
            Amount = 10m,
            Currency = "USD"
        };

        _kmaService
            .Setup(service => service.VerifyComplianceAsync(request, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new KMAComplianceResult
            {
                IsCompliant = true,
                ComplianceStatus = "APPROVED"
            });

        var result = await _controller.VerifyCompliance(request, CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = Assert.IsType<KMAComplianceResult>(ok.Value);
        Assert.True(payload.IsCompliant);
        Assert.Equal("APPROVED", payload.ComplianceStatus);
    }

    [Fact]
    public async Task GetHealth_ReturnsServiceHealthSnapshot()
    {
        _kmaService
            .Setup(service => service.GetHealthAsync(It.IsAny<CancellationToken>()))
            .ReturnsAsync(new KMAHealthStatus
            {
                IsHealthy = true,
                ModuleName = "KMA"
            });

        var result = await _controller.GetHealth(CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = Assert.IsType<KMAHealthStatus>(ok.Value);
        Assert.True(payload.IsHealthy);
        Assert.Equal("KMA", payload.ModuleName);
    }

    [Fact]
    public async Task LinkBankAccount_WhenRequestIsValid_ReturnsMaskedAccountDetails()
    {
        var request = new LinkBankAccountRequest
        {
            KmaAddress = "$alice@kma.korenet.cloud",
            BankName = "Barclays",
            AccountHolder = "Alice Example",
            AccountNumber = "1234567890",
            Currency = "GBP"
        };

        var result = await _controller.LinkBankAccount(request, CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = ToJsonElement(ok.Value);
        Assert.True(payload.GetProperty("success").GetBoolean());
        Assert.Equal("Barclays", payload.GetProperty("bankName").GetString());
        Assert.Equal("******7890", payload.GetProperty("accountNumber").GetString());
        Assert.Equal("verified", payload.GetProperty("status").GetString());
    }

    [Fact]
    public async Task InitializeOmegaState_WhenOrchestratorIsMissing_ReturnsServiceUnavailable()
    {
        _controller.ControllerContext = new ControllerContext
        {
            HttpContext = new DefaultHttpContext
            {
                RequestServices = new ServiceCollection().BuildServiceProvider()
            }
        };

        var result = await _controller.InitializeOmegaState(CancellationToken.None);

        var objectResult = Assert.IsType<ObjectResult>(result);
        Assert.Equal(StatusCodes.Status503ServiceUnavailable, objectResult.StatusCode);
        Assert.Equal("Omega orchestrator not available", ToJsonElement(objectResult.Value).GetProperty("error").GetString());
    }

    [Fact]
    public async Task PayFromHoldingVault_WhenHoldingVaultIdMissing_ReturnsBadRequest()
    {
        var request = new PayFromHoldingVaultRequest
        {
            KmaAddress = "$alice@kma.korenet.cloud",
            Amount = 50m,
            Currency = "USD"
        };

        var result = await _controller.PayFromHoldingVault(request, CancellationToken.None);

        var badRequest = Assert.IsType<BadRequestObjectResult>(result);
        Assert.Equal("Holding vault ID is required", ToJsonElement(badRequest.Value).GetProperty("error").GetString());
    }

    [Fact]
    public async Task PayToLinkedAccount_WhenLinkedAccountIdMissing_ReturnsBadRequest()
    {
        var request = new PayToLinkedAccountRequest
        {
            KmaAddress = "$alice@kma.korenet.cloud",
            Amount = 25m,
            Currency = "USD"
        };

        var result = await _controller.PayToLinkedAccount(request, CancellationToken.None);

        var badRequest = Assert.IsType<BadRequestObjectResult>(result);
        Assert.Equal("Linked account ID is required", ToJsonElement(badRequest.Value).GetProperty("error").GetString());
    }

    [Fact]
    public void GetAdminStats_ReturnsStaticDashboardSnapshot()
    {
        var result = _controller.GetAdminStats();

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = Assert.IsType<KMAAdminStats>(ok.Value);
        Assert.True(payload.TotalAddresses > 0);
        Assert.True(payload.VolumeBySource.ContainsKey("Treasury"));
    }

    [Fact]
    public void UpdateSettings_StampsLastUpdatedAndReturnsSuccessEnvelope()
    {
        var settings = new KMASettings { DefaultCurrency = "EUR" };

        var result = _controller.UpdateSettings(settings);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = ToJsonElement(ok.Value);
        Assert.True(payload.GetProperty("success").GetBoolean());
        Assert.Equal("EUR", payload.GetProperty("settings").GetProperty("DefaultCurrency").GetString());
        Assert.NotEqual(default, payload.GetProperty("settings").GetProperty("LastUpdated").GetDateTime());
    }

    [Fact]
    public async Task GetCelestialState_WhenOrchestratorMissing_ReturnsFallbackReport()
    {
        var result = await _controller.GetCelestialState("$alice@kma.korenet.cloud", CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = Assert.IsType<CelestialStateReport>(ok.Value);
        Assert.True(payload.Success);
        Assert.Equal("$alice@kma.korenet.cloud", payload.KmaAddress);
        Assert.Contains("all-lick-variants", payload.Capabilities);
    }

    [Fact]
    public async Task GenerateAllLickSignatures_WhenOrchestratorMissing_ReturnsGeneratedFallbackSignatures()
    {
        var request = new CelestialLickSignRequest
        {
            Payload = "payload",
            KoreId = "KORE-1",
            Amount = 99m,
            Currency = "USD"
        };

        var result = await _controller.GenerateAllLickSignatures(request, CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = Assert.IsType<CelestialLickSignatureResult>(ok.Value);
        Assert.True(payload.Success);
        Assert.Equal("KORE-1", payload.KoreId);
        Assert.True(payload.Signatures.Count > 0);
    }

    [Fact]
    public async Task ExecuteCelestialTransfer_WhenOrchestratorMissing_ReturnsFallbackTransfer()
    {
        var request = new CelestialTransferRequest
        {
            SenderKmaAddress = "$alice@kma.korenet.cloud",
            ReceiverKmaAddress = "$bob@kma.korenet.cloud",
            Amount = 10m,
            Currency = "USD"
        };

        var result = await _controller.ExecuteCelestialTransfer(request, CancellationToken.None);

        var ok = Assert.IsType<OkObjectResult>(result);
        var payload = Assert.IsType<CelestialTransferResult>(ok.Value);
        Assert.True(payload.Success);
        Assert.StartsWith("CTX-", payload.TransferId);
        Assert.NotNull(payload.CompletedAt);
    }

    private static JsonElement ToJsonElement(object? value)
    {
        return JsonSerializer.SerializeToElement(value, value?.GetType() ?? typeof(object));
    }
}