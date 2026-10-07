namespace KoreSwiftNet.Module.Services;

public sealed record SwiftNetReadinessState(
    bool Ready,
    bool EscalationEnabled,
    bool PersistenceConfigured,
    bool SignerConfigured,
    bool StatusRequestGateEnabled,
    bool StatusRequestEndpointConfigured,
    bool MessageTypeSupported,
    IReadOnlyList<string> Reasons);

public static class SwiftNetReadiness
{
    public static SwiftNetReadinessState Evaluate(IConfiguration configuration)
    {
        var escalationEnabled = configuration.GetValue(
            $"{SwiftConfirmationEscalationOptions.SectionName}:Enabled",
            true);
        var messageType = configuration[
            $"{SwiftConfirmationEscalationOptions.SectionName}:MessageType"] ?? "MT199";
        var messageTypeSupported = string.Equals(messageType, "MT199", StringComparison.OrdinalIgnoreCase)
            || messageType.Replace(".", string.Empty).StartsWith("pacs028", StringComparison.OrdinalIgnoreCase);
        var persistenceConfigured = !string.IsNullOrWhiteSpace(
            ResolvePersistenceConnectionString(configuration));
        var signerConfigured = !string.IsNullOrWhiteSpace(configuration["LICK:HmacKey"])
            || !string.IsNullOrWhiteSpace(configuration["KORE_LICK_HMAC_KEY"])
            || !string.IsNullOrWhiteSpace(configuration["Lick:HmacKey"]);
        var statusRequestGateEnabled = ReadBooleanSetting(
            configuration,
            "SWIFT_STATUS_REQUEST_OUTBOUND",
            "SwiftNet:StatusRequestOutbound");
        var endpointConfigured = !string.IsNullOrWhiteSpace(
            configuration["SWIFT_STATUS_REQUEST_ENDPOINT"]
            ?? configuration["SWIFT_NETWORK_ENDPOINT"]
            ?? configuration["SwiftNet:Endpoint"]);

        var reasons = new List<string>();
        if (escalationEnabled && !persistenceConfigured)
        {
            reasons.Add("canonical persistence is not configured");
        }
        if (escalationEnabled && !signerConfigured)
        {
            reasons.Add("LICK HMAC key is not configured");
        }
        if (escalationEnabled && !messageTypeSupported)
        {
            reasons.Add("confirmation escalation message type is unsupported");
        }
        if (statusRequestGateEnabled && !endpointConfigured)
        {
            reasons.Add("status-request outbound is enabled without an endpoint");
        }

        return new SwiftNetReadinessState(
            reasons.Count == 0,
            escalationEnabled,
            persistenceConfigured,
            signerConfigured,
            statusRequestGateEnabled,
            endpointConfigured,
            messageTypeSupported,
            reasons);
    }

    public static string? ResolvePersistenceConnectionString(IConfiguration configuration)
    {
        return FirstConfigured(
            configuration["KORENET_SQL_CONNECTION_STRING"],
            configuration["AZURE_SQL_CONNECTION_STRING"],
            configuration["ConnectionStrings:FabricSqlDb"],
            configuration["ConnectionStrings:KoreNetDbSqlServer"],
            configuration["KORENET_PG_CONNECTION_STRING"],
            configuration["POSTGRES_CONNECTION_STRING"],
            configuration["ConnectionStrings:PostgresConnection"],
            configuration["AZURE_POSTGRESQL_CONNECTION_STRING"],
            configuration["DATABASE_CONNECTION_STRING"]);
    }

    private static bool ReadBooleanSetting(
        IConfiguration configuration,
        string environmentKey,
        string configurationKey)
    {
        var value = configuration[environmentKey];
        if (!string.IsNullOrWhiteSpace(value))
        {
            return value is "1" or "true" or "TRUE" or "yes" or "on";
        }

        return configuration.GetValue<bool>(configurationKey);
    }

    private static string? FirstConfigured(params string?[] values)
    {
        return values.FirstOrDefault(value => !string.IsNullOrWhiteSpace(value));
    }
}