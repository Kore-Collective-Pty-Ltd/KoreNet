using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using KoreNet.API.Models;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IKorePayXService
    {
        Task<CrossBorderPaymentResult> ProcessCrossBorderPaymentAsync(CrossBorderPaymentRequest request);
        Task<PaymentRailStatus> GetPaymentRailStatusAsync(string railId);
        Task<List<PaymentRail>> GetAvailablePaymentRailsAsync(string sourceCurrency, string targetCurrency);
        Task<PaymentRouteOptimization> OptimizePaymentRouteAsync(PaymentRouteRequest request);
    }

    public class KorePayXService : IKorePayXService
    {
        private readonly ILogger<KorePayXService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IElectronicSovereignCloudsService _escService;
        private readonly IUniversalPaymentGatewayService _universalPaymentGateway;
        private readonly IUniversalSettlementService _universalSettlement;
        private readonly IUniversalPaymentReconcilerService _universalReconciler;

        public KorePayXService(
            ILogger<KorePayXService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IElectronicSovereignCloudsService escService,
            IUniversalPaymentGatewayService universalPaymentGateway,
            IUniversalSettlementService universalSettlement,
            IUniversalPaymentReconcilerService universalReconciler)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _escService = escService;
            _universalPaymentGateway = universalPaymentGateway;
            _universalSettlement = universalSettlement;
            _universalReconciler = universalReconciler;
        }

        public async Task<CrossBorderPaymentResult> ProcessCrossBorderPaymentAsync(CrossBorderPaymentRequest request)
        {
            var paymentId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            
            await _auditTrail.LogAsync("KorePayXCrossBorderPayment", new
            {
                paymentId,
                sourceCountry = request.SourceCountry,
                targetCountry = request.TargetCountry,
                amount = request.Amount,
                currency = request.Currency
            });

            _logger.LogInformation("Processing cross-border payment {PaymentId} from {Source} to {Target} for {Amount} {Currency} via Universal services", 
                paymentId, request.SourceCountry, request.TargetCountry, request.Amount, request.Currency);

            var sourceCompliance = await _escService.ValidateJurisdictionalComplianceAsync(request.SourceCountry, "CROSS_BORDER_PAYMENT");
            var targetCompliance = await _escService.ValidateJurisdictionalComplianceAsync(request.TargetCountry, "CROSS_BORDER_PAYMENT");

            if (!sourceCompliance.IsValid || !targetCompliance.IsValid)
            {
                return new CrossBorderPaymentResult
                {
                    PaymentId = paymentId,
                    IsSuccessful = false,
                    ErrorMessage = "Jurisdictional compliance validation failed",
                    ProcessedAt = DateTime.UtcNow
                };
            }

            var routeOptimization = await OptimizePaymentRouteAsync(new PaymentRouteRequest
            {
                SourceCountry = request.SourceCountry,
                TargetCountry = request.TargetCountry,
                Amount = request.Amount,
                Currency = request.Currency,
                Priority = request.Priority
            });

            var paymentChannel = MapRailToChannel(routeOptimization.OptimalRail);
            var universalPaymentRequest = new UniversalPaymentRequest
            {
                PaymentId = paymentId,
                Amount = request.Amount,
                Currency = request.Currency,
                SourceAccount = $"{request.SourceCountry}-SOURCE",
                DestinationAccount = request.BeneficiaryAccount,
                Channel = paymentChannel,
                InitiatorId = "korepayx-orchestrator"
            };

            var gatewayResult = await _universalPaymentGateway.ProcessPaymentAsync(universalPaymentRequest, CancellationToken.None);

            _ = Task.Run(async () =>
            {
                try
                {
                    await Task.Delay(TimeSpan.FromSeconds(30));
                    await _universalReconciler.ReconcilePaymentAsync(paymentId, CancellationToken.None);
                    _logger.LogInformation("Payment {PaymentId} reconciled successfully", paymentId);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to reconcile payment {PaymentId}", paymentId);
                }
            });

            var ullRouting = gatewayResult.RoutingPath ?? await ProcessULLOptimizedRoutingAsync(request, routeOptimization);
            var settlementTime = CalculateSettlementTime(routeOptimization.OptimalRail);
            var fees = CalculateCrossBorderFees(request.Amount, routeOptimization.OptimalRail);

            return new CrossBorderPaymentResult
            {
                PaymentId = paymentId,
                IsSuccessful = gatewayResult.Success,
                SourceCountry = request.SourceCountry,
                TargetCountry = request.TargetCountry,
                Amount = request.Amount,
                Currency = request.Currency,
                OptimalRail = routeOptimization.OptimalRail,
                SettlementTime = settlementTime,
                Fees = fees,
                ULLRouting = ullRouting,
                ProcessedAt = DateTime.UtcNow,
                ErrorMessage = gatewayResult.ErrorMessage
            };
        }

        private PaymentChannel MapRailToChannel(PaymentRail rail)
        {
            return rail.RailId switch
            {
                "SWIFT-MT103" => PaymentChannel.SWIFT,
                "ULL-QUANTUM" => PaymentChannel.RTP,
                "CBDC-BRIDGE" => PaymentChannel.CBDC,
                _ => PaymentChannel.SWIFT
            };
        }

        public async Task<PaymentRailStatus> GetPaymentRailStatusAsync(string railId)
        {
            var all = BuildPaymentRailCatalog(null, null);
            var rail = all.FirstOrDefault(r => r.RailId == railId);
            if (rail == null)
            {
                return new PaymentRailStatus
                {
                    RailId = railId,
                    Status = "UNKNOWN",
                    LastUpdated = DateTime.UtcNow
                };
            }

            // Operational health derived from rail characteristics
            var load = railId switch
            {
                "SWIFT-MT103"   => 0.62,
                "ULL-QUANTUM"   => 0.35,
                "CBDC-BRIDGE"   => 0.48,
                "SEPA-INSTANT"  => 0.71,
                "CHAPS"         => 0.55,
                "FEDWIRE"       => 0.68,
                "CHIPS"         => 0.59,
                "ACH"           => 0.44,
                _               => 0.50
            };

            await _auditTrail.LogAsync("PaymentRailStatusQueried", new { railId, status = "ACTIVE", load });

            return new PaymentRailStatus
            {
                RailId = railId,
                Status = rail.IsActive ? "ACTIVE" : "INACTIVE",
                Availability = rail.IsActive ? 99.9 - (load * 5) : 0,
                AverageSettlementTime = rail.AverageSettlementTime,
                CurrentLoad = load,
                LastUpdated = DateTime.UtcNow
            };
        }

        public async Task<List<PaymentRail>> GetAvailablePaymentRailsAsync(string sourceCurrency, string targetCurrency)
        {
            _logger.LogInformation("Fetching available payment rails for {Source} -> {Target}", sourceCurrency, targetCurrency);

            var rails = BuildPaymentRailCatalog(sourceCurrency, targetCurrency);

            await _auditTrail.LogAsync("PaymentRailsQueried", new
            {
                sourceCurrency,
                targetCurrency,
                count = rails.Count,
                timestamp = DateTime.UtcNow
            });

            return rails;
        }

        private static List<PaymentRail> BuildPaymentRailCatalog(string? sourceCurrency, string? targetCurrency)
        {
            var all = new List<PaymentRail>
            {
                new() { RailId = "SWIFT-MT103",  Name = "SWIFT MT103 Wire",           SourceCurrency = "*",   TargetCurrency = "*",   AverageSettlementTime = TimeSpan.FromHours(24), FeePercentage = 0.25, IsActive = true  },
                new() { RailId = "ULL-QUANTUM",  Name = "KoreNet ULL Quantum Rail",   SourceCurrency = "*",   TargetCurrency = "*",   AverageSettlementTime = TimeSpan.FromSeconds(3), FeePercentage = 0.05, IsActive = true  },
                new() { RailId = "CBDC-BRIDGE",  Name = "CBDC Bridge Protocol",       SourceCurrency = "*",   TargetCurrency = "*",   AverageSettlementTime = TimeSpan.FromSeconds(30), FeePercentage = 0.08, IsActive = true  },
                new() { RailId = "SEPA-INSTANT", Name = "SEPA Instant Credit",        SourceCurrency = "EUR", TargetCurrency = "EUR", AverageSettlementTime = TimeSpan.FromSeconds(10), FeePercentage = 0.10, IsActive = true  },
                new() { RailId = "CHAPS",        Name = "CHAPS UK Same-Day",          SourceCurrency = "GBP", TargetCurrency = "GBP", AverageSettlementTime = TimeSpan.FromHours(2),  FeePercentage = 0.15, IsActive = true  },
                new() { RailId = "FEDWIRE",      Name = "Fedwire Funds Service",      SourceCurrency = "USD", TargetCurrency = "USD", AverageSettlementTime = TimeSpan.FromMinutes(30), FeePercentage = 0.12, IsActive = true  },
                new() { RailId = "CHIPS",        Name = "CHIPS Large-Value",          SourceCurrency = "USD", TargetCurrency = "USD", AverageSettlementTime = TimeSpan.FromHours(4),  FeePercentage = 0.18, IsActive = true  },
                new() { RailId = "ACH",          Name = "ACH Next-Day",               SourceCurrency = "USD", TargetCurrency = "USD", AverageSettlementTime = TimeSpan.FromDays(1),   FeePercentage = 0.03, IsActive = true  },
                new() { RailId = "RIX-RTGS",     Name = "RIX Real-Time Gross",        SourceCurrency = "SEK", TargetCurrency = "SEK", AverageSettlementTime = TimeSpan.FromMinutes(15), FeePercentage = 0.11, IsActive = true  },
                new() { RailId = "TARGET2",      Name = "TARGET2 Euro RTGS",          SourceCurrency = "EUR", TargetCurrency = "EUR", AverageSettlementTime = TimeSpan.FromHours(1),  FeePercentage = 0.14, IsActive = true  }
            };

            if (string.IsNullOrEmpty(sourceCurrency) || string.IsNullOrEmpty(targetCurrency))
                return all;

            return all.Where(r =>
                (r.SourceCurrency == "*" || r.SourceCurrency == sourceCurrency) &&
                (r.TargetCurrency == "*" || r.TargetCurrency == targetCurrency)
            ).ToList();
        }

        public async Task<PaymentRouteOptimization> OptimizePaymentRouteAsync(PaymentRouteRequest request)
        {
            var optimizationId = _koreIdService.GenerateKoreId(KoreIdType.Entity);
            
            await _auditTrail.LogAsync("PaymentRouteOptimization", new
            {
                optimizationId,
                sourceCountry = request.SourceCountry,
                targetCountry = request.TargetCountry,
                amount = request.Amount,
                priority = request.Priority
            });

            var availableRails = await GetAvailablePaymentRailsAsync(request.Currency, request.Currency);
            var optimalRail = SelectOptimalRail(availableRails, request.Priority, request.Amount);
            var alternativeRoutes = GenerateAlternativeRoutes(availableRails, optimalRail);

            return new PaymentRouteOptimization
            {
                OptimizationId = optimizationId,
                OptimalRail = optimalRail,
                AlternativeRoutes = alternativeRoutes,
                EstimatedSavings = CalculateEstimatedSavings(optimalRail, availableRails),
                OptimizedAt = DateTime.UtcNow
            };
        }

        private PaymentRail SelectOptimalRail(List<PaymentRail> rails, PaymentPriority priority, decimal amount)
        {
            return priority switch
            {
                PaymentPriority.Speed => rails.OrderBy(r => r.AverageSettlementTime).First(),
                PaymentPriority.Cost => rails.OrderBy(r => r.FeePercentage).First(),
                PaymentPriority.Reliability => rails.OrderByDescending(r => r.IsActive).First(),
                _ => rails.OrderBy(r => r.FeePercentage * (double)amount + r.AverageSettlementTime.TotalSeconds).First()
            };
        }

        private List<PaymentRail> GenerateAlternativeRoutes(List<PaymentRail> allRails, PaymentRail optimal)
        {
            return allRails.Where(r => r.RailId != optimal.RailId).Take(2).ToList();
        }

        private decimal CalculateEstimatedSavings(PaymentRail optimal, List<PaymentRail> alternatives)
        {
            if (!alternatives.Any()) return 0;
            var averageFee = alternatives.Average(r => r.FeePercentage);
            return (decimal)(averageFee - optimal.FeePercentage);
        }

        private async Task<string> ProcessULLOptimizedRoutingAsync(CrossBorderPaymentRequest request, PaymentRouteOptimization optimization)
        {
            // Build a deterministic ULL routing path from the optimal rail and region metadata
            var sourceLeg = $"ULL:{request.SourceCountry?.ToUpperInvariant() ?? "ZA"}:NODE-01";
            var hubLeg = $"ULL:HUB:{optimization.OptimalRail.RailId}";
            var destLeg = $"ULL:{request.TargetCountry?.ToUpperInvariant() ?? "ZA"}:NODE-01";
            var path = $"{sourceLeg} -> {hubLeg} -> {destLeg}";

            await _auditTrail.LogAsync("ULLOptimizedRoutingResolved", new
            {
                sourceCountry = request.SourceCountry,
                targetCountry = request.TargetCountry,
                sourceLeg,
                hubLeg,
                destLeg,
                railId = optimization.OptimalRail.RailId,
                timestamp = DateTime.UtcNow
            });

            return path;
        }

        private TimeSpan CalculateSettlementTime(PaymentRail rail)
        {
            return rail.AverageSettlementTime;
        }

        private decimal CalculateCrossBorderFees(decimal amount, PaymentRail rail)
        {
            return amount * (decimal)rail.FeePercentage / 100;
        }
    }

    public enum PaymentPriority
    {
        Speed,
        Cost,
        Reliability,
        Balanced
    }

    public class CrossBorderPaymentRequest
    {
        public string SourceCountry { get; set; } = string.Empty;
        public string TargetCountry { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public PaymentPriority Priority { get; set; } = PaymentPriority.Balanced;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string Purpose { get; set; } = string.Empty;
    }

    public class CrossBorderPaymentResult
    {
        public string PaymentId { get; set; } = string.Empty;
        public bool IsSuccessful { get; set; }
        public string SourceCountry { get; set; } = string.Empty;
        public string TargetCountry { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public PaymentRail? OptimalRail { get; set; }
        public TimeSpan SettlementTime { get; set; }
        public decimal Fees { get; set; }
        public string ULLRouting { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class PaymentRail
    {
        public string RailId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string SourceCurrency { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty;
        public TimeSpan AverageSettlementTime { get; set; }
        public double FeePercentage { get; set; }
        public bool IsActive { get; set; }
    }

    public class PaymentRailStatus
    {
        public string RailId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public double Availability { get; set; }
        public TimeSpan AverageSettlementTime { get; set; }
        public double CurrentLoad { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class PaymentRouteRequest
    {
        public string SourceCountry { get; set; } = string.Empty;
        public string TargetCountry { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public PaymentPriority Priority { get; set; } = PaymentPriority.Balanced;
    }

    public class PaymentRouteOptimization
    {
        public string OptimizationId { get; set; } = string.Empty;
        public PaymentRail OptimalRail { get; set; } = new();
        public List<PaymentRail> AlternativeRoutes { get; set; } = new();
        public decimal EstimatedSavings { get; set; }
        public DateTime OptimizedAt { get; set; }
    }
}
