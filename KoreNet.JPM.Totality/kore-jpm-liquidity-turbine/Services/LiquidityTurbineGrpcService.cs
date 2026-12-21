using System.Threading.Tasks;
using Grpc.Core;
using Microsoft.Extensions.Logging;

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

        public async Task<LiquidityStatusResponse> GetLiquidityStatus(LiquidityStatusRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetLiquidityStatus called for {PortfolioId}", request.PortfolioId);
            
            var status = await _turbineService.GetLiquidityStatusAsync(request.PortfolioId, context.CancellationToken);
            
            return new LiquidityStatusResponse
            {
                Success = status != null,
                PortfolioId = request.PortfolioId,
                Status = status?.Success == true ? "ACTIVE" : "UNKNOWN"
            };
        }

        public async Task<PoolResponse> GetPool(PoolRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetPool called for {PoolId}", request.PoolId);
            
            var pool = await _poolService.GetPoolAsync(request.PoolId, context.CancellationToken);
            
            return new PoolResponse
            {
                Success = pool != null,
                PoolId = request.PoolId,
                TotalLiquidity = pool?.AvailableCapacity ?? 0m
            };
        }

        public async Task<OptimizeResponse> OptimizeLiquidity(OptimizeRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC OptimizeLiquidity called for {PortfolioId}", request.PortfolioId);
            
            var result = await _optimizationService.OptimizeLiquidityAsync(request.PortfolioId, context.CancellationToken);
            
            return new OptimizeResponse
            {
                Success = result.Success,
                OptimizationId = result.OptimizationId,
                Status = result.Status
            };
        }

        public async Task<CashPositionResponse> GetCashPosition(CashPositionRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC GetCashPosition called for {AccountId} {Currency}", request.AccountId, request.Currency);
            
            var position = await _cashPositionService.GetCashPositionAsync(request.AccountId, request.Currency, context.CancellationToken);
            
            return new CashPositionResponse
            {
                Success = string.IsNullOrEmpty(position.ErrorMessage),
                AccountId = position.AccountId,
                Currency = position.Currency,
                CurrentBalance = position.CurrentBalance,
                AvailableBalance = position.AvailableBalance
            };
        }

        public async Task<ULLBroadcastResponse> BroadcastULL(ULLBroadcastRequest request, ServerCallContext context)
        {
            _logger.LogInformation("gRPC BroadcastULL called for {TransactionId}", request.TransactionId);
            
            var broadcastResult = await _ullService.BroadcastToAllNodesAsync(new Models.ULLMessage
            {
                MessageId = request.TransactionId,
                MessageType = "BROADCAST",
                Source = "gRPC",
                Timestamp = System.DateTime.UtcNow
            }, context.CancellationToken);
            
            return new ULLBroadcastResponse
            {
                Success = broadcastResult.Success,
                TransactionId = request.TransactionId
            };
        }
    }

    // Request/Response DTOs for gRPC
    public class LiquidityStatusRequest { public string PortfolioId { get; set; } = string.Empty; }
    public class LiquidityStatusResponse { public bool Success { get; set; } public string PortfolioId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class PoolRequest { public string PoolId { get; set; } = string.Empty; }
    public class PoolResponse { public bool Success { get; set; } public string PoolId { get; set; } = string.Empty; public decimal TotalLiquidity { get; set; } }
    
    public class OptimizeRequest { public string PortfolioId { get; set; } = string.Empty; }
    public class OptimizeResponse { public bool Success { get; set; } public string OptimizationId { get; set; } = string.Empty; public string Status { get; set; } = string.Empty; }
    
    public class CashPositionRequest { public string AccountId { get; set; } = string.Empty; public string Currency { get; set; } = string.Empty; }
    public class CashPositionResponse { public bool Success { get; set; } public string AccountId { get; set; } = string.Empty; public string Currency { get; set; } = string.Empty; public decimal CurrentBalance { get; set; } public decimal AvailableBalance { get; set; } }
    
    public class ULLBroadcastRequest { public string TransactionId { get; set; } = string.Empty; }
    public class ULLBroadcastResponse { public bool Success { get; set; } public string TransactionId { get; set; } = string.Empty; }
}
