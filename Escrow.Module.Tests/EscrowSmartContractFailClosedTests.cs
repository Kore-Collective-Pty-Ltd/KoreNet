using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading.Tasks;
using Escrow.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Escrow.Module.Tests;

/// <summary>
/// Integration-style test: exercises the real HTTP path of the escrow smart-contract
/// orchestrator against an unreachable KoreChain node and asserts it fails closed
/// (throws) rather than fabricating a confirmed on-chain transaction.
/// </summary>
public class EscrowSmartContractFailClosedTests
{
    private const string EnvVar = "KORECHAIN_NODE_URL";

    [Fact]
    public async Task ExecuteEscrowContract_FailsClosed_WhenBlockchainUnreachable()
    {
        var previous = Environment.GetEnvironmentVariable(EnvVar);
        // Unroutable endpoint => the real POST gets a connection-refused HttpRequestException.
        Environment.SetEnvironmentVariable(EnvVar, "http://127.0.0.1:1");
        try
        {
            var factory = new Mock<IHttpClientFactory>();
            factory.Setup(f => f.CreateClient(It.IsAny<string>()))
                .Returns(() => new HttpClient { Timeout = TimeSpan.FromSeconds(5) });

            var svc = new SmartContractOrchestratorService(
                NullLogger<SmartContractOrchestratorService>.Instance, factory.Object);

            var request = new SmartContractRequest(
                OrchestrationId: "ORCH-TEST-1",
                ContractType: "escrow",
                Parameters: new Dictionary<string, object>(),
                ExecutionMode: "production");

            await Assert.ThrowsAsync<InvalidOperationException>(() => svc.ExecuteEscrowContractAsync(request));
        }
        finally
        {
            Environment.SetEnvironmentVariable(EnvVar, previous);
        }
    }

    [Fact]
    public void Constructor_FailsClosed_WhenNodeUrlMissing()
    {
        var previous = Environment.GetEnvironmentVariable(EnvVar);
        Environment.SetEnvironmentVariable(EnvVar, null);
        try
        {
            var factory = new Mock<IHttpClientFactory>();
            factory.Setup(f => f.CreateClient(It.IsAny<string>())).Returns(() => new HttpClient());

            Assert.Throws<InvalidOperationException>(() =>
                new SmartContractOrchestratorService(
                    NullLogger<SmartContractOrchestratorService>.Instance, factory.Object));
        }
        finally
        {
            Environment.SetEnvironmentVariable(EnvVar, previous);
        }
    }
}
