using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using SniffSniff.Module.Services;
using Xunit;

namespace SniffSniff.Module.Tests;

public class TraceChainVerifierTests
{
    private readonly Mock<ITraceStore> _store = new();
    private readonly Mock<IMessageBus> _bus = new();

    private TraceChainVerifier Verifier()
    {
        var services = new ServiceCollection().AddSingleton(_bus.Object).BuildServiceProvider();
        return new TraceChainVerifier(_store.Object, services.GetRequiredService<IServiceScopeFactory>(),
            new ConfigurationBuilder().Build(), NullLogger<TraceChainVerifier>.Instance);
    }

    [Fact]
    public async Task Broken_chain_is_published_as_critical()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(true);
        _store.Setup(s => s.VerifyChainAsync(null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TraceChainVerification(false, 4, 5, "chain truncated"));

        var result = await Verifier().RunOnceAsync(CancellationToken.None);

        Assert.False(result!.Valid);
        _bus.Verify(b => b.PublishAsync<It.IsAnyType>(SniffSniffService.ErrorTopic, It.IsAny<It.IsAnyType>()), Times.Once);
    }

    [Fact]
    public async Task Valid_chain_publishes_nothing()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(true);
        _store.Setup(s => s.VerifyChainAsync(null, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TraceChainVerification(true, 4, null, null));

        await Verifier().RunOnceAsync(CancellationToken.None);

        _bus.Verify(b => b.PublishAsync<It.IsAnyType>(It.IsAny<string>(), It.IsAny<It.IsAnyType>()), Times.Never);
    }

    [Fact]
    public async Task Verification_error_is_published()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(true);
        _store.Setup(s => s.VerifyChainAsync(null, It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("db down"));

        Assert.Null(await Verifier().RunOnceAsync(CancellationToken.None));
        _bus.Verify(b => b.PublishAsync<It.IsAnyType>(SniffSniffService.ErrorTopic, It.IsAny<It.IsAnyType>()), Times.Once);
    }
}
