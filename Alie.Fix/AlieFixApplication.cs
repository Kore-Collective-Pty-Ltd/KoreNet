using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;
using QuickFix;
using QuickFix.Fields;
using Common.Fabric.ALIE.Venues;

namespace Alie.Fix;

/// <summary>
/// QuickFIX callback surface for one venue session. FIX is message-driven while the venue adapter
/// is request/response, so an order parks a completion source under its ClOrdID and the inbound
/// ExecutionReport resolves it.
/// </summary>
public sealed class AlieFixApplication : IApplication
{
    private readonly FixSessionOptions _options;
    private readonly Func<string, string?> _credentialResolver;
    private readonly ILogger _logger;

    private readonly ConcurrentDictionary<string, TaskCompletionSource<AlieVenueOrderAck>> _pending = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, string> _venueOrderIdByClOrdId = new(StringComparer.Ordinal);

    /// <summary>FIX 4.4 requires Symbol and Side on a cancel, and the adapter is only handed an
    /// order id, so the working order's own values are kept to avoid inventing them.</summary>
    private readonly ConcurrentDictionary<string, (string Symbol, char Side)> _workingOrders = new(StringComparer.Ordinal);

    private volatile SessionID? _sessionId;
    private volatile bool _loggedOn;

    private readonly TaskCompletionSource<bool> _logonSignal =
        new(TaskCreationOptions.RunContinuationsAsynchronously);

    public AlieFixApplication(FixSessionOptions options, Func<string, string?> credentialResolver, ILogger logger)
    {
        _options = options ?? throw new ArgumentNullException(nameof(options));
        _credentialResolver = credentialResolver ?? throw new ArgumentNullException(nameof(credentialResolver));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public bool IsLoggedOn => _loggedOn;

    public SessionID? SessionId => _sessionId;

    public Task<bool> WaitForLogonAsync(TimeSpan timeout, CancellationToken ct = default)
        => _logonSignal.Task.WaitAsync(timeout, ct).ContinueWith(
            t => t.Status == TaskStatus.RanToCompletion && t.Result,
            CancellationToken.None,
            TaskContinuationOptions.ExecuteSynchronously,
            TaskScheduler.Default);

    public void OnCreate(SessionID sessionID) => _sessionId = sessionID;

    public void OnLogon(SessionID sessionID)
    {
        _sessionId = sessionID;
        _loggedOn = true;
        _logonSignal.TrySetResult(true);
        _logger.LogInformation("FIX session logged on. venue={Venue} session={Session}", _options.VenueCode, sessionID);
    }

    public void OnLogout(SessionID sessionID)
    {
        _loggedOn = false;
        _logger.LogWarning("FIX session logged out. venue={Venue} session={Session}", _options.VenueCode, sessionID);

        // An order awaiting an ExecutionReport across a logout has an unknown outcome. Saying so is
        // the only safe answer: the dealer may still have worked it.
        foreach (var clOrdId in _pending.Keys.ToArray())
        {
            if (_pending.TryRemove(clOrdId, out var tcs))
            {
                tcs.TrySetResult(new AlieVenueOrderAck
                {
                    Accepted = false,
                    Status = "UNKNOWN",
                    RejectReason = "Session logged out before an ExecutionReport arrived; order state is unknown and must be reconciled with the venue."
                });
            }
        }
    }

    public void ToAdmin(Message message, SessionID sessionID)
    {
        if (message.Header.GetString(Tags.MsgType) != MsgType.LOGON) return;

        var password = _credentialResolver(_options.CredentialSecretName);
        if (!string.IsNullOrEmpty(password))
            message.SetField(new Password(password));

        message.SetField(new HeartBtInt(_options.HeartBtInt));
    }

    public void FromAdmin(Message message, SessionID sessionID)
    {
        if (message.Header.GetString(Tags.MsgType) != MsgType.LOGOUT) return;

        var text = message.IsSetField(Tags.Text) ? message.GetString(Tags.Text) : "(no reason given)";
        _logger.LogWarning("FIX logout from venue {Venue}: {Text}", _options.VenueCode, text);
    }

    public void ToApp(Message message, SessionID sessionID) { }

    public void FromApp(Message message, SessionID sessionID)
    {
        var msgType = message.Header.GetString(Tags.MsgType);
        switch (msgType)
        {
            case MsgType.EXECUTION_REPORT:
                HandleExecutionReport(message);
                break;
            case MsgType.ORDER_CANCEL_REJECT:
                HandleCancelReject(message);
                break;
            default:
                _logger.LogDebug("Unhandled FIX app message {MsgType} from {Venue}", msgType, _options.VenueCode);
                break;
        }
    }

    public TaskCompletionSource<AlieVenueOrderAck> Register(string clOrdId)
    {
        var tcs = new TaskCompletionSource<AlieVenueOrderAck>(TaskCreationOptions.RunContinuationsAsynchronously);
        if (!_pending.TryAdd(clOrdId, tcs))
            throw new InvalidOperationException($"ClOrdID '{clOrdId}' is already in flight; reusing one would make two orders indistinguishable.");
        return tcs;
    }

    public void Unregister(string clOrdId) => _pending.TryRemove(clOrdId, out _);

    public bool TryGetVenueOrderId(string clOrdId, out string venueOrderId)
        => _venueOrderIdByClOrdId.TryGetValue(clOrdId, out venueOrderId!);

    public void RecordWorkingOrder(string clOrdId, string symbol, char side)
        => _workingOrders[clOrdId] = (symbol, side);

    /// <summary>Resolves a cancel target by venue order id or by our own ClOrdID.</summary>
    public bool TryResolveWorkingOrder(string orderKey, out string symbol, out char side)
    {
        if (_workingOrders.TryGetValue(orderKey, out var direct))
        {
            (symbol, side) = direct;
            return true;
        }

        foreach (var pair in _venueOrderIdByClOrdId)
        {
            if (!string.Equals(pair.Value, orderKey, StringComparison.Ordinal)) continue;
            if (_workingOrders.TryGetValue(pair.Key, out var viaVenueId))
            {
                (symbol, side) = viaVenueId;
                return true;
            }
        }

        symbol = string.Empty;
        side = '\0';
        return false;
    }

    /// <summary>Maps a venue order id back to the ClOrdID we sent, for OrigClOrdID on a cancel.</summary>
    public bool TryResolveOrigClOrdId(string orderKey, out string origClOrdId)
    {
        if (_workingOrders.ContainsKey(orderKey))
        {
            origClOrdId = orderKey;
            return true;
        }

        foreach (var pair in _venueOrderIdByClOrdId)
        {
            if (string.Equals(pair.Value, orderKey, StringComparison.Ordinal))
            {
                origClOrdId = pair.Key;
                return true;
            }
        }

        origClOrdId = string.Empty;
        return false;
    }

    private void HandleExecutionReport(Message message)
    {
        var clOrdId = message.IsSetField(Tags.ClOrdID) ? message.GetString(Tags.ClOrdID) : null;
        if (string.IsNullOrEmpty(clOrdId)) return;

        var venueOrderId = message.IsSetField(Tags.OrderID) ? message.GetString(Tags.OrderID) : string.Empty;
        if (!string.IsNullOrEmpty(venueOrderId))
            _venueOrderIdByClOrdId[clOrdId] = venueOrderId;

        var execType = message.IsSetField(Tags.ExecType) ? message.GetChar(Tags.ExecType) : '\0';
        var ordStatus = message.IsSetField(Tags.OrdStatus) ? message.GetChar(Tags.OrdStatus) : '\0';
        var cumQty = message.IsSetField(Tags.CumQty) ? message.GetDecimal(Tags.CumQty) : 0m;
        var avgPx = message.IsSetField(Tags.AvgPx) ? message.GetDecimal(Tags.AvgPx) : 0m;
        var text = message.IsSetField(Tags.Text) ? message.GetString(Tags.Text) : null;

        var rejected = execType == ExecType.REJECTED || ordStatus == OrdStatus.REJECTED;

        var ack = new AlieVenueOrderAck
        {
            Accepted = !rejected,
            VenueOrderId = venueOrderId,
            Status = MapStatus(execType, ordStatus),
            FilledNotional = (double)cumQty,
            AveragePrice = (double)avgPx,
            RejectReason = rejected ? (text ?? "Rejected by venue with no reason text.") : null
        };

        // Only the first report completes the request. Later fills are session events, not a second
        // answer to the same call.
        if (_pending.TryRemove(clOrdId, out var tcs))
            tcs.TrySetResult(ack);
        else
            _logger.LogInformation(
                "ExecutionReport for {ClOrdId} arrived with no caller waiting (status={Status}); recorded for reconciliation.",
                clOrdId, ack.Status);
    }

    private void HandleCancelReject(Message message)
    {
        var clOrdId = message.IsSetField(Tags.ClOrdID) ? message.GetString(Tags.ClOrdID) : null;
        if (string.IsNullOrEmpty(clOrdId)) return;

        var text = message.IsSetField(Tags.Text) ? message.GetString(Tags.Text) : "Cancel rejected by venue.";

        if (_pending.TryRemove(clOrdId, out var tcs))
            tcs.TrySetResult(new AlieVenueOrderAck { Accepted = false, Status = "CANCEL_REJECTED", RejectReason = text });
    }

    private static string MapStatus(char execType, char ordStatus) => execType switch
    {
        ExecType.NEW => "NEW",
        ExecType.PARTIAL_FILL => "PARTIALLY_FILLED",
        ExecType.FILL => "FILLED",
        ExecType.TRADE => ordStatus == OrdStatus.FILLED ? "FILLED" : "PARTIALLY_FILLED",
        ExecType.CANCELED => "CANCELLED",
        ExecType.REJECTED => "REJECTED",
        ExecType.EXPIRED => "EXPIRED",
        ExecType.PENDING_NEW => "PENDING_NEW",
        ExecType.PENDING_CANCEL => "PENDING_CANCEL",
        _ => ordStatus switch
        {
            OrdStatus.NEW => "NEW",
            OrdStatus.PARTIALLY_FILLED => "PARTIALLY_FILLED",
            OrdStatus.FILLED => "FILLED",
            OrdStatus.CANCELED => "CANCELLED",
            OrdStatus.REJECTED => "REJECTED",
            _ => "UNKNOWN"
        }
    };
}
