using System.Net;
using System.Net.Sockets;
using QuickFix;
using QuickFix.Fields;

namespace Alie.Fix.Tests;

/// <summary>
/// A real FIX acceptor on loopback, standing in for the dealer. It speaks the actual protocol over
/// a socket, so the initiator is exercised end to end rather than against a mock of itself.
/// </summary>
public sealed class FakeDealerAcceptor : IApplication, IDisposable
{
    private readonly ThreadedSocketAcceptor _acceptor;
    private readonly Func<Message, SessionID, Message?> _onOrder;
    private int _orderSeq;

    public FakeDealerAcceptor(Alie.Fix.FixSessionOptions options, Func<Message, SessionID, Message?> onOrder)
    {
        Options = options;
        _onOrder = onOrder;
        var settings = Alie.Fix.FixSessionSettingsFactory.BuildAcceptor(options);
        _acceptor = new ThreadedSocketAcceptor(
            this,
            new QuickFix.Store.MemoryStoreFactory(),
            settings,
            new QuickFix.Logger.NullLogFactory(),
            new DefaultMessageFactory());
    }

    public void Start() => _acceptor.Start();

    /// <summary>The options this acceptor actually bound with, which a retry may have changed.</summary>
    public Alie.Fix.FixSessionOptions Options { get; }

    public void OnCreate(SessionID sessionID) { }
    public void OnLogon(SessionID sessionID) { }
    public void OnLogout(SessionID sessionID) { }
    public void ToAdmin(Message message, SessionID sessionID) { }
    public void FromAdmin(Message message, SessionID sessionID) { }
    public void ToApp(Message message, SessionID sessionID) { }

    public void FromApp(Message message, SessionID sessionID)
    {
        var reply = _onOrder(message, sessionID);
        if (reply is not null) Session.SendToTarget(reply, sessionID);
    }

    public int NextOrderId() => Interlocked.Increment(ref _orderSeq);

    /// <summary>
    /// Binding port 0 and releasing it leaves a window where another test can take the port before
    /// the acceptor binds it, which aborts the run rather than failing a test. Retry across a few
    /// candidates so a lost race costs a retry instead of the suite.
    /// </summary>
    public static FakeDealerAcceptor StartOnFreePort(
        Func<int, Alie.Fix.FixSessionOptions> optionsForPort,
        Func<Message, SessionID, Message?> onOrder,
        int attempts = 5)
    {
        for (var attempt = 1; ; attempt++)
        {
            var options = optionsForPort(FreePort());
            FakeDealerAcceptor? acceptor = null;
            try
            {
                acceptor = new FakeDealerAcceptor(options, onOrder);
                acceptor.Start();
                return acceptor;
            }
            catch (Exception ex) when (attempt < attempts && IsPortUnavailable(ex))
            {
                acceptor?.Dispose();
            }
        }
    }

    private static bool IsPortUnavailable(Exception ex)
    {
        for (var e = ex; e is not null; e = e.InnerException)
            if (e is SocketException se &&
                se.SocketErrorCode is SocketError.AddressAlreadyInUse or SocketError.AccessDenied)
                return true;
        return false;
    }

    public static int FreePort()
    {
        var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var port = ((IPEndPoint)listener.LocalEndpoint).Port;
        listener.Stop();
        return port;
    }

    public void Dispose()
    {
        try { _acceptor.Stop(true); } catch { /* shutting down */ }
        _acceptor.Dispose();
    }
}
