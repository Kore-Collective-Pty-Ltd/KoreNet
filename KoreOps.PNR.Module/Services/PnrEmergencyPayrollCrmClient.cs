using System.Net.Http.Json;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

public interface IPnrEmergencyPayrollCrmClient
{
    bool IsConfigured { get; }
    Task<string?> CreateTicketAsync(
        EmergencyPayrollRelease release,
        IReadOnlyList<EmergencyPayrollRosterLine>? employees,
        CancellationToken ct);
    Task<bool> RecordApprovalAsync(string crmCaseId, EmergencyPayrollApproveRequest approval, CancellationToken ct);
}

public sealed class PnrEmergencyPayrollCrmClient : IPnrEmergencyPayrollCrmClient
{
    private readonly HttpClient _httpClient;
    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrEmergencyPayrollCrmClient> _logger;
    private readonly string? _endpoint;
    private readonly string? _apiKey;

    public PnrEmergencyPayrollCrmClient(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<PnrEmergencyPayrollCrmClient> logger)
    {
        _httpClient = httpClient;
        _configuration = configuration;
        _logger = logger;
        _endpoint = configuration["PnrEmergencyPayroll:CrmPayrollApiBase"]
            ?? configuration["Escalation:Crm:CrmApiEndpoint"]
            ?? configuration["PnrEmergencyPayroll:CrmApiEndpoint"]
            ?? "https://crm.korenet.cloud";
        _apiKey = configuration["Escalation:Crm:CrmApiKey"]
            ?? configuration["CRM:ApiKey"]
            ?? Environment.GetEnvironmentVariable("CRM_API_KEY")
            ?? Environment.GetEnvironmentVariable("SENTINEL_BEARER");
    }

    public bool IsConfigured => !string.IsNullOrWhiteSpace(_endpoint);

    public async Task<string?> CreateTicketAsync(
        EmergencyPayrollRelease release,
        IReadOnlyList<EmergencyPayrollRosterLine>? employees,
        CancellationToken ct)
    {
        if (!IsConfigured)
        {
            _logger.LogWarning("CRM not configured � emergency payroll ticket {TicketId} not anchored", release.TicketId);
            return null;
        }

        var payload = new
        {
            caseType = "EMERGENCY-PAYROLL-RELEASE",
            priority = "CRITICAL",
            title = $"EMERGENCY PAYROLL � {release.BatchName}",
            release.TicketId,
            release.CorrelationId,
            release.BatchName,
            payrollRunDate = release.PayrollRunDate.ToString("yyyy-MM-dd"),
            release.PayrollRosterHash,
            release.EmployeeCount,
            release.TotalAmountByCurrency,
            sourceAccount = release.SourceAccountLabel,
            sourceSsiRef = release.SourceSsiRef,
            executionRails = "ZA=RTGS over SAMOS T+0 from FNB;International=SWIFT_MX pacs.008",
            employees = (employees ?? Array.Empty<EmergencyPayrollRosterLine>()).Select(e => new
            {
                beneficiaryId = e.BeneficiaryId,
                amount = e.Amount,
                currency = e.Currency,
                country = e.Country,
                rail = e.Rail == EmergencyPayrollRail.Pacs008 ? "SWIFT_MX" : "SAMOS_RTGS",
                ssiRef = e.SsiRef,
                bic = e.Bic,
                bankBranch = e.BankBranch,
                destinationAccountNumber = e.DestinationAccountNumber,
                destinationAccountHolder = e.DestinationAccountHolder,
                destinationBankName = e.DestinationBankName,
                destinationBranchCode = e.DestinationBranchCode,
                email = e.Email,
                beneficiaryType = e.Rail == EmergencyPayrollRail.Pacs008 ? "INTERNATIONAL" : "SA"
            }).ToList(),
            approvers = _configuration.GetSection("PnrEmergencyPayroll:Authorisers").Get<string[]>()
                ?? new[] { "Zaheer Sheikh CFO", "Bryan Maiden CEO" },
            processAck = _configuration["PnrEmergencyPayroll:ProcessAckAuthority"] ?? "The Operator Ops",
            ceoNotified = _configuration["PnrEmergencyPayroll:CeoNotified"],
            status = release.Phase.ToString()
        };

        using var request = new HttpRequestMessage(HttpMethod.Post, $"{_endpoint!.TrimEnd('/')}/api/payroll/emergency-case")
        {
            Content = JsonContent.Create(payload)
        };
        if (!string.IsNullOrWhiteSpace(_apiKey))
        {
            request.Headers.Add("X-API-Key", _apiKey);
            request.Headers.Add("X-KoreNet-Service-Key", _apiKey);
        }

        var response = await _httpClient.SendAsync(request, ct);
        if (!response.IsSuccessStatusCode)
        {
            var body = await response.Content.ReadAsStringAsync(ct);
            _logger.LogWarning("CRM emergency payroll case failed {Status}: {Body}", response.StatusCode, body);
            return null;
        }

        var result = await response.Content.ReadFromJsonAsync<CrmCaseResponse>(cancellationToken: ct);
        return result?.CaseId ?? release.TicketId;
    }

    public async Task<bool> RecordApprovalAsync(string crmCaseId, EmergencyPayrollApproveRequest approval, CancellationToken ct)
    {
        if (!IsConfigured) return false;

        using var request = new HttpRequestMessage(HttpMethod.Post, $"{_endpoint!.TrimEnd('/')}/api/payroll/emergency-case/{crmCaseId}/approve")
        {
            Content = JsonContent.Create(new
            {
                approvedBy = approval.ApprovedBy,
                statement = approval.ApprovalStatement,
                approvedAtUtc = DateTime.UtcNow
            })
        };
        if (!string.IsNullOrWhiteSpace(_apiKey))
        {
            request.Headers.Add("X-API-Key", _apiKey);
            request.Headers.Add("X-KoreNet-Service-Key", _apiKey);
        }

        var response = await _httpClient.SendAsync(request, ct);
        return response.IsSuccessStatusCode;
    }

    private sealed class CrmCaseResponse
    {
        public string? CaseId { get; set; }
    }
}
