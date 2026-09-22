using QuickFix;

namespace Alie.Fix;

/// <summary>Turns venue options into the QuickFIX settings the engine expects.</summary>
public static class FixSessionSettingsFactory
{
    public static SessionSettings Build(FixSessionOptions options)
    {
        ArgumentNullException.ThrowIfNull(options);

        var store = string.IsNullOrWhiteSpace(options.FileStorePath)
            ? Path.Combine(Path.GetTempPath(), "alie-fix", options.VenueCode, "store")
            : options.FileStorePath;
        var log = string.IsNullOrWhiteSpace(options.FileLogPath)
            ? Path.Combine(Path.GetTempPath(), "alie-fix", options.VenueCode, "log")
            : options.FileLogPath;

        Directory.CreateDirectory(store);
        Directory.CreateDirectory(log);

        var settings = new SessionSettings();
        settings.Set(CommonSettings(options, store, log, "initiator"));

        var sessionId = new SessionID(options.BeginString, options.SenderCompId, options.TargetCompId);
        var session = CommonSettings(options, store, log, "initiator");
        session.SetString("SocketConnectHost", options.Host);
        session.SetLong("SocketConnectPort", options.Port);
        settings.Set(sessionId, session);

        return settings;
    }

    /// <summary>Acceptor side, used by the conformance tests to stand up a counterparty.</summary>
    public static SessionSettings BuildAcceptor(FixSessionOptions options)
    {
        ArgumentNullException.ThrowIfNull(options);

        var store = Path.Combine(Path.GetTempPath(), "alie-fix-acceptor", options.VenueCode, Guid.NewGuid().ToString("N"), "store");
        var log = Path.Combine(Path.GetTempPath(), "alie-fix-acceptor", options.VenueCode, "log");
        Directory.CreateDirectory(store);
        Directory.CreateDirectory(log);

        var settings = new SessionSettings();
        settings.Set(CommonSettings(options, store, log, "acceptor"));

        // Mirrored: the acceptor's sender is the initiator's target.
        var sessionId = new SessionID(options.BeginString, options.TargetCompId, options.SenderCompId);
        var session = CommonSettings(options, store, log, "acceptor");
        session.SetLong("SocketAcceptPort", options.Port);
        settings.Set(sessionId, session);

        return settings;
    }

    private static SettingsDictionary CommonSettings(FixSessionOptions options, string store, string log, string connectionType)
    {
        var isAcceptor = connectionType == "acceptor";
        var d = new SettingsDictionary();
        d.SetString("ConnectionType", connectionType);
        d.SetString("BeginString", options.BeginString);
        d.SetString("SenderCompID", isAcceptor ? options.TargetCompId : options.SenderCompId);
        d.SetString("TargetCompID", isAcceptor ? options.SenderCompId : options.TargetCompId);
        d.SetLong("HeartBtInt", options.HeartBtInt);
        d.SetLong("ReconnectInterval", 5);
        d.SetString("FileStorePath", store);
        d.SetString("FileLogPath", log);
        d.SetString("StartTime", "00:00:00");
        d.SetString("EndTime", "00:00:00");
        d.SetBool("UseDataDictionary", true);
        d.SetBool("ValidateUserDefinedFields", false);
        d.SetBool("ResetOnLogon", true);
        d.SetBool("SocketNodelay", true);
        if (!isAcceptor)
            d.SetBool("SocketUseSSL", options.UseSsl);
        return d;
    }
}
