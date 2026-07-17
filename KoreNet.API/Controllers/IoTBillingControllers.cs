using KoreNet.API.Services;
using KoreNet.API.Services.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Controllers;

/// <summary>IoT device management — registration, OTA firmware updates, alarms, power mode.</summary>
[ApiController]
[Route("api/v1/esim/iot")]
[Authorize]
[Produces("application/json")]
public sealed class IoTDeviceController(IIoTDeviceService iot) : ControllerBase
{
    /// <summary>Register a new eSIM-enabled IoT device against a KoreID.</summary>
    [HttpPost("devices")]
    public async Task<IActionResult> RegisterDevice(
        [FromBody, Required] RegisterDeviceRequest req, CancellationToken ct)
    {
        var device = await iot.RegisterDeviceAsync(req.EID, req.Category, req.KoreID, ct);
        return CreatedAtAction(nameof(GetDevice), new { deviceId = device.DeviceId }, device);
    }

    /// <summary>Get device details by device ID.</summary>
    [HttpGet("devices/{deviceId}")]
    public async Task<IActionResult> GetDevice([FromRoute] string deviceId, CancellationToken ct)
    {
        var device = await iot.GetDeviceAsync(deviceId, ct);
        return device != null ? Ok(device) : NotFound();
    }

    /// <summary>List all registered devices, optionally filtered by category.</summary>
    [HttpGet("devices")]
    public async Task<IActionResult> ListDevices([FromQuery] DeviceCategory? category, CancellationToken ct) =>
        Ok(await iot.ListDevicesAsync(category, ct));

    /// <summary>Update the power mode of a device (FullPower, LowPower, DeepSleep).</summary>
    [HttpPatch("devices/{deviceId}/power")]
    public async Task<IActionResult> UpdatePowerMode(
        [FromRoute] string deviceId, [FromBody, Required] UpdatePowerModeRequest req, CancellationToken ct) =>
        await iot.UpdatePowerModeAsync(deviceId, req.Mode, ct) ? Ok() : StatusCode(502);

    /// <summary>Update the geo-location reported by a device.</summary>
    [HttpPatch("devices/{deviceId}/location")]
    public async Task<IActionResult> UpdateLocation(
        [FromRoute] string deviceId, [FromBody, Required] GeoLocation location, CancellationToken ct) =>
        await iot.UpdateLocationAsync(deviceId, location, ct) ? Ok() : StatusCode(502);

    /// <summary>Schedule an OTA firmware update for a device.</summary>
    [HttpPost("devices/{deviceId}/ota")]
    [Authorize(Roles = "admin,superadmin")]
    public async Task<IActionResult> ScheduleOTA(
        [FromRoute] string deviceId, [FromBody, Required] OTARequest req, CancellationToken ct) =>
        Ok(await iot.ScheduleOTAUpdateAsync(deviceId, req.TargetVersion, req.ScheduledAt, ct));

    /// <summary>Get the status of an OTA update job.</summary>
    [HttpGet("ota/{jobId}")]
    public async Task<IActionResult> GetOTAJob([FromRoute] string jobId, CancellationToken ct)
    {
        var job = await iot.GetOTAJobAsync(jobId, ct);
        return job != null ? Ok(job) : NotFound();
    }

    /// <summary>List active device alarms, optionally filtered by device ID.</summary>
    [HttpGet("alarms")]
    public async Task<IActionResult> GetAlarms([FromQuery] string? deviceId, CancellationToken ct) =>
        Ok(await iot.GetActiveAlarmsAsync(deviceId, ct));

    /// <summary>Acknowledge an alarm.</summary>
    [HttpPost("alarms/{alarmId}/acknowledge")]
    public async Task<IActionResult> AcknowledgeAlarm([FromRoute] string alarmId, CancellationToken ct) =>
        await iot.AcknowledgeAlarmAsync(alarmId, ct) ? Ok() : StatusCode(502);

    /// <summary>Deregister a device (removes from fleet registry).</summary>
    [HttpDelete("devices/{deviceId}")]
    [Authorize(Roles = "superadmin")]
    public async Task<IActionResult> DeregisterDevice([FromRoute] string deviceId, CancellationToken ct) =>
        await iot.DeregisterDeviceAsync(deviceId, ct) ? NoContent() : StatusCode(502);

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new { status = "healthy", module = "eSIM.IoT", version = "1.0.0" });
}

/// <summary>eSIM billing — usage records, cost alerts, billing cycles, dispute handling.</summary>
[ApiController]
[Route("api/v1/esim/billing")]
[Authorize]
[Produces("application/json")]
public sealed class BillingController(IBillingService billing) : ControllerBase
{
    /// <summary>Get the current open billing cycle for a device.</summary>
    [HttpGet("cycles/{eid}/current")]
    public async Task<IActionResult> GetCurrentCycle([FromRoute] string eid, CancellationToken ct) =>
        Ok(await billing.GetCurrentCycleAsync(eid, ct));

    /// <summary>Get billing history (last N months) for a device.</summary>
    [HttpGet("cycles/{eid}")]
    public async Task<IActionResult> GetHistory(
        [FromRoute] string eid, [FromQuery] int months = 6, CancellationToken ct = default) =>
        Ok(await billing.GetBillingHistoryAsync(eid, months, ct));

    /// <summary>Get itemised usage records for a device within a date range.</summary>
    [HttpGet("usage/{eid}")]
    public async Task<IActionResult> GetUsage(
        [FromRoute] string eid,
        [FromQuery] DateTime? from, [FromQuery] DateTime? to,
        CancellationToken ct)
    {
        var f = from ?? DateTime.UtcNow.AddMonths(-1);
        var t = to ?? DateTime.UtcNow;
        return Ok(await billing.GetUsageRecordsAsync(eid, f, t, ct));
    }

    /// <summary>Get cost alert configuration for a device.</summary>
    [HttpGet("alerts/{eid}")]
    public async Task<IActionResult> GetCostAlert([FromRoute] string eid, CancellationToken ct)
    {
        var alert = await billing.GetCostAlertAsync(eid, ct);
        return alert != null ? Ok(alert) : NotFound();
    }

    /// <summary>Set or update a cost alert threshold for a device.</summary>
    [HttpPut("alerts/{eid}")]
    public async Task<IActionResult> SetCostAlert(
        [FromRoute] string eid, [FromBody, Required] CostAlert alert, CancellationToken ct) =>
        await billing.SetCostAlertAsync(eid, alert, ct) ? Ok() : StatusCode(502);

    /// <summary>Raise a billing dispute for a specific usage record.</summary>
    [HttpPost("disputes")]
    public async Task<IActionResult> DisputeCharge(
        [FromBody, Required] BillingDisputeRequest req, CancellationToken ct) =>
        await billing.DisputeChargeAsync(req.EID, req.RecordId, req.Reason, ct)
            ? Ok(new { status = "dispute_raised", req.EID, req.RecordId })
            : StatusCode(502);

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health() => Ok(new { status = "healthy", module = "eSIM.Billing", version = "1.0.0" });
}

// ── Request DTOs ──────────────────────────────────────────────────────────────
public record RegisterDeviceRequest([Required] string EID, DeviceCategory Category, [Required] string KoreID);
public record UpdatePowerModeRequest(DevicePowerMode Mode);
public record OTARequest([Required] string TargetVersion, DateTime? ScheduledAt);
public record BillingDisputeRequest([Required] string EID, [Required] string RecordId, [Required] string Reason);
