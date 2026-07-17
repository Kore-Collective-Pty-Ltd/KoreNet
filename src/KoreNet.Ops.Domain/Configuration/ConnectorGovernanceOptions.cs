namespace KoreNet.Ops.Domain.Configuration;

public sealed class ConnectorGovernanceOptions
{
    public const string SectionName = "Connectors";

    public string DefaultMode { get; set; } = "DISABLED";
}

public sealed class ConnectorCertificationOptions
{
    public const string SectionName = "ConnectorCertification";

    public double MinimumExecutionScore { get; set; } = 85;
}

public sealed class ConnectorTelemetryScoreOptions
{
    public const string SectionName = "ConnectorTelemetryScore";

    public int RollingWindowMinutes { get; set; } = 240;
    public double MinRollingSlaScoreToStayExecutionEnabled { get; set; } = 90;
}
