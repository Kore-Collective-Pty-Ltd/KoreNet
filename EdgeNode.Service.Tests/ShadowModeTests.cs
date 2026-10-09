using Azure.Core;
using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using KoreNet.EdgeNode.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace KoreNet.EdgeNode.Tests;

public sealed class ShadowModeTests
{
    [Fact]
    public async Task CompliantTransactionIsPolicyBlockedWithoutCentralAck()
    {
        var compliance = new Mock<IComplianceEngine>();
        compliance.Setup(service => service.ValidateTransactionAsync(It.IsAny<TransactionRelayRequest>()))
            .ReturnsAsync(new ComplianceResult
            {
                Passed = true,
                SarbStatus = "PASS",
                PopiaStatus = "PASS",
                AmlStatus = "PASS",
                ValidatedAt = DateTimeOffset.UtcNow,
                ValidatorNodeId = "edge-fnb"
            });

        var sovereignty = new Mock<IDataSovereigntyGuard>();
        sovereignty.Setup(service => service.ValidateDataFlowAsync(
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<Dictionary<string, string>>()))
            .ReturnsAsync(true);

        var router = new Mock<IJurisdictionRouter>();
        router.Setup(service => service.RouteTransaction(It.IsAny<TransactionRelayRequest>()))
            .Returns(new RoutingDecision
            {
                TransactionId = "tx-1",
                SelectedCorridor = "ZA-DOMESTIC",
                SelectedRail = "OBSERVATION",
                EntryNode = "southafricanorth",
                ExitNode = "southafricanorth",
                SourceJurisdiction = "ZA",
                DestinationJurisdiction = "ZA",
                JurisdictionCompliant = true,
                Reason = "observation-only validation",
                DecidedAt = DateTimeOffset.UtcNow
            });
        var auditStore = new Mock<IObservationAuditStore>();
        auditStore.Setup(store => store.AppendTransactionObservationAsync(
                It.IsAny<TransactionRelayRequest>(),
                It.IsAny<TransactionRelayResponse>(),
                It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);

        var service = new TransactionRelayService(
            compliance.Object,
            sovereignty.Object,
            router.Object,
            auditStore.Object,
            Options.Create(new BankConfiguration
            {
                Code = "FNB",
                Name = "First National Bank",
                SwiftBic = "FIRNZAJJ",
                SarbLicense = "verified-reference",
                Tier = "premium"
            }),
            Options.Create(new EdgeNodeConfiguration
            {
                CentralCluster = new CentralClusterConfig
                {
                    Endpoint = "https://api.korenet.cloud",
                    GrpcEndpoint = "grpc.korenet.cloud:443",
                    TunnelType = "private-network"
                },
                TransactionRelay = new TransactionRelayConfig(),
                DataSovereignty = new DataSovereigntyConfig()
            }),
            NullLogger<TransactionRelayService>.Instance);

        var request = new TransactionRelayRequest
        {
            TransactionId = "tx-1",
            SourceBank = "FIRNZAJJ",
            DestinationBank = "SBZAZAJJ",
            Amount = 1m,
            Currency = "ZAR",
            Uetr = "11111111-1111-4111-8111-111111111111",
            Trn = "NON-VALUE-TEST",
            Timestamp = DateTimeOffset.UtcNow
        };
        var result = await service.RelayTransactionAsync(request);

        Assert.Equal("POLICY_BLOCKED", result.Status);
        Assert.Null(result.CentralClusterAck);
        Assert.Equal(0, service.GetMetrics().TotalRelayed);
        auditStore.Verify(store => store.AppendTransactionObservationAsync(
            It.Is<TransactionRelayRequest>(request => request.TransactionId == "tx-1"),
            It.Is<TransactionRelayResponse>(response => response.Status == "POLICY_BLOCKED"),
            It.IsAny<CancellationToken>()), Times.Once);

        auditStore.Setup(store => store.AppendTransactionObservationAsync(
                It.IsAny<TransactionRelayRequest>(),
                It.IsAny<TransactionRelayResponse>(),
                It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("postgres unavailable"));

        var persistenceFailure = await service.RelayTransactionAsync(request with
        {
            TransactionId = "tx-2"
        });

        Assert.Equal("AUDIT_PERSISTENCE_FAILED", persistenceFailure.Status);
        Assert.Null(persistenceFailure.CentralClusterAck);
    }

    [Fact]
    public async Task DatabaseReadinessFailsWhenConfigurationIsMissing()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        var credential = new Mock<TokenCredential>();
        var connectionFactory = new EntraPostgresConnectionFactory(
            configuration, credential.Object);
        var healthCheck = new DatabaseHealthCheck(connectionFactory);

        var result = await healthCheck.CheckHealthAsync(new HealthCheckContext());

        Assert.Equal(HealthStatus.Unhealthy, result.Status);
        Assert.Contains("not configured", result.Description, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task DatabaseReadinessRejectsNonAzurePostgresHostBeforeCredentialUse()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["KoreDb:Provider"] = "postgres",
                ["DB_HOST"] = "sql-korenet-edge-fnb.database.windows.net",
                ["DB_NAME"] = "edge_ledger_fnb",
                ["DB_USERNAME"] = "edge-fnb-observer"
            })
            .Build();
        var credential = new Mock<TokenCredential>();
        var connectionFactory = new EntraPostgresConnectionFactory(
            configuration, credential.Object);
        var healthCheck = new DatabaseHealthCheck(connectionFactory);

        var result = await healthCheck.CheckHealthAsync(new HealthCheckContext());

        Assert.Equal(HealthStatus.Unhealthy, result.Status);
        Assert.Contains("Azure Database for PostgreSQL", result.Description);
        credential.VerifyNoOtherCalls();
    }
}
