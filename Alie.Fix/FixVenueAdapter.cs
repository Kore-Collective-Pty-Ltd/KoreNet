using Microsoft.Extensions.Logging;
using QuickFix;
using QuickFix.Fields;
using QuickFix.Transport;
using Common.Fabric.ALIE.Venues;

namespace Alie.Fix;

/// <summary>
/// A venue reached over a real FIX 4.4 session. Refuses rather than queues: an order accepted
/// locally while the session is down looks successful to the caller and does not exist at the
/// dealer.
/// </summary>
public sealed class FixVenueAdapter : IAlieVenueAdapter, IDisposable
{
    private readonly FixSessionOptions _options;
    private readonly AlieFixApplication _application;
    private readonly ILogger<FixVenueAdapter> _logger;
    private readonly SemaphoreSlim _startGate = new(1, 1);

    private SocketInitiator? _initiator;
    private bool _disposed;

    public FixVenueAdapter(
        FixSessionOptions options,
        AlieVenueKind kind,
        Func<string, string?> credentialResolver,
        ILogger<FixVenueAdapter> logger)
    {
        _options = options ?? throw new ArgumentNullException(nameof(options));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        Kind = kind;
        _application = new AlieFixApplication(options, credentialResolver, logger);
    }

    public string VenueCode => _options.VenueCode;

    public AlieVenueKind Kind { get; }

    public bool IsConfigured => _options.IsComplete;

    public bool IsLoggedOn => _application.IsLoggedOn;

    /// <summary>Starts the initiator and waits for logon. Idempotent.</summary>
    public async Task<bool> ConnectAsync(CancellationToken ct = default)
    {
        if (!IsConfigured)
            throw new AlieVenueNotConnectedException(VenueCode,
                $"not onboarded. Missing: {string.Join(", ", _options.MissingFields())}.");

        await _startGate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            if (_application.IsLoggedOn) return true;

            if (_initiator is null)
            {
                var settings = FixSessionSettingsFactory.Build(_options);
                var storeFactory = new QuickFix.Store.FileStoreFactory(settings);
                var logFactory = new QuickFix.Logger.FileLogFactory(settings);
                _initiator = new SocketInitiator(_application, storeFactory, settings, logFactory, new DefaultMessageFactory());
            }

            if (!_initiator.IsStopped) { /* already started; fall through to the logon wait */ }
            else _initiator.Start();

            return await _application.WaitForLogonAsync(_options.LogonTimeout, ct).ConfigureAwait(false);
        }
        finally
        {
            _startGate.Release();
        }
    }

    public async Task<AlieVenueHealth> HealthCheckAsync(CancellationToken ct = default)
    {
        if (!IsConfigured)
            return new AlieVenueHealth(false, VenueCode,
                $"Not onboarded. Missing: {string.Join(", ", _options.MissingFields())}.");

        if (_application.IsLoggedOn)
            return new AlieVenueHealth(true, VenueCode, $"Logged on as {_options.SenderCompId} to {_options.TargetCompId}.");

        // Configured but not logged on is a real operational state, not a health pass.
        return await Task.FromResult(new AlieVenueHealth(false, VenueCode,
            "Configured but not logged on. Orders are refused until the session establishes.")).ConfigureAwait(false);
    }

    public async Task<AlieVenueOrderAck> SubmitOrderAsync(AlieVenueOrder order, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(order);

        if (Kind == AlieVenueKind.Platform && string.IsNullOrWhiteSpace(order.ExecutingCounterparty))
            throw new InvalidOperationException(
                $"Venue '{VenueCode}' is a multi-dealer platform; the order must name the executing counterparty the PEP approved credit against.");

        if (!IsConfigured)
            throw new AlieVenueNotConnectedException(VenueCode,
                $"not onboarded. Missing: {string.Join(", ", _options.MissingFields())}.");

        if (!_application.IsLoggedOn)
            throw new AlieVenueNotConnectedException(VenueCode,
                "session is not logged on; the order was not sent.");

        var sessionId = _application.SessionId
            ?? throw new AlieVenueNotConnectedException(VenueCode, "session id is unavailable despite a logged-on session.");

        var clOrdId = string.IsNullOrWhiteSpace(order.ClientOrderId) ? order.ExecutionId : order.ClientOrderId;
        var message = BuildNewOrderSingle(order, clOrdId);
        _application.RecordWorkingOrder(clOrdId, order.Instrument, message.Side.getValue());

        var tcs = _application.Register(clOrdId);
        try
        {
            if (!Session.SendToTarget(message, sessionId))
                throw new AlieVenueNotConnectedException(VenueCode, "QuickFIX refused to send; the session is not writable.");

            return await tcs.Task.WaitAsync(_options.AckTimeout, ct).ConfigureAwait(false);
        }
        catch (TimeoutException)
        {
            // Sent but unacknowledged. Reporting a rejection here would be a lie -- the dealer may
            // be working it.
            _application.Unregister(clOrdId);
            return new AlieVenueOrderAck
            {
                Accepted = false,
                Status = "UNKNOWN",
                RejectReason = $"No ExecutionReport within {_options.AckTimeout.TotalSeconds:N0}s. The order may be live at the venue and must be reconciled, not resent."
            };
        }
        catch
        {
            _application.Unregister(clOrdId);
            throw;
        }
    }

    public async Task<AlieVenueOrderAck> CancelOrderAsync(string venueOrderId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(venueOrderId))
            throw new ArgumentException("venueOrderId is required.", nameof(venueOrderId));

        if (!_application.IsLoggedOn)
            throw new AlieVenueNotConnectedException(VenueCode, "session is not logged on; the cancel was not sent.");

        var sessionId = _application.SessionId
            ?? throw new AlieVenueNotConnectedException(VenueCode, "session id is unavailable despite a logged-on session.");

        var cancelClOrdId = $"C-{Guid.NewGuid():N}"[..20];

        // A cancel needs the working order's own Symbol/Side. Inventing them produces a message the
        // venue rejects while the original order stays live, which is worse than refusing here.
        if (!_application.TryResolveWorkingOrder(venueOrderId, out var symbol, out var side) ||
            !_application.TryResolveOrigClOrdId(venueOrderId, out var origClOrdId))
            throw new InvalidOperationException(
                $"Order '{venueOrderId}' is not in this session's working set, so its Symbol and OrigClOrdID are unknown. " +
                "Cancel it through the venue's own channel and reconcile, rather than sending a guessed cancel.");

        var cancel = new QuickFix.FIX44.OrderCancelRequest(
            new OrigClOrdID(origClOrdId),
            new ClOrdID(cancelClOrdId),
            new Symbol(symbol),
            new Side(side),
            new TransactTime(DateTime.UtcNow));
        cancel.Set(new OrderID(venueOrderId));

        var tcs = _application.Register(cancelClOrdId);
        try
        {
            if (!Session.SendToTarget(cancel, sessionId))
                throw new AlieVenueNotConnectedException(VenueCode, "QuickFIX refused to send the cancel.");

            return await tcs.Task.WaitAsync(_options.AckTimeout, ct).ConfigureAwait(false);
        }
        catch (TimeoutException)
        {
            _application.Unregister(cancelClOrdId);
            return new AlieVenueOrderAck
            {
                Accepted = false,
                Status = "UNKNOWN",
                RejectReason = $"No response to the cancel within {_options.AckTimeout.TotalSeconds:N0}s; the original order may still be live."
            };
        }
        catch
        {
            _application.Unregister(cancelClOrdId);
            throw;
        }
    }

    private QuickFix.FIX44.NewOrderSingle BuildNewOrderSingle(AlieVenueOrder order, string clOrdId)
    {
        var side = order.Side.Equals("Sell", StringComparison.OrdinalIgnoreCase) ? Side.SELL : Side.BUY;

        var message = new QuickFix.FIX44.NewOrderSingle(
            new ClOrdID(clOrdId),
            new Symbol(order.Instrument),
            new Side(side),
            new TransactTime(DateTime.UtcNow),
            new OrdType(OrdType.LIMIT));

        message.Set(new OrderQty((decimal)order.Notional));
        message.Set(new TimeInForce(MapTimeInForce(order.TimeInForce)));

        // Tag 448 lives inside the Parties component, not at message level. Setting it bare
        // produces a message a dictionary-validating counterparty rejects outright.
        if (!string.IsNullOrWhiteSpace(order.ExecutingCounterparty))
        {
            var party = new QuickFix.FIX44.NewOrderSingle.NoPartyIDsGroup();
            party.Set(new PartyID(order.ExecutingCounterparty));
            party.Set(new PartyIDSource(PartyIDSource.PROPRIETARY_CUSTOM_CODE));
            party.Set(new PartyRole(PartyRole.EXECUTING_FIRM));
            message.AddGroup(party);
        }

        return message;
    }

    private static char MapTimeInForce(string tif) => tif?.ToUpperInvariant() switch
    {
        "IOC" or "TIME_IN_FORCE_IOC" => TimeInForce.IMMEDIATE_OR_CANCEL,
        "FOK" or "TIME_IN_FORCE_FOK" => TimeInForce.FILL_OR_KILL,
        "GTC" or "TIME_IN_FORCE_GTC" => TimeInForce.GOOD_TILL_CANCEL,
        "GTD" or "TIME_IN_FORCE_GTD" => TimeInForce.GOOD_TILL_DATE,
        _ => TimeInForce.IMMEDIATE_OR_CANCEL
    };

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        try { _initiator?.Stop(); } catch (Exception ex) { _logger.LogWarning(ex, "Error stopping FIX initiator for {Venue}", VenueCode); }
        _initiator?.Dispose();
        _startGate.Dispose();
    }
}
