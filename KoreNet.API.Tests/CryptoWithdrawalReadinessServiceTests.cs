using System.Numerics;
using KoreNet.API.Auth;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Nethereum.Hex.HexTypes;
using Nethereum.RPC.Eth.DTOs;
using Nethereum.Web3;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class CryptoWithdrawalReadinessServiceTests
{
    private const string Treasury = "0x1111111111111111111111111111111111111111";
    private const string Bridge = "0x2222222222222222222222222222222222222222";
    private const long MinimumGasWei = 10_000_000_000_000_000;

    [Theory]
    [InlineData(0L, "0x6000", "LOW", "DEPLOYED")]
    [InlineData(MinimumGasWei - 1, "0x6000", "LOW", "DEPLOYED")]
    [InlineData(0L, "0x", "LOW", "NOT_DEPLOYED")]
    [InlineData(MinimumGasWei, "0x", "SUFFICIENT", "NOT_DEPLOYED")]
    [InlineData(MinimumGasWei, "0X", "SUFFICIENT", "NOT_DEPLOYED")]
    [InlineData(MinimumGasWei, "", "SUFFICIENT", "NOT_DEPLOYED")]
    [InlineData(MinimumGasWei, " ", "SUFFICIENT", "NOT_DEPLOYED")]
    [InlineData(MinimumGasWei, null, "SUFFICIENT", "NOT_DEPLOYED")]
    public async Task AssessEthereumAsync_UnavailableDependency_BlocksReadiness(
        long balanceWei, string? code, string gasStatus, string bridgeStatus)
    {
        var web3 = CreateWeb3(balanceWei, code);

        var result = await CreateService().AssessEthereumAsync(web3.Object, Treasury, Bridge, new());

        Assert.False(result.Ready);
        Assert.False(result.Healthy);
        Assert.Equal(
            gasStatus == "LOW"
                ? "Ethereum treasury gas below required 0.01 ETH"
                : "Ethereum lock/mint bridge not deployed",
            result.Blocker);
        Assert.False(result.Checks.ContainsKey("corridor"));
        Assert.Equal(gasStatus, result.Checks["ethereum_treasury_gas"]);
        Assert.Equal(bridgeStatus, result.Checks["ethereum_lockmint_bridge"]);
        web3.VerifyAll();
    }

    [Theory]
    [InlineData(MinimumGasWei)]
    [InlineData(MinimumGasWei + 1)]
    public async Task AssessEthereumAsync_SufficientGasAndDeployedBridge_IsReady(long balanceWei)
    {
        var web3 = CreateWeb3(balanceWei, "0x6000");
        var checks = new Dictionary<string, string> { ["lock_source_balance"] = "SUFFICIENT" };

        var result = await CreateService().AssessEthereumAsync(web3.Object, Treasury, Bridge, checks);

        Assert.True(result.Ready);
        Assert.True(result.Healthy);
        Assert.Null(result.Blocker);
        Assert.Equal("READY", result.Checks["corridor"]);
        Assert.Equal("SUFFICIENT", result.Checks["lock_source_balance"]);
        web3.VerifyAll();
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public async Task AssessEthereumAsync_RpcFailure_BlocksReadiness(bool balanceFails)
    {
        var web3 = CreateWeb3(MinimumGasWei, "0x6000");
        if (balanceFails)
        {
            web3.Setup(client => client.Eth.GetBalance.SendRequestAsync(Treasury, It.IsAny<BlockParameter>(), null))
                .ThrowsAsync(new HttpRequestException("offline balance failure"));
        }
        else
        {
            web3.Setup(client => client.Eth.GetCode.SendRequestAsync(Bridge, It.IsAny<BlockParameter>(), null))
                .ThrowsAsync(new HttpRequestException("offline code failure"));
        }

        var result = await CreateService().AssessEthereumAsync(web3.Object, Treasury, Bridge, new());

        Assert.False(result.Ready);
        Assert.False(result.Healthy);
        Assert.Equal("Ethereum corridor probe failed", result.Blocker);
        Assert.StartsWith("ERROR ", result.Checks["ethereum_rpc"]);
        Assert.False(result.Checks.ContainsKey("corridor"));
    }

    private static Mock<IWeb3> CreateWeb3(long balanceWei, string? code)
    {
        var web3 = new Mock<IWeb3>(MockBehavior.Strict) { DefaultValue = DefaultValue.Mock };
        web3.Setup(client => client.Eth.GetBalance.SendRequestAsync(Treasury, It.IsAny<BlockParameter>(), null))
            .ReturnsAsync(new HexBigInteger(new BigInteger(balanceWei)));
        web3.Setup(client => client.Eth.GetCode.SendRequestAsync(Bridge, It.IsAny<BlockParameter>(), null))
            .ReturnsAsync(code!);
        return web3;
    }

    private static CryptoWithdrawalReadinessService CreateService() => new(
        new Mock<IProductionOperationalGuard>(MockBehavior.Strict).Object,
        new Mock<IHttpClientFactory>(MockBehavior.Strict).Object,
        new ConfigurationBuilder().Build(),
        NullLogger<CryptoWithdrawalReadinessService>.Instance,
        new FabricServiceTokenProvider(new ConfigurationBuilder().Build()));
}