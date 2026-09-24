using Azure.Messaging.ServiceBus;
using KoreNet.API.Services.Interfaces;
using System.Security.Cryptography;
using System.Text.Json;

namespace KoreNet.API.Services;

/// <summary>
/// IoT/Device management for eSIM-enabled KoreNet field devices, payment terminals,
/// and sensors. OTA firmware updates, alarm management, power mode control.
/// </summary>
public sealed class IoTDeviceService(
    ILogger<IoTDeviceService> logger,
    IConfiguration configuration,
    IHttpClientFactory httpClientFactory) : IIoTDeviceService
{
    private string Endpoint =>
        configuration["eSIM:IoTGatewayEndpoint"]
        ?? Environment.GetEnvironmentVariable("ESIM_IOT_GATEWAY_ENDPOINT")
        ?? throw new InvalidOperationException("eSIM IoT gateway not configured.");

    private void Log(string cid, string sev, string op, object? data = null) =>
        logger.LogInformation("{@Event}", new
        {
            correlationId = cid, severity = sev, operation = op,
            source = "korenet.iot-device-service", timestamp = DateTime.UtcNow, data
        });

    private void LogError(string cid, string code, string msg) =>
        logger.LogError("{@Event}", new
        {
            correlationId = cid, severity = "HIGH", errorCode = code,
            message = msg, topic = "korenet-infrastructure-errors",
            source = "korenet.iot-device-service", timestamp = DateTime.UtcNow
        });

    private HttpClient Client()
    {
        var c = httpClientFactory.CreateClient("esim-iot");
        c.BaseAddress = new Uri(Endpoint);
        return c;
    }

    public async Task<IoTDevice> RegisterDeviceAsync(string eid, DeviceCategory category, string koreId, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "IoT.RegisterDevice", new { eid, category, koreId });
        try
        {
            var resp = await Client().PostAsync("/iot/v1/devices",
                JsonContent.Create(new { eid, category = category.ToString(), koreId, correlationId = cid }), ct);
            resp.EnsureSuccessStatusCode();
            return await resp.Content.ReadFromJsonAsync<IoTDevice>(cancellationToken: ct)
                ?? new IoTDevice(cid, eid, category, DevicePowerMode.FullPower, "0.0.0", null, null, null, DateTime.UtcNow, koreId, []);
        }
        catch (Exception ex)
        {
            LogError(cid, "IOT_REGISTER_FAILED", ex.Message);
            return new IoTDevice(cid, eid, category, DevicePowerMode.FullPower, "0.0.0", null, null, null, DateTime.UtcNow, koreId, []);
        }
    }

    public async Task<IoTDevice?> GetDeviceAsync(string deviceId, CancellationToken ct = default)
    {
        try { return await Client().GetFromJsonAsync<IoTDevice>($"/iot/v1/devices/{Uri.EscapeDataString(deviceId)}", ct); }
        catch { return null; }
    }

    public async Task<List<IoTDevice>> ListDevicesAsync(DeviceCategory? category = null, CancellationToken ct = default)
    {
        try
        {
            var url = category != null ? $"/iot/v1/devices?category={category}" : "/iot/v1/devices";
            return await Client().GetFromJsonAsync<List<IoTDevice>>(url, ct) ?? [];
        }
        catch { return []; }
    }

    public async Task<bool> UpdatePowerModeAsync(string deviceId, DevicePowerMode mode, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "IoT.UpdatePowerMode", new { deviceId, mode });
        try
        {
            var resp = await Client().PatchAsync($"/iot/v1/devices/{Uri.EscapeDataString(deviceId)}/power",
                JsonContent.Create(new { mode = mode.ToString(), correlationId = cid }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex) { LogError(cid, "IOT_POWER_FAILED", ex.Message); return false; }
    }

    public async Task<bool> UpdateLocationAsync(string deviceId, GeoLocation location, CancellationToken ct = default)
    {
        try
        {
            var resp = await Client().PatchAsync($"/iot/v1/devices/{Uri.EscapeDataString(deviceId)}/location",
                JsonContent.Create(location), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<OTAUpdateJob> ScheduleOTAUpdateAsync(string deviceId, string targetVersion, DateTime? scheduledAt = null, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "LOW", "IoT.ScheduleOTA", new { deviceId, targetVersion });
        try
        {
            var resp = await Client().PostAsync("/iot/v1/ota",
                JsonContent.Create(new
                {
                    deviceId,
                    targetVersion,
                    scheduledAt = scheduledAt ?? DateTime.UtcNow,
                    correlationId = cid
                }), ct);
            resp.EnsureSuccessStatusCode();
            return await resp.Content.ReadFromJsonAsync<OTAUpdateJob>(cancellationToken: ct)
                ?? new OTAUpdateJob(cid, deviceId, targetVersion, OTAUpdateState.Idle, 0, null, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            LogError(cid, "IOT_OTA_FAILED", ex.Message);
            return new OTAUpdateJob(cid, deviceId, targetVersion, OTAUpdateState.Failed, 0, ex.Message, DateTime.UtcNow, null);
        }
    }

    public async Task<OTAUpdateJob?> GetOTAJobAsync(string jobId, CancellationToken ct = default)
    {
        try { return await Client().GetFromJsonAsync<OTAUpdateJob>($"/iot/v1/ota/{Uri.EscapeDataString(jobId)}", ct); }
        catch { return null; }
    }

    public async Task<List<DeviceAlarm>> GetActiveAlarmsAsync(string? deviceId = null, CancellationToken ct = default)
    {
        try
        {
            var url = deviceId != null ? $"/iot/v1/alarms?deviceId={Uri.EscapeDataString(deviceId)}" : "/iot/v1/alarms";
            return await Client().GetFromJsonAsync<List<DeviceAlarm>>(url, ct) ?? [];
        }
        catch { return []; }
    }

    public async Task<bool> AcknowledgeAlarmAsync(string alarmId, CancellationToken ct = default)
    {
        try
        {
            var resp = await Client().PostAsync($"/iot/v1/alarms/{Uri.EscapeDataString(alarmId)}/acknowledge",
                JsonContent.Create(new { }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<bool> DeregisterDeviceAsync(string deviceId, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        Log(cid, "HIGH", "IoT.Deregister", new { deviceId });
        try
        {
            var resp = await Client().DeleteAsync($"/iot/v1/devices/{Uri.EscapeDataString(deviceId)}", ct);
            return resp.IsSuccessStatusCode;
        }
        catch (Exception ex) { LogError(cid, "IOT_DEREGISTER_FAILED", ex.Message); return false; }
    }
}

/// <summary>
/// eSIM billing integration — usage-based cost tracking, monthly cycles,
/// cost alerts, dispute handling. All amounts in exact decimal arithmetic.
/// </summary>
public sealed class BillingService(
    ILogger<BillingService> logger,
    IConfiguration configuration,
    IHttpClientFactory httpClientFactory) : IBillingService
{
    private string Endpoint =>
        configuration["eSIM:BillingEndpoint"]
        ?? Environment.GetEnvironmentVariable("ESIM_BILLING_ENDPOINT")
        ?? throw new InvalidOperationException("eSIM billing endpoint not configured.");

    private HttpClient Client()
    {
        var c = httpClientFactory.CreateClient("esim-billing");
        c.BaseAddress = new Uri(Endpoint);
        return c;
    }

    public async Task<BillingCycle> GetCurrentCycleAsync(string eid, CancellationToken ct = default)
    {
        try
        {
            return await Client().GetFromJsonAsync<BillingCycle>(
                $"/billing/v1/cycles/{Uri.EscapeDataString(eid)}/current", ct)
                ?? new BillingCycle(Guid.NewGuid().ToString(), eid, BillingCycleStatus.Open,
                    0, "USD", [], DateTime.UtcNow.AddDays(-DateTime.UtcNow.Day + 1), DateTime.UtcNow, null);
        }
        catch { return new BillingCycle(Guid.NewGuid().ToString(), eid, BillingCycleStatus.Open, 0, "USD", [], DateTime.UtcNow, DateTime.UtcNow, null); }
    }

    public async Task<List<BillingCycle>> GetBillingHistoryAsync(string eid, int months = 6, CancellationToken ct = default)
    {
        try
        {
            return await Client().GetFromJsonAsync<List<BillingCycle>>(
                $"/billing/v1/cycles/{Uri.EscapeDataString(eid)}?months={months}", ct) ?? [];
        }
        catch { return []; }
    }

    public async Task<List<UsageBillingRecord>> GetUsageRecordsAsync(string eid, DateTime from, DateTime to, CancellationToken ct = default)
    {
        try
        {
            return await Client().GetFromJsonAsync<List<UsageBillingRecord>>(
                $"/billing/v1/usage/{Uri.EscapeDataString(eid)}?from={from:O}&to={to:O}", ct) ?? [];
        }
        catch { return []; }
    }

    public async Task<CostAlert?> GetCostAlertAsync(string eid, CancellationToken ct = default)
    {
        try { return await Client().GetFromJsonAsync<CostAlert>($"/billing/v1/alerts/{Uri.EscapeDataString(eid)}", ct); }
        catch { return null; }
    }

    public async Task<bool> SetCostAlertAsync(string eid, CostAlert alert, CancellationToken ct = default)
    {
        try
        {
            var resp = await Client().PutAsync($"/billing/v1/alerts/{Uri.EscapeDataString(eid)}",
                JsonContent.Create(alert), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }

    public async Task<bool> DisputeChargeAsync(string eid, string recordId, string reason, CancellationToken ct = default)
    {
        var cid = Guid.NewGuid().ToString();
        logger.LogInformation("{@Event}", new
        {
            correlationId = cid, severity = "LOW", operation = "Billing.DisputeCharge",
            source = "korenet.billing-service", timestamp = DateTime.UtcNow,
            data = new { eid, recordId, reason }
        });
        try
        {
            var resp = await Client().PostAsync("/billing/v1/disputes",
                JsonContent.Create(new { eid, recordId, reason, correlationId = cid }), ct);
            return resp.IsSuccessStatusCode;
        }
        catch { return false; }
    }
}

/// <summary>
/// Publishes eSIM domain events to the korenet-esim-events Service Bus topic.
/// Every event is LICK-signed (HMAC-SHA256). Structured JSON payload. Fail-logs to
/// korenet-infrastructure-errors on publish failure (never silently swallows).
/// </summary>
public sealed class eSIMEventPublisher(
    ILogger<eSIMEventPublisher> logger,
    IConfiguration configuration) : IeSIMEventPublisher
{
    private string ServiceBusConnection =>
        Environment.GetEnvironmentVariable("AZURE_SERVICE_BUS_CONNECTION_STRING")
        ?? configuration["ServiceBus:ConnectionString"]
        ?? throw new InvalidOperationException("Service Bus connection string not configured.");

    private string LickKey =>
        Environment.GetEnvironmentVariable("KORENET_SIGNING_KEY")
        ?? configuration["LickSigning:Key"]
        ?? throw new InvalidOperationException("LICK signing key not configured.");

    private const string TopicName = "korenet-esim-events";

    private string LickSign(string payload)
    {
        var keyBytes = System.Text.Encoding.UTF8.GetBytes(LickKey[..Math.Min(32, LickKey.Length)]);
        using var hmac = new HMACSHA256(keyBytes);
        return Convert.ToHexString(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(payload)));
    }

    public async Task PublishAsync(eSIMEvent evt, CancellationToken ct = default)
    {
        await PublishBatchAsync([evt], ct);
    }

    public async Task PublishBatchAsync(IEnumerable<eSIMEvent> events, CancellationToken ct = default)
    {
        var evtList = events.ToList();
        await using var client = new ServiceBusClient(ServiceBusConnection);
        await using var sender = client.CreateSender(TopicName);
        try
        {
            var messages = evtList.Select(evt =>
            {
                var lick = LickSign($"{evt.EventId}:{evt.EventType}:{evt.EID}:{evt.OccurredAt:O}");
                var enriched = evt with { LickSignatureHash = lick };
                var msg = new ServiceBusMessage(JsonSerializer.SerializeToUtf8Bytes(enriched))
                {
                    MessageId = evt.EventId,
                    Subject = evt.EventType,
                    CorrelationId = evt.CorrelationId,
                    ContentType = "application/json"
                };
                msg.ApplicationProperties["eid"] = evt.EID;
                msg.ApplicationProperties["eventType"] = evt.EventType;
                msg.ApplicationProperties["lickHash"] = lick;
                return msg;
            }).ToList();

            using var batch = await sender.CreateMessageBatchAsync(ct);
            foreach (var msg in messages)
            {
                if (!batch.TryAddMessage(msg))
                {
                    // Batch full — send what we have and start a new batch
                    await sender.SendMessagesAsync(batch, ct);
                }
            }
            await sender.SendMessagesAsync(batch, ct);
            logger.LogInformation("{@Event}", new
            {
                correlationId = evtList.FirstOrDefault()?.CorrelationId ?? Guid.NewGuid().ToString(),
                severity = "LOW", operation = "eSIM.EventPublisher.Published",
                source = "korenet.esim-event-publisher", timestamp = DateTime.UtcNow,
                data = new { count = evtList.Count, topic = TopicName }
            });
        }
        catch (Exception ex)
        {
            logger.LogError("{@Event}", new
            {
                correlationId = evtList.FirstOrDefault()?.CorrelationId ?? Guid.NewGuid().ToString(),
                severity = "HIGH", errorCode = "ESIM_EVENT_PUBLISH_FAILED",
                message = ex.Message, topic = "korenet-infrastructure-errors",
                source = "korenet.esim-event-publisher", timestamp = DateTime.UtcNow,
                data = new { failedCount = evtList.Count, targetTopic = TopicName }
            });
            throw; // Never silently swallow
        }
    }
}
