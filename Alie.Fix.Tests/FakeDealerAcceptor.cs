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
