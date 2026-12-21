using System;
using System.Collections.Generic;
using System.Net.Http;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Rails.Module.Services;
using Xunit;

namespace Common.Fabric.Tests;

/// <summary>
/// FABRIC_DATA_GRPC_ENDPOINT is set in-cluster as bare "host:port" with no scheme, which
/// GrpcChannel.ForAddress rejects. That threw inside the RailsService constructor, so DI
/// resolution of IRailsService faulted and took down every consumer (17 Common.Fabric
/// orchestrators plus KoreNet.API).
/// </summary>
public class RailsServiceGrpcEndpointTests : IDisposable
{
    private readonly string? _originalEndpoint =
        Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT");

    private static RailsService Construct(string? grpcEndpoint)
    {
        var settings = new Dictionary<string, string?>();
        if (grpcEndpoint is not null)
        {
            settings["FabricData:GrpcEndpoint"] = grpcEndpoint;
        }

        var configuration = new ConfigurationBuilder().AddInMemoryCollection(settings).Build();

        var httpClientFactory = new Mock<IHttpClientFactory>();
        httpClientFactory.Setup(f => f.CreateClient(It.IsAny<string>())).Returns(new HttpClient());

        return new RailsService(
            NullLogger<RailsService>.Instance,
            Mock.Of<IAuditTrail>(),
            Mock.Of<IStructuredLogger>(),
            configuration,
            httpClientFactory.Object);
    }

    [Theory]
    [InlineData("fabric-data.default.svc.cluster.local:50051")] // the exact in-cluster value
    [InlineData("fabric-data:50051")]
    [InlineData("localhost:5000")]
    public void Constructor_SchemelessGrpcEndpoint_DoesNotThrow(string endpoint)
    {
        using var service = Construct(endpoint);
        Assert.NotNull(service);
    }

    [Theory]
    [InlineData("http://fabric-data.default.svc.cluster.local:50051")]
    [InlineData("https://fabric.korenet.cloud:443")]
    public void Constructor_SchemedGrpcEndpoint_StillWorks(string endpoint)
    {
        using var service = Construct(endpoint);
        Assert.NotNull(service);
    }

    [Fact]
    public void Constructor_UnparsableGrpcEndpoint_FailsSoftRatherThanFaultingDi()
    {
        // The channel is optional and never used for a call, so a bad address must not be
        // able to fault construction for every IRailsService consumer.
        using var service = Construct("http://:::not-a-valid-address:::");
        Assert.NotNull(service);
    }

    [Fact]
    public void Constructor_NoGrpcEndpointConfigured_UsesDefault()
    {
        Environment.SetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT", null);
        using var service = Construct(null);
        Assert.NotNull(service);
    }

    public void Dispose() =>
        Environment.SetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT", _originalEndpoint);
}
