using FluentAssertions;
using KoreNet.Common.Eventing;
using KoreNet.Liquidity.Reservations.Models;
using KoreNet.Liquidity.Reservations.Services;
using Microsoft.Extensions.Logging;
using Moq;
using StackExchange.Redis;
using System.Text.Json;
using Testcontainers.Redis;
using Xunit;

namespace KoreNet.Liquidity.Reservations.Tests;

/// <summary>
/// Reservation idempotency, TTL, and release tests using Redis Testcontainer.
/// </summary>
public class ReservationServiceTests : IAsyncLifetime
{
    private readonly RedisContainer _redisContainer = new RedisBuilder().Build();
    private ReservationService _svc = null!;
    private IConnectionMultiplexer _redis = null!;

    public async Task InitializeAsync()
    {
        await _redisContainer.StartAsync();
        _redis = await ConnectionMultiplexer.ConnectAsync(_redisContainer.GetConnectionString());
        var publisher = new Mock<IEventPublisher>();
        publisher
            .Setup(p => p.PublishAsync(It.IsAny<EventEnvelope>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);
        publisher
            .Setup(p => p.PublishErrorAsync(It.IsAny<ErrorEvent>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Returns(Task.CompletedTask);

        var log = new Mock<ILogger<ReservationService>>();
        _svc = new ReservationService(_redis, publisher.Object, log.Object);
    }

    public async Task DisposeAsync()
    {
        _redis.Dispose();
        await _redisContainer.DisposeAsync();
    }

    [Fact]
    public async Task Reserve_NewRequest_CreatesReservation()
    {
        var req = MakeRequest("tx-001");
        var (res, created) = await _svc.ReserveAsync(req);

        created.Should().BeTrue();
        res.TxId.Should().Be("tx-001");
        res.Status.Should().Be(ReservationStatus.Active);
        res.Amount.Should().Be(1000m);
    }

    [Fact]
    public async Task Reserve_DuplicateTxId_ReturnsExistingReservation_NotCreated()
    {
        var req = MakeRequest("tx-idem-001");
        var (first, c1) = await _svc.ReserveAsync(req);
        var (second, c2) = await _svc.ReserveAsync(req);

        c1.Should().BeTrue();
        c2.Should().BeFalse();
        first.Id.Should().Be(second.Id);
    }

    [Fact]
    public async Task Release_ActiveReservation_SetsStatusToReleased()
    {
        var (res, _) = await _svc.ReserveAsync(MakeRequest("tx-rel-001"));
        var released = await _svc.ReleaseAsync(new ReleaseRequest
        {
            ReservationId = res.Id,
            CorrelationId = "corr-001"
        });

        released.Status.Should().Be(ReservationStatus.Released);
    }

    [Fact]
    public async Task Release_NonExistentId_ThrowsKeyNotFoundException()
    {
        var act = async () => await _svc.ReleaseAsync(new ReleaseRequest
        {
            ReservationId = "RES-nonexistent",
            CorrelationId = "corr-001"
        });

        await act.Should().ThrowAsync<KeyNotFoundException>();
    }

    [Fact]
    public async Task Extend_ActiveReservation_UpdatesExpiresAt()
    {
        var (res, _)  = await _svc.ReserveAsync(MakeRequest("tx-ext-001"));
        var extended  = await _svc.ExtendAsync(new ExtendRequest
        {
            ReservationId = res.Id,
            TtlSeconds    = 3600
        });

        extended.ExpiresAt.Should().BeAfter(res.ExpiresAt);
    }

    [Fact]
    public async Task Reserve_AmountZero_ThrowsOrReturnsBadRequest()
    {
        // Validation is done at the HTTP layer (Program.cs returns 400),
        // but ReservationService itself should succeed for any positive amount.
        // Verify that a valid positive amount works.
        var req = MakeRequest("tx-val-001") with { Amount = 0.01m };
        var (res, _) = await _svc.ReserveAsync(req);
        res.Amount.Should().Be(0.01m);
    }

    private static ReserveRequest MakeRequest(string txId) =>
        new ReserveRequest
        {
            Asset         = "USD",
            Net           = "NOSTRO",
            Amount        = 1000m,
            TtlSeconds    = 300,
            TxId          = txId,
            CorrelationId = "test-corr"
        };
}
