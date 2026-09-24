using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Services.Interfaces;

// ─── IoT / Device Management Models ──────────────────────────────────────────

public enum DeviceCategory { PaymentTerminal, IoTSensor, MobileDevice, WearableDevice, Vehicle, Satellite }
public enum DevicePowerMode { FullPower, LowPower, DeepSleep, PowerSaving }
public enum OTAUpdateState { Idle, Downloading, Verifying, Applying, Reboot, Completed, Failed }

public record IoTDevice(
    string DeviceId,
    string EID,
    DeviceCategory Category,
    DevicePowerMode PowerMode,
    string FirmwareVersion,
    string? HardwareRevision,
    double? BatteryPercent,
    GeoLocation? Location,
    DateTime LastSeen,
    string KoreID,
    Dictionary<string, string> Tags);

public record OTAUpdateJob(
    string JobId,
    string DeviceId,
    string TargetFirmwareVersion,
    OTAUpdateState State,
    int ProgressPercent,
    string? ErrorMessage,
    DateTime ScheduledAt,
    DateTime? CompletedAt);

public record DeviceAlarm(
    string AlarmId,
    string DeviceId,
    string Type,
    string Severity,
    string Message,
    DateTime TriggeredAt,
    DateTime? AcknowledgedAt);

// ─── Billing Models ───────────────────────────────────────────────────────────

public enum BillingCycleStatus { Open, Closed, Disputed }

public record UsageBillingRecord(
    string RecordId,
    string EID,
    string CarrierId,
    string ServiceType,      // Data, Voice, Roaming, VPN
    long UnitsConsumed,
    string UnitType,         // Bytes, Seconds, Calls
    decimal CostPerUnit,
    decimal TotalCost,
    string Currency,
    DateTime PeriodStart,
    DateTime PeriodEnd);

public record BillingCycle(
    string CycleId,
    string EID,
    BillingCycleStatus Status,
    decimal TotalAmount,
    string Currency,
    List<UsageBillingRecord> LineItems,
    DateTime StartDate,
    DateTime EndDate,
    DateTime? ClosedAt);

public record CostAlert(
    string AlertId,
    string EID,
    decimal ThresholdAmount,
    string Currency,
    bool IsMonthly,
    string? WebhookUrl,
    string? ServiceBusTopic);

// ─── Service Bus Event Models ─────────────────────────────────────────────────

public record eSIMEvent(
    string EventId,
    string EventType,          // ProfileDownloaded, ProfileEnabled, DeviceConnected, CallStarted, TunnelEstablished, etc.
    string EID,
    string? ICCID,
    string? KoreID,
    string CorrelationId,
    string LickSignatureHash,
    DateTime OccurredAt,
    Dictionary<string, object?> Payload);

// ─── Interfaces ───────────────────────────────────────────────────────────────

public interface IIoTDeviceService
{
    Task<IoTDevice> RegisterDeviceAsync(string eid, DeviceCategory category, string koreId, CancellationToken ct = default);
    Task<IoTDevice?> GetDeviceAsync(string deviceId, CancellationToken ct = default);
    Task<List<IoTDevice>> ListDevicesAsync(DeviceCategory? category = null, CancellationToken ct = default);
    Task<bool> UpdatePowerModeAsync(string deviceId, DevicePowerMode mode, CancellationToken ct = default);
    Task<bool> UpdateLocationAsync(string deviceId, GeoLocation location, CancellationToken ct = default);
    Task<OTAUpdateJob> ScheduleOTAUpdateAsync(string deviceId, string targetVersion, DateTime? scheduledAt = null, CancellationToken ct = default);
    Task<OTAUpdateJob?> GetOTAJobAsync(string jobId, CancellationToken ct = default);
    Task<List<DeviceAlarm>> GetActiveAlarmsAsync(string? deviceId = null, CancellationToken ct = default);
    Task<bool> AcknowledgeAlarmAsync(string alarmId, CancellationToken ct = default);
    Task<bool> DeregisterDeviceAsync(string deviceId, CancellationToken ct = default);
}

public interface IBillingService
{
    Task<BillingCycle> GetCurrentCycleAsync(string eid, CancellationToken ct = default);
    Task<List<BillingCycle>> GetBillingHistoryAsync(string eid, int months = 6, CancellationToken ct = default);
    Task<List<UsageBillingRecord>> GetUsageRecordsAsync(string eid, DateTime from, DateTime to, CancellationToken ct = default);
    Task<CostAlert?> GetCostAlertAsync(string eid, CancellationToken ct = default);
    Task<bool> SetCostAlertAsync(string eid, CostAlert alert, CancellationToken ct = default);
    Task<bool> DisputeChargeAsync(string eid, string recordId, string reason, CancellationToken ct = default);
}

public interface IeSIMEventPublisher
{
    Task PublishAsync(eSIMEvent evt, CancellationToken ct = default);
    Task PublishBatchAsync(IEnumerable<eSIMEvent> events, CancellationToken ct = default);
}
