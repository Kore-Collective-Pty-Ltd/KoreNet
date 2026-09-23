using Microsoft.Extensions.Logging.Abstractions;
using QuickFix;
using QuickFix.Fields;
using Xunit;
using Common.Fabric.ALIE.Venues;

namespace Alie.Fix.Tests;

/// <summary>
/// Drives the adapter against a real FIX acceptor over loopback. These assert protocol behaviour,
/// not that a mock was called: every message crosses a socket and is parsed by QuickFIX.
/// </summary>
public sealed class FixVenueAdapterConformanceTests
{
    // QuickFIX registers sessions in a process-wide table keyed by SessionID, so tests running in
    // parallel with the same CompIDs would resolve each other's sessions. Unique identities per
    // test keep them isolated.
    private static FixSessionOptions Options(int port)
    {
        var id = Guid.NewGuid().ToString("N")[..8].ToUpperInvariant();
        return new FixSessionOptions
        {
            VenueCode = $"TESTDEALER{id}",
            Host = "127.0.0.1",
            Port = port,
            SenderCompId = $"KORENET{id}",
            TargetCompId = $"DEALER{id}",
            CredentialSecretName = "kv-test-secret",
            HeartBtInt = 5,
            UseSsl = false,
            LogonTimeout = TimeSpan.FromSeconds(20),
            AckTimeout = TimeSpan.FromSeconds(10),
            FileStorePath = Path.Combine(Path.GetTempPath(), "alie-fix-test", Guid.NewGuid().ToString("N"))
        };
    }

    private static AlieVenueOrder Order(string execId = "EXE-TEST-0001", string counterparty = "JPMORGAN") => new()
    {
        ExecutionId = execId,
        ObjectiveId = "OBJ-1",
        DecisionId = "DEC-1",
        Instrument = "US-TBILL-3M",
        Side = "Buy",
        Notional = 1_000_000,
        TimeInForce = "IOC",
        ExecutingCounterparty = counterparty,
        ClientOrderId = execId
    };

    private static QuickFix.FIX44.ExecutionReport BuildReport(
        Message order, int seq, char execType, char ordStatus, decimal cumQty, decimal avgPx, string? text = null)
    {
        var clOrdId = order.GetString(Tags.ClOrdID);
        var symbol = order.GetString(Tags.Symbol);
        var side = order.GetChar(Tags.Side);

        var report = new QuickFix.FIX44.ExecutionReport(
            new OrderID($"VENUE-{seq}"),
            new ExecID($"EXEC-{seq}"),
            new ExecType(execType),
            new OrdStatus(ordStatus),
            new Symbol(symbol),
            new Side(side),
            new LeavesQty(0),
            new CumQty(cumQty),
            new AvgPx(avgPx));

        report.Set(new ClOrdID(clOrdId));
        if (text is not null) report.Set(new Text(text));
        return report;
    }

    [Fact]
    public async Task Logs_on_and_fills_a_real_order_over_the_wire()
    {
        var options = Options(FakeDealerAcceptor.FreePort());

        using var dealer = new FakeDealerAcceptor(options, (msg, _) =>
        {
            if (msg.Header.GetString(Tags.MsgType) != MsgType.NEWORDERSINGLE) return null;
            return BuildReport(msg, 1, ExecType.FILL, OrdStatus.FILLED, 1_000_000m, 99.25m);
        });
        dealer.Start();

        using var adapter = new FixVenueAdapter(options, AlieVenueKind.Dealer, _ => "pw", NullLogger<FixVenueAdapter>.Instance);

        Assert.True(await adapter.ConnectAsync(), "initiator did not reach logged-on against the acceptor");

        var ack = await adapter.SubmitOrderAsync(Order());

        Assert.True(ack.Accepted);
        Assert.Equal("FILLED", ack.Status);
        Assert.Equal("VENUE-1", ack.VenueOrderId);
        Assert.Equal(1_000_000d, ack.FilledNotional);
        Assert.Equal(99.25d, ack.AveragePrice);
    }

    [Fact]
    public async Task A_venue_rejection_is_surfaced_as_a_rejection_not_a_fill()
    {
        var options = Options(FakeDealerAcceptor.FreePort());

        using var dealer = new FakeDealerAcceptor(options, (msg, _) =>
        {
            if (msg.Header.GetString(Tags.MsgType) != MsgType.NEWORDERSINGLE) return null;
            return BuildReport(msg, 7, ExecType.REJECTED, OrdStatus.REJECTED, 0m, 0m, "Credit limit exceeded at dealer");
        });
        dealer.Start();

        using var adapter = new FixVenueAdapter(options, AlieVenueKind.Dealer, _ => "pw", NullLogger<FixVenueAdapter>.Instance);
        Assert.True(await adapter.ConnectAsync());

        var ack = await adapter.SubmitOrderAsync(Order("EXE-TEST-0002"));

        Assert.False(ack.Accepted);
        Assert.Equal("REJECTED", ack.Status);
        Assert.Equal("Credit limit exceeded at dealer", ack.RejectReason);
        Assert.Equal(0d, ack.FilledNotional);
    }

    /// <summary>
    /// The case that matters most: a silent venue must not read as success. An order that was sent
    /// and never acknowledged is live until proven otherwise.
    /// </summary>
    [Fact]
    public async Task A_silent_venue_yields_UNKNOWN_rather_than_a_fabricated_outcome()
    {
        var options = Options(FakeDealerAcceptor.FreePort());
        var slow = options with { AckTimeout = TimeSpan.FromSeconds(2) };

        using var dealer = new FakeDealerAcceptor(slow, (_, _) => null);
        dealer.Start();

        using var adapter = new FixVenueAdapter(slow, AlieVenueKind.Dealer, _ => "pw", NullLogger<FixVenueAdapter>.Instance);
        Assert.True(await adapter.ConnectAsync());

        var ack = await adapter.SubmitOrderAsync(Order("EXE-TEST-0003"));

        Assert.False(ack.Accepted);
        Assert.Equal("UNKNOWN", ack.Status);
        Assert.Contains("reconciled", ack.RejectReason!, StringComparison.OrdinalIgnoreCase);
        Assert.DoesNotContain("REJECT", ack.Status, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task A_partial_fill_reports_the_filled_amount_not_the_requested_amount()
    {
        var options = Options(FakeDealerAcceptor.FreePort());

        using var dealer = new FakeDealerAcceptor(options, (msg, _) =>
        {
            if (msg.Header.GetString(Tags.MsgType) != MsgType.NEWORDERSINGLE) return null;
            return BuildReport(msg, 3, ExecType.PARTIAL_FILL, OrdStatus.PARTIALLY_FILLED, 250_000m, 99.10m);
        });
        dealer.Start();

        using var adapter = new FixVenueAdapter(options, AlieVenueKind.Dealer, _ => "pw", NullLogger<FixVenueAdapter>.Instance);
        Assert.True(await adapter.ConnectAsync());

        var ack = await adapter.SubmitOrderAsync(Order("EXE-TEST-0004"));

        Assert.True(ack.Accepted);
        Assert.Equal("PARTIALLY_FILLED", ack.Status);
        Assert.Equal(250_000d, ack.FilledNotional);
    }

    [Fact]
    public async Task An_order_is_refused_when_the_session_is_not_logged_on()
    {
        // Nothing listening on this port, so no session can establish.
        var options = Options(FakeDealerAcceptor.FreePort()) with { LogonTimeout = TimeSpan.FromSeconds(2) };
        using var adapter = new FixVenueAdapter(options, AlieVenueKind.Dealer, _ => "pw", NullLogger<FixVenueAdapter>.Instance);

        Assert.False(await adapter.ConnectAsync());

        var ex = await Assert.ThrowsAsync<AlieVenueNotConnectedException>(() => adapter.SubmitOrderAsync(Order("EXE-TEST-0005")));
        Assert.Contains("not logged on", ex.Message, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public async Task An_unonboarded_venue_refuses_before_opening_a_socket()
    {
        var options = new FixSessionOptions { VenueCode = "NOTONBOARDED" };
        using var adapter = new FixVenueAdapter(options, AlieVenueKind.Dealer, _ => null, NullLogger<FixVenueAdapter>.Instance);

        Assert.False(adapter.IsConfigured);

        var ex = await Assert.ThrowsAsync<AlieVenueNotConnectedException>(() => adapter.SubmitOrderAsync(Order("EXE-TEST-0006")));
        Assert.Contains("Host", ex.Message, StringComparison.Ordinal);
        Assert.Contains("SenderCompId", ex.Message, StringComparison.Ordinal);
    }

    [Fact]
    public async Task A_platform_order_without_a_named_dealer_never_reaches_the_wire()
    {
        var options = Options(FakeDealerAcceptor.FreePort());
        var reachedWire = false;

        using var dealer = new FakeDealerAcceptor(options, (_, _) => { reachedWire = true; return null; });
        dealer.Start();

        using var adapter = new FixVenueAdapter(options, AlieVenueKind.Platform, _ => "pw", NullLogger<FixVenueAdapter>.Instance);
        Assert.True(await adapter.ConnectAsync());

        var order = Order("EXE-TEST-0007", counterparty: "");
        await Assert.ThrowsAsync<InvalidOperationException>(() => adapter.SubmitOrderAsync(order));

        Assert.False(reachedWire, "a platform order with no named counterparty was transmitted");
    }

    [Fact]
    public async Task Health_reports_logged_on_only_when_a_session_actually_exists()
    {
        var options = Options(FakeDealerAcceptor.FreePort());

        using var dealer = new FakeDealerAcceptor(options, (_, _) => null);
        dealer.Start();

        using var adapter = new FixVenueAdapter(options, AlieVenueKind.Dealer, _ => "pw", NullLogger<FixVenueAdapter>.Instance);

        var before = await adapter.HealthCheckAsync();
        Assert.False(before.Healthy);

        Assert.True(await adapter.ConnectAsync());

        var after = await adapter.HealthCheckAsync();
        Assert.True(after.Healthy);
        Assert.Contains("KORENET", after.Detail!, StringComparison.Ordinal);
    }

    [Fact]
    public async Task Cancelling_an_order_this_session_never_saw_is_refused_rather_than_guessed()
    {
        var options = Options(FakeDealerAcceptor.FreePort());

        using var dealer = new FakeDealerAcceptor(options, (_, _) => null);
        dealer.Start();

        using var adapter = new FixVenueAdapter(options, AlieVenueKind.Dealer, _ => "pw", NullLogger<FixVenueAdapter>.Instance);
        Assert.True(await adapter.ConnectAsync());

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(() => adapter.CancelOrderAsync("VENUE-NEVER-SEEN"));
        Assert.Contains("not in this session's working set", ex.Message, StringComparison.Ordinal);
    }
}
