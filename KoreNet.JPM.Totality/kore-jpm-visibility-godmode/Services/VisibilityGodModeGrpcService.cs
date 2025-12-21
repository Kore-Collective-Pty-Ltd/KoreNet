using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;
using KoreNet.JPM.VisibilityGodMode.Models;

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

        public async Task<GrpcVisibilityStatusResponse> GetVisibilityStatus(GrpcVisibilityStatusRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetVisibilityStatus called for {TransactionId}", request.TransactionId);
            
            var result = await _visibilityService.GetTransactionVisibilityAsync(request.TransactionId, context.CancellationToken);
            
            return new GrpcVisibilityStatusResponse
            {
                Success = result.Success,
                TransactionId = request.TransactionId,
                Status = result.Visibility?.Level.ToString() ?? "UNKNOWN"
            };
        }

        public async Task<GrpcAPOPipelineResponse> GetAPOPipeline(GrpcAPOPipelineRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetAPOPipeline called for {TransactionId}", request.TransactionId);
            
            var pipeline = await _apoService.GetAPOPipelineAsync(request.TransactionId, context.CancellationToken);
            
            return new GrpcAPOPipelineResponse
            {
                Success = pipeline.Success,
                TransactionId = request.TransactionId,
                CurrentState = pipeline.Pipeline?.CurrentState.ToString() ?? "UNKNOWN"
            };
        }

        public async Task<GrpcDeepTraceResponse> GetDeepTrace(GrpcDeepTraceRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetDeepTrace called for {TransactionId}", request.TransactionId);
            
            var trace = await _traceService.GetAllTracesAsync(request.TransactionId, context.CancellationToken);
            
            return new GrpcDeepTraceResponse
            {
                Success = trace.Success,
                TransactionId = request.TransactionId,
                TraceId = trace.TransactionId
            };
        }

        public async Task<GrpcDashboardResponse> GetDashboard(GrpcDashboardRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetDashboard called for {UserId}", request.UserId);
            
            var dashboard = await _dashboardService.GetDashboardDataAsync(request.UserId, context.CancellationToken);
            
            return new GrpcDashboardResponse
            {
                Success = string.IsNullOrEmpty(dashboard.ErrorMessage),
                UserId = dashboard.UserId,
                TotalTransactions = dashboard.TotalTransactions
            };
        }

        public async Task<GrpcAlertsResponse> GetActiveAlerts(GrpcAlertsRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetActiveAlerts called");
            
            var alerts = await _alertService.GetActiveAlertsAsync(request.UserId, context.CancellationToken);
            
            return new GrpcAlertsResponse
            {
                Success = true,
                AlertCount = alerts.Count
            };
        }
    }

    // gRPC Request/Response DTOs (prefixed with Grpc to avoid conflicts with Models)
    public class GrpcVisibilityStatusRequest { public string TransactionId { get; set; } = string.Empty; }
    public class GrpcVisibilityStatusResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class GrpcAPOPipelineRequest { public string TransactionId { get; set; } = string.Empty; }
    public class GrpcAPOPipelineResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public string CurrentState { get; set; } = string.Empty; }
    
    public class GrpcDeepTraceRequest { public string TransactionId { get; set; } = string.Empty; }
    public class GrpcDeepTraceResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; public string TraceId { get; set; } = string.Empty; }
    
    public class GrpcDashboardRequest { public string UserId { get; set; } = string.Empty; }
    public class GrpcDashboardResponse { public bool Success { get; set; } public string UserId { get; set; } = string.Empty; public int TotalTransactions { get; set; } }
    
    public class GrpcAlertsRequest { public string? UserId { get; set; } }
    public class GrpcAlertsResponse { public bool Success { get; set; } public int AlertCount { get; set; } }
}
