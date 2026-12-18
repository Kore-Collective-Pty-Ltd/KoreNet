using System.Net.Http.Headers;
using System.Text.Json;

namespace CardManagementPortal.Module.Services;

public sealed record PayrollReadinessTile(string Id, string Label, string Status, string Detail);
public sealed record PayrollReadinessSummary(string Source, DateTime TimestampUtc, IReadOnlyList<PayrollReadinessTile> Tiles);

public interface IPayrollReadinessService
{
    Task<PayrollReadinessSummary> GetAsync(CancellationToken cancellationToken);
}

public sealed class PayrollReadinessException(string message) : Exception(message);

public sealed class PayrollReadinessService(
    IHttpClientFactory httpClientFactory,
    IConfiguration configuration) : IPayrollReadinessService
{
    public async Task<PayrollReadinessSummary> GetAsync(CancellationToken cancellationToken)
    {
        var serviceKey = configuration["CRM_PAYROLL_SERVICE_KEY"];
        if (string.IsNullOrWhiteSpace(serviceKey))
        {
            throw new PayrollReadinessException("CRM payroll service credential is not configured");
        }

        var configTask = GetJsonAsync("api/payroll/config", serviceKey, cancellationToken);
        var rosterTask = GetJsonAsync("api/v1/payroll/roster/export?status=ACTIVE&limit=1&page=1", serviceKey, cancellationToken);
        var benefitsTask = GetJsonAsync("api/payroll/benefits/summary", serviceKey, cancellationToken);
        var mailerTask = GetJsonAsync("api/payroll/m365-status", serviceKey, cancellationToken);
        var runsTask = GetJsonAsync("api/payroll/runs", serviceKey, cancellationToken);
        await Task.WhenAll(configTask, rosterTask, benefitsTask, mailerTask, runsTask);

        var config = await configTask;
        var roster = await rosterTask;
        var benefits = await benefitsTask;
        var mailer = await mailerTask;
        var runs = await runsTask;

        var activeEmployees = RequiredInt(roster, "total");
        var benefitSchemes = RequiredArrayLength(benefits, "schemes");
        var mailerTotal = RequiredInt(mailer, "total");
        var mailerPending = RequiredInt(mailer, "pending");
        var runCount = RequiredArrayLength(runs, "runs");
        if (activeEmployees < 0 || benefitSchemes < 0 || mailerTotal < 0 || mailerPending < 0 || mailerPending > mailerTotal)
        {
            throw new PayrollReadinessException("CRM payroll payload contains inconsistent counts");
        }
        if (!RequiredBool(config, "payroll_config_locked"))
        {
            throw new PayrollReadinessException("CRM payroll policy is not locked");
        }

        var employeeStatus = activeEmployees > 0 ? "AVAILABLE" : "BLOCKED";
        var benefitsStatus = benefitSchemes > 0 ? "AVAILABLE" : "BLOCKED";
        var mailerStatus = mailerTotal == 0 ? "BLOCKED" : mailerPending == 0 ? "AVAILABLE" : "DEGRADED";
        var receiptStatus = runCount > 0 ? "AVAILABLE" : "BLOCKED";
        var overallStatus = new[] { employeeStatus, benefitsStatus, mailerStatus, receiptStatus }.All(status => status == "AVAILABLE")
            ? "AVAILABLE"
            : new[] { employeeStatus, benefitsStatus, mailerStatus, receiptStatus }.Any(status => status == "BLOCKED") ? "BLOCKED" : "DEGRADED";

        return new PayrollReadinessSummary(
            "crm-portal",
            DateTime.UtcNow,
            [
                new("payroll-readiness", "Payroll Readiness", overallStatus, "CRM payroll policy, roster, benefits, M365 and audit sources queried"),
                new("employee-records", "Employee Record", employeeStatus, $"{activeEmployees} active CRM payroll employee record(s)"),
                new("benefits-links", "Benefits Link", benefitsStatus, $"{benefitSchemes} active CRM benefit scheme(s)"),
                new("mailer-readiness", "Mailer Readiness", mailerStatus, $"{mailerTotal - mailerPending} provisioned, {mailerPending} pending in CRM M365 status"),
                new("receipt-audit", "Receipt / Audit", receiptStatus, $"{runCount} CRM payroll run audit record(s) retained")
            ]);
    }

    private async Task<JsonElement> GetJsonAsync(string path, string serviceKey, CancellationToken cancellationToken)
    {
        using var request = new HttpRequestMessage(HttpMethod.Get, path);
        request.Headers.Add("X-KoreNet-Service-Key", serviceKey);
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        HttpResponseMessage response;
        try
        {
            response = await httpClientFactory.CreateClient("CrmPayrollAPI").SendAsync(request, cancellationToken);
        }
        catch (Exception exception) when (exception is HttpRequestException or TaskCanceledException)
        {
            throw new PayrollReadinessException($"CRM payroll source {path} is unreachable");
        }
        using (response)
        {
            if (!response.IsSuccessStatusCode)
            {
                throw new PayrollReadinessException($"CRM payroll source {path} returned HTTP {(int)response.StatusCode}");
            }
            try
            {
                using var document = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(cancellationToken), cancellationToken: cancellationToken);
                return document.RootElement.Clone();
            }
            catch (JsonException exception)
            {
                throw new PayrollReadinessException($"CRM payroll source {path} returned malformed JSON: {exception.Message}");
            }
        }
    }

    private static int RequiredInt(JsonElement document, string property) =>
        document.TryGetProperty(property, out var value) && value.TryGetInt32(out var result)
            ? result
            : throw new PayrollReadinessException($"CRM payroll payload is missing integer {property}");

    private static int RequiredArrayLength(JsonElement document, string property) =>
        document.TryGetProperty(property, out var value) && value.ValueKind == JsonValueKind.Array
            ? value.GetArrayLength()
            : throw new PayrollReadinessException($"CRM payroll payload is missing array {property}");

    private static bool RequiredBool(JsonElement document, string property) =>
        document.TryGetProperty(property, out var value) && value.ValueKind is JsonValueKind.True or JsonValueKind.False
            ? value.GetBoolean()
            : throw new PayrollReadinessException($"CRM payroll payload is missing boolean {property}");
}