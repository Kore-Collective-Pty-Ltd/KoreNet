namespace Alie.Fix;

/// <summary>
/// Session parameters for one venue. Every value comes from the dealer during onboarding; none of
/// it can be chosen locally, which is why an unset field means "not onboarded" rather than
/// "use a default".
/// </summary>
public sealed record FixSessionOptions
{
    public string VenueCode { get; init; } = string.Empty;

    /// <summary>Host:port of the dealer's FIX gateway.</summary>
    public string Host { get; init; } = string.Empty;

    public int Port { get; init; }

    /// <summary>Assigned by the dealer. Ours.</summary>
    public string SenderCompId { get; init; } = string.Empty;

    /// <summary>Assigned by the dealer. Theirs.</summary>
    public string TargetCompId { get; init; } = string.Empty;

    /// <summary>Key Vault secret name holding the logon password. Never the password itself.</summary>
    public string CredentialSecretName { get; init; } = string.Empty;

    public string BeginString { get; init; } = "FIX.4.4";

    public int HeartBtInt { get; init; } = 30;

    public bool UseSsl { get; init; } = true;

    /// <summary>Where QuickFIX persists sequence numbers. Losing this forces a resend negotiation.</summary>
    public string FileStorePath { get; init; } = string.Empty;

    public string FileLogPath { get; init; } = string.Empty;

    /// <summary>How long to wait for the ExecutionReport that acknowledges an order.</summary>
    public TimeSpan AckTimeout { get; init; } = TimeSpan.FromSeconds(30);

    /// <summary>How long to wait for the session to reach logged-on after Start().</summary>
    public TimeSpan LogonTimeout { get; init; } = TimeSpan.FromSeconds(30);

    public bool IsComplete =>
        !string.IsNullOrWhiteSpace(VenueCode) &&
        !string.IsNullOrWhiteSpace(Host) &&
        Port > 0 &&
        !string.IsNullOrWhiteSpace(SenderCompId) &&
        !string.IsNullOrWhiteSpace(TargetCompId) &&
        !string.IsNullOrWhiteSpace(CredentialSecretName);

    public IReadOnlyList<string> MissingFields()
    {
        var missing = new List<string>();
        if (string.IsNullOrWhiteSpace(Host)) missing.Add("Host");
        if (Port <= 0) missing.Add("Port");
        if (string.IsNullOrWhiteSpace(SenderCompId)) missing.Add("SenderCompId");
        if (string.IsNullOrWhiteSpace(TargetCompId)) missing.Add("TargetCompId");
        if (string.IsNullOrWhiteSpace(CredentialSecretName)) missing.Add("CredentialSecretName");
        return missing;
    }
}
