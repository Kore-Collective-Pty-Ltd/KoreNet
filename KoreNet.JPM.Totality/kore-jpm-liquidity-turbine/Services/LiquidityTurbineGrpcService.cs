using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;
using KoreNet.JPM.LiquidityTurbine.Models;

namespace KoreNet.JPM.LiquidityTurbine.Services
{
    public class LiquidityTurbineGrpcService
    {
        private readonly ILiquidityTurbineService _turbineService;
        private readonly IULLBroadcastService _ullService;
        private readonly ILiquidityPoolService _poolService;
        private readonly ILiquidityOptimizationService _optimizationService;
        private readonly ICashPositionService _cashPositionService;
        private readonly ILogger<LiquidityTurbineGrpcService> _logger;

        public LiquidityTurbineGrpcService(
            ILiquidityTurbineService turbineService,
            IULLBroadcastService ullService,
            ILiquidityPoolService poolService,
            ILiquidityOptimizationService optimizationService,
            ICashPositionService cashPositionService,
            ILogger<LiquidityTurbineGrpcService> logger)
        {
            _turbineService = turbineService;
            _ullService = ullService;
            _poolService = poolService;
            _optimizationService = optimizationService;
            _cashPositionService = cashPositionService;
            _logger = logger;
        }

        public async Task<GrpcLiquidityStatusResponse> GetLiquidityStatus(GrpcLiquidityStatusRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetLiquidityStatus called for {AccountId}", request.AccountId);
            
            var result = await _turbineService.GetLiquidityStatusAsync(request.AccountId, context.CancellationToken);
            
            return new GrpcLiquidityStatusResponse
            {
                Success = result.Success,
                AccountId = request.AccountId,
                Status = result.Status?.TotalLiquidity.ToString() ?? "0"
            };
        }

        public async Task<GrpcPoolResponse> GetPool(GrpcPoolRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetPool called for {PoolId}", request.PoolId);
            
            var pool = await _poolService.GetPoolAsync(request.PoolId, context.CancellationToken);
            
            return new GrpcPoolResponse
            {
                Success = pool != null,
                PoolId = request.PoolId,
                TotalLiquidity = pool?.TotalCapacity ?? 0m
            };
        }

        public async Task<GrpcOptimizeResponse> OptimizeLiquidity(GrpcOptimizeRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC OptimizeLiquidity called for {PortfolioId}", request.PortfolioId);
            
            var result = await _optimizationService.OptimizeLiquidityAsync(request.PortfolioId, context.CancellationToken);
            
            return new GrpcOptimizeResponse
            {
                Success = result.Success,
                OptimizationId = result.OptimizationId,
                Status = result.Status
            };
        }

        public async Task<GrpcCashPositionResponse> GetCashPosition(GrpcCashPositionRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetCashPosition called for {AccountId} {Currency}", request.AccountId, request.Currency);
            
            var position = await _cashPositionService.GetCashPositionAsync(request.AccountId, request.Currency, context.CancellationToken);
            
            return new GrpcCashPositionResponse
            {
                Success = string.IsNullOrEmpty(position.ErrorMessage),
                AccountId = position.AccountId,
                Currency = position.Currency,
                CurrentBalance = position.CurrentBalance,
                AvailableBalance = position.AvailableBalance
            };
        }

        public async Task<GrpcULLBroadcastResponse> BroadcastULL(GrpcULLBroadcastRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC BroadcastULL called for {TransactionId}", request.TransactionId);
            
            var result = await _ullService.BroadcastLiquidityEventAsync(new LiquidityEvent
            {
                EventType = "LIQUIDITY_UPDATE",
                AccountId = request.TransactionId,
                Timestamp = System.DateTime.UtcNow
            }, context.CancellationToken);
            
            return new GrpcULLBroadcastResponse
            {
                Success = result.Success,
                TransactionId = request.TransactionId
            };
        }
    }

    // gRPC Request/Response DTOs (prefixed with Grpc to avoid conflicts with Models)
    public class GrpcLiquidityStatusRequest { public string AccountId { get; set; } = string.Empty; }
    public class GrpcLiquidityStatusResponse { public bool Success { get; set; } public string AccountId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class GrpcPoolRequest { public string PoolId { get; set; } = string.Empty; }
    public class GrpcPoolResponse { public bool Success { get; set; } public string PoolId { get; set; } = string.Empty; public decimal TotalLiquidity { get; set; } }
    
    public class GrpcOptimizeRequest { public string PortfolioId { get; set; } = string.Empty; }
    public class GrpcOptimizeResponse { public bool Success { get; set; } public string OptimizationId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class GrpcCashPositionRequest { public string AccountId { get; set; } = string.Empty; public string Currency { get; set; } = string.Empty; }
    public class GrpcCashPositionResponse { public bool Success { get; set; } public string AccountId { get; set; } = string.Empty; public string Currency { get; set; } = string.Empty; public decimal CurrentBalance { get; set; } public decimal AvailableBalance { get; set; } }
    
    public class GrpcULLBroadcastRequest { public string TransactionId { get; set; } = string.Empty; }
    public class GrpcULLBroadcastResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; }
}
