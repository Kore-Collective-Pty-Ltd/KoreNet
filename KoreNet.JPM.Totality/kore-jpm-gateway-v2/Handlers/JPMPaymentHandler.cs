using KoreNet.JPM.Gateway.Services;
using KoreNet.JPM.Gateway.Models;

namespace KoreNet.JPM.Gateway.Handlers;

public interface IJPMPaymentHandler
{
    Task<JPMPaymentResult> ProcessPaymentAsync(JPMPaymentRequest request);
    Task<JPMPaymentStatus> GetPaymentStatusAsync(string paymentId);
    Task<JPMPaymentResult> CancelPaymentAsync(string paymentId, string reason);
}

public interface IJPMSettlementHandler
{
    Task<SettlementResult> ProcessSettlementAsync(SettlementRequest request);
    Task<SettlementResult> GetSettlementStatusAsync(string settlementId);
}

public interface IJPMVisibilityHandler
{
    Task<VisibilityReport> GetTransactionVisibilityAsync(string transactionId);
    Task<APOStateReport> GetAPOStateAsync(string transactionId);
}

public interface IJPMRegulatorHandler
{
    Task<ComplianceResult> ValidateComplianceAsync(ComplianceRequest request);
    Task<RegulatoryReport> GenerateRegulatoryReportAsync(string transactionId);
}

public class JPMPaymentHandler : IJPMPaymentHandler
{
    private readonly IJPMPaymentGatewayService _paymentGatewayService;
    private readonly IJPMComplianceService _complianceService;
    private readonly ILogger<JPMPaymentHandler> _logger;

    public JPMPaymentHandler(
        IJPMPaymentGatewayService paymentGatewayService,
        IJPMComplianceService complianceService,
        ILogger<JPMPaymentHandler> logger)
    {
        _paymentGatewayService = paymentGatewayService;
        _complianceService = complianceService;
        _logger = logger;
    }

    public async Task<JPMPaymentResult> ProcessPaymentAsync(JPMPaymentRequest request)
    {
        _logger.LogInformation("Processing payment request");
        return await _paymentGatewayService.InitiatePaymentAsync(request);
    }

    public async Task<JPMPaymentStatus> GetPaymentStatusAsync(string paymentId)
    {
        return await _paymentGatewayService.GetPaymentStatusAsync(paymentId);
    }

    public async Task<JPMPaymentResult> CancelPaymentAsync(string paymentId, string reason)
    {
        return await _paymentGatewayService.CancelPaymentAsync(paymentId, reason);
    }
}

public class JPMSettlementHandler : IJPMSettlementHandler
{
    private readonly IJPMSettlementService _settlementService;
    private readonly ILogger<JPMSettlementHandler> _logger;

    public JPMSettlementHandler(
        IJPMSettlementService settlementService,
        ILogger<JPMSettlementHandler> logger)
    {
        _settlementService = settlementService;
        _logger = logger;
    }

    public async Task<SettlementResult> ProcessSettlementAsync(SettlementRequest request)
    {
        _logger.LogInformation("Processing settlement request: {SettlementId}", request.SettlementId);
        var jpmResult = await _settlementService.ProcessSettlementAsync(new JPMSettlementRequest
        {
            SettlementId = request.SettlementId,
            PaymentId = request.PaymentId,
            Amount = request.Amount,
            Currency = request.Currency
        });
        return MapSettlement(jpmResult.SettlementId, jpmResult.Status);
    }

    public async Task<SettlementResult> GetSettlementStatusAsync(string settlementId)
    {
        var status = await _settlementService.GetSettlementStatusAsync(settlementId);
        return MapSettlement(status.SettlementId, status.Status);
    }

    // Maps the settlement backend's string status onto the handler contract.
    // Unknown / unconfirmed statuses fail closed (Failed, Success=false) rather
    // than reporting a fabricated success.
    private static SettlementResult MapSettlement(string settlementId, string? status)
    {
        var mapped = (status ?? string.Empty).ToUpperInvariant() switch
        {
            "PROCESSED" or "COMPLETED" or "SETTLED" => SettlementStatusEnum.Completed,
            "PROCESSING" => SettlementStatusEnum.Processing,
            "PENDING" => SettlementStatusEnum.Pending,
            "CANCELLED" or "CANCELED" => SettlementStatusEnum.Cancelled,
            _ => SettlementStatusEnum.Failed
        };
        return new SettlementResult
        {
            Success = mapped == SettlementStatusEnum.Completed,
            SettlementId = settlementId,
            Status = mapped,
            Message = status
        };
    }
}

public class JPMVisibilityHandler : IJPMVisibilityHandler
{
    private readonly IOmniViewGodModeService _omniViewService;
    private readonly ILogger<JPMVisibilityHandler> _logger;

    public JPMVisibilityHandler(
        IOmniViewGodModeService omniViewService,
        ILogger<JPMVisibilityHandler> logger)
    {
        _omniViewService = omniViewService;
        _logger = logger;
    }

    public async Task<VisibilityReport> GetTransactionVisibilityAsync(string transactionId)
    {
        _logger.LogInformation("Getting visibility for transaction: {TransactionId}", transactionId);
        var v = await _omniViewService.GetTransactionVisibilityAsync(transactionId);
        return new VisibilityReport
        {
            TransactionId = v.TransactionId,
            CurrentState = v.IsVisible ? $"VISIBLE:{v.VisibilityLevel}" : "NOT_VISIBLE",
            Timestamp = v.LastUpdated,
            Events = (v.Restrictions ?? new List<string>()).Select(r => new VisibilityEvent
            {
                EventType = "RESTRICTION",
                Timestamp = v.LastUpdated,
                Description = r
            }).ToList()
        };
    }

    public async Task<APOStateReport> GetAPOStateAsync(string transactionId)
    {
        var apo = await _omniViewService.GetAPOStateAsync(transactionId);
        return new APOStateReport
        {
            TransactionId = apo.TransactionId,
            APOState = apo.CurrentState.ToString(),
            StateTimestamp = DateTime.UtcNow,
            Transitions = (apo.StateHistory ?? new List<KoreNet.JPM.Gateway.Models.APOStateTransition>()).Select(t => new APOStateTransition
            {
                FromState = t.FromState.ToString(),
                ToState = t.ToState.ToString(),
                Timestamp = t.TransitionedAt,
                Reason = t.Reason ?? string.Empty
            }).ToList()
        };
    }
}

public class JPMRegulatorHandler : IJPMRegulatorHandler
{
    private readonly IRegulatorHologramService _regulatorService;
    private readonly ILogger<JPMRegulatorHandler> _logger;

    public JPMRegulatorHandler(
        IRegulatorHologramService regulatorService,
        ILogger<JPMRegulatorHandler> logger)
    {
        _regulatorService = regulatorService;
        _logger = logger;
    }

    public async Task<ComplianceResult> ValidateComplianceAsync(ComplianceRequest request)
    {
        _logger.LogInformation("Validating compliance for: {TransactionId}", request.TransactionId);
        var regulator = MapJurisdictionToRegulator(request.Jurisdiction);
        var result = await _regulatorService.ValidateRegulatorComplianceAsync(request.TransactionId, regulator);
        var checks = result.ComplianceChecks ?? new List<ComplianceCheck>();
        var compliant = result.Success
            && string.Equals(result.OverallStatus, "COMPLIANT", StringComparison.OrdinalIgnoreCase)
            && checks.All(c => c.Passed);
        return new ComplianceResult
        {
            Success = result.Success,
            IsCompliant = compliant,
            RejectionReason = compliant
                ? null
                : (result.ErrorMessage ?? result.OverallStatus ?? "Regulator validation did not confirm COMPLIANT"),
            Warnings = checks.Where(c => !c.Passed)
                .Select(c => $"{c.CheckName}: {c.Details}")
                .ToList()
        };
    }

    public async Task<RegulatoryReport> GenerateRegulatoryReportAsync(string transactionId)
    {
        var result = await _regulatorService.GenerateRegulatorReportAsync(new RegulatorReportRequest
        {
            TransactionId = transactionId,
            Regulator = RegulatorType.SARB,
            ReportType = "STANDARD"
        });
        if (!result.Success || result.Report is null)
            throw new InvalidOperationException(
                $"Regulator report generation failed for {transactionId}: {result.ErrorMessage ?? "no report returned"} (fail-closed).");

        var report = result.Report;
        return new RegulatoryReport
        {
            TransactionId = report.TransactionId,
            ReportType = report.ReportType,
            GeneratedAt = report.GeneratedAt,
            Content = System.Text.Json.JsonSerializer.Serialize(report.Sections ?? new List<ReportSection>())
        };
    }

    // Resolves the compliance jurisdiction to the governing regulator. Unknown
    // jurisdictions fall back to the home regulator (SARB) so validation still
    // runs against a real regulator rather than being skipped.
    private static RegulatorType MapJurisdictionToRegulator(string? jurisdiction)
        => (jurisdiction ?? string.Empty).Trim().ToUpperInvariant() switch
        {
            "ZA" or "SOUTH AFRICA" or "SARB" => RegulatorType.SARB,
            "US" or "USA" or "UNITED STATES" or "FED" => RegulatorType.FED,
            "EU" or "ECB" or "EUROZONE" => RegulatorType.ECB,
            "GB" or "UK" or "UNITED KINGDOM" or "BOE" => RegulatorType.BOE,
            "HK" or "HONG KONG" or "HKMA" => RegulatorType.HKMA,
            "SG" or "SINGAPORE" or "MAS" => RegulatorType.MAS,
            "CH" or "SWITZERLAND" or "FINMA" => RegulatorType.FINMA,
            "AU" or "AUSTRALIA" or "APRA" => RegulatorType.APRA,
            "JP" or "JAPAN" or "FSA" => RegulatorType.FSA,
            _ => RegulatorType.SARB
        };
}

public class VisibilityReport
{
    public string TransactionId { get; set; } = string.Empty;
    public string CurrentState { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public List<VisibilityEvent> Events { get; set; } = new();
}

public class VisibilityEvent
{
    public string EventType { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Description { get; set; } = string.Empty;
}

public class APOStateReport
{
    public string TransactionId { get; set; } = string.Empty;
    public string APOState { get; set; } = string.Empty;
    public DateTime StateTimestamp { get; set; }
    public List<APOStateTransition> Transitions { get; set; } = new();
}

public class APOStateTransition
{
    public string FromState { get; set; } = string.Empty;
    public string ToState { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string Reason { get; set; } = string.Empty;
}

public class ComplianceRequest
{
    public string TransactionId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
}

public class ComplianceResult
{
    public bool Success { get; set; }
    public bool IsCompliant { get; set; }
    public string? RejectionReason { get; set; }
    public List<string> Warnings { get; set; } = new();
}

public class RegulatoryReport
{
    public string TransactionId { get; set; } = string.Empty;
    public string ReportType { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; }
    public string Content { get; set; } = string.Empty;
}

public class SettlementRequest
{
    public string SettlementId { get; set; } = string.Empty;
    public string PaymentId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
}

public class SettlementResult
{
    public bool Success { get; set; }
    public string SettlementId { get; set; } = string.Empty;
    public SettlementStatusEnum Status { get; set; }
    public string? Message { get; set; }
}

public enum SettlementStatusEnum
{
    Pending,
    Processing,
    Completed,
    Failed,
    Cancelled
}
