using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreNet.JPM.VisibilityGodMode.Services
{
    public class VisibilityGodModeGrpcService
    {
        private readonly IVisibilityGodModeService _visibilityService;
        private readonly IAPOVisibilityService _apoService;
        private readonly ICinematicReportService _reportService;
        private readonly IDeepTraceService _traceService;
        private readonly IDashboardService _dashboardService;
        private readonly IAlertService _alertService;
        private readonly ILogger<VisibilityGodModeGrpcService> _logger;

        public VisibilityGodModeGrpcService(
            IVisibilityGodModeService visibilityService,
            IAPOVisibilityService apoService,
            ICinematicReportService reportService,
            IDeepTraceService traceService,
            IDashboardService dashboardService,
            IAlertService alertService,
            ILogger<VisibilityGodModeGrpcService> logger)
        {
            _visibilityService = visibilityService;
            _apoService = apoService;
            _reportService = reportService;
            _traceService = traceService;
            _dashboardService = dashboardService;
            _alertService = alertService;
            _logger = logger;
        }

        public async Task<VisibilityStatusResponse> GetVisibilityStatus(VisibilityStatusRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetVisibilityStatus called for {TransactionId}", request.TransactionId);
            
            var report = await _reportService.GetReportAsync(request.TransactionId, context.CancellationToken);
            
            return new VisibilityStatusResponse
            {
                Success = report.Success,
                TransactionId = request.TransactionId,
                Status = report.Success ? "VISIBLE" : "UNKNOWN"
            };
        }

        public async Task<APOPipelineResponse> GetAPOPipeline(APOPipelineRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetAPOPipeline called for {TransactionId}", request.TransactionId);
            
            var pipeline = await _apoService.GetAPOPipelineAsync(request.TransactionId, context.CancellationToken);
            
            return new APOPipelineResponse
            {
                Success = pipeline != null,
                TransactionId = request.TransactionId,
                CurrentState = pipeline?.Pipeline?.Stages?.Count > 0 ? "ACTIVE" : "UNKNOWN"
            };
        }

        public async Task<DeepTraceResponse> GetDeepTrace(DeepTraceRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetDeepTrace called for {TransactionId}", request.TransactionId);
            
            var traces = await _traceService.GetAllTracesAsync(request.TransactionId, context.CancellationToken);
            
            return new DeepTraceResponse
            {
                Success = traces.Success,
                TransactionId = request.TransactionId,
                TraceId = request.TransactionId
            };
        }

        public async Task<DashboardResponse> GetDashboard(DashboardRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetDashboard called for {UserId}", request.UserId);
            
            var dashboard = await _dashboardService.GetDashboardDataAsync(request.UserId, context.CancellationToken);
            
            return new DashboardResponse
            {
                Success = string.IsNullOrEmpty(dashboard.ErrorMessage),
                UserId = dashboard.UserId,
                TotalTransactions = dashboard.TotalTransactions
            };
        }

        public async Task<AlertsResponse> GetActiveAlerts(AlertsRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetActiveAlerts called");
            
            var alerts = await _alertService.GetActiveAlertsAsync(request.UserId, context.CancellationToken);
            
            return new AlertsResponse
            {
                Success = true,
                AlertCount = alerts.Count
            };
        }
    }

    // Request/Response DTOs for gRPC
    public class VisibilityStatusRequest { public string TransactionId { get; set; } = string.Empty; }
    public class VisibilityStatusResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class APOPipelineRequest { public string TransactionId { get; set; } = string.Empty; }
    public class APOPipelineResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public string CurrentState { get; set; } = string.Empty; }
    
    public class DeepTraceRequest { public string TransactionId { get; set; } = string.Empty; }
    public class DeepTraceResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public string TraceId { get; set; } = string.Empty; }
    
    public class DashboardRequest { public string UserId { get; set; } = string.Empty; }
    public class DashboardResponse { public bool Success { get; set; } public string UserId { get; set; } = string.Empty; public int TotalTransactions { get; set; } }
    
    public class AlertsRequest { public string? UserId { get; set; } }
    public class AlertsResponse { public bool Success { get; set; } public int AlertCount { get; set; } }
}
