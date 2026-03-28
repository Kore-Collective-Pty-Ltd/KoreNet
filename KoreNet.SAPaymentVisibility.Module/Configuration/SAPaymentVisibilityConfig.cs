namespace KoreNet.SAPaymentVisibility.Module.Configuration;

public sealed class SAPaymentVisibilityConfig
{
    public const string SectionName = "SAPaymentVisibility";

    public string ServiceBusConnectionString { get; set; } = string.Empty;
    public string ServiceBusTopicName { get; set; } = "korenet.sa.payment.visibility";
    public string ServiceBusSubscriptionName { get; set; } = "sa-visibility-worker";
    public string BlobStorageConnectionString { get; set; } = string.Empty;
    public string BlobContainerName { get; set; } = "sa-payment-audit";
    public string DatabaseConnectionString { get; set; } = string.Empty;
    public string RedisConnectionString { get; set; } = string.Empty;
    public string KeyVaultUri { get; set; } = "https://koreconfigsa.vault.azure.net";

    public SamosConfig Samos { get; set; } = new();
    public BankservAfricaConfig BankservAfrica { get; set; } = new();
    public ComplianceConfig Compliance { get; set; } = new();
    public ValueDateConfig ValueDate { get; set; } = new();
    public TelemetryConfig Telemetry { get; set; } = new();
    public ReconciliationConfig Reconciliation { get; set; } = new();
}

public sealed class SamosConfig
{
    public string GatewayUrl { get; set; } = "https://samos.resbank.co.za/api/v1/settlement";
    public string CallbackUrl { get; set; } = "https://api.korenet.cloud/v1/pasa/callback/samos";
    public int TimeoutSeconds { get; set; } = 60;
    public int ReconciliationIntervalMinutes { get; set; } = 30;
    public string SarbReportEndpoint { get; set; } = "https://api.resbank.co.za/reports/samos";
}

public sealed class BankservAfricaConfig
{
    public string EftGatewayUrl { get; set; } = "https://eft.bankservafrica.com/api/v1/clearing";
    public string RtcGatewayUrl { get; set; } = "https://rtc.bankservafrica.com/api/v1/instant";
    public string PayShapGatewayUrl { get; set; } = "https://payshap.bankservafrica.com/api/v1/rapid";
    public string EftCallbackUrl { get; set; } = "https://api.korenet.cloud/v1/pasa/callback/eft";
    public string RtcCallbackUrl { get; set; } = "https://api.korenet.cloud/v1/pasa/callback/rtc";
    public int EftCutoffHourSAST { get; set; } = 16;
    public int RtcTimeoutSeconds { get; set; } = 30;
}

public sealed class ComplianceConfig
{
    public string FicReportEndpoint { get; set; } = "https://api.fic.gov.za/reports/sar";
    public int HoldDurationAlertMinutes { get; set; } = 120;
    public decimal LargeValueThreshold { get; set; } = 10_000_000m;
    public bool AutoGenerateFicReport { get; set; } = true;
}

public sealed class ValueDateConfig
{
    public string Timezone { get; set; } = "Africa/Johannesburg";
    public int BusinessDayStartHour { get; set; } = 8;
    public int BusinessDayEndHour { get; set; } = 17;
    public bool ExcludeWeekends { get; set; } = true;
    public bool ExcludePublicHolidays { get; set; } = true;
}

public sealed class TelemetryConfig
{
    public string OtlpEndpoint { get; set; } = "http://otel-collector.korenet.svc.cluster.local:4317";
    public string ServiceName { get; set; } = "sa-payment-visibility";
    public string ServiceVersion { get; set; } = "77777.7.7";
}

public sealed class ReconciliationConfig
{
    public int PollIntervalSeconds { get; set; } = 300;
    public int SuspenseDetectionIntervalMinutes { get; set; } = 15;
    public int ChannelSyncCheckIntervalMinutes { get; set; } = 5;
    public int MaxReconciliationAgeHours { get; set; } = 72;
    public decimal AmountToleranceZAR { get; set; } = 0.01m;
}
