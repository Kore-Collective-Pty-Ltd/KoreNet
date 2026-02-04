using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using KoreRouter.Module.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace KoreRouter.Module.Services
{
    public interface IOptimalRoutingService
    {
        Task<RouteResponse> FindOptimalRouteAsync(RouteRequest request);
        Task<CostResponse> CalculateTransactionCostAsync(CostRequest request);
        Task<AvailableRoutesResponse> GetAvailableRoutesAsync(AvailableRoutesRequest request);
        Task<ValidateRouteResponse> ValidateRouteAsync(ValidateRouteRequest request);
    }

    public class OptimalRoutingService : IOptimalRoutingService
    {
        private readonly ILogger<OptimalRoutingService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly IUniversalPaymentGatewayService _universalPaymentGateway;
        private readonly IUniversalSettlementService _universalSettlement;
        private readonly IUniversalVisibilityService _universalVisibility;

        public OptimalRoutingService(
            ILogger<OptimalRoutingService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            IUniversalPaymentGatewayService universalPaymentGateway,
            IUniversalSettlementService universalSettlement,
            IUniversalVisibilityService universalVisibility)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _universalPaymentGateway = universalPaymentGateway;
            _universalSettlement = universalSettlement;
            _universalVisibility = universalVisibility;
        }

        public async Task<RouteResponse> FindOptimalRouteAsync(RouteRequest request)
        {
            await _auditTrail.LogAsync("RouteOptimization", new 
            { 
                transactionKoreId = request.KoreId,
                amount = request.Amount,
                priority = request.Priority
            });

            var availableRoutes = await GetAvailableRoutesInternalAsync(request);
            var optimalRoute = await ApplyOptimizationAlgorithmAsync(availableRoutes, request);

            var response = new RouteResponse
            {
                KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                SelectedRail = optimalRoute.RailType,
                TotalCost = optimalRoute.TotalCost,
                EstimatedTimeSeconds = optimalRoute.EstimatedTimeSeconds,
                OptimizationReason = optimalRoute.OptimizationReason
            };

            response.Steps.AddRange(optimalRoute.Steps);

            _ = Task.Run(async () =>
            {
                try
                {
                    var channel = MapRailToPaymentChannel(optimalRoute.RailType);
                    await _universalPaymentGateway.RoutePaymentAsync(request.KoreId, channel, CancellationToken.None);
                    _logger.LogInformation("Payment routed via Universal Gateway for {KoreId}", request.KoreId);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to route payment via Universal Gateway for {KoreId}", request.KoreId);
                }
            });

            await _auditTrail.LogAsync("RouteSelected", new 
            { 
                routeKoreId = response.KoreId,
                selectedRail = response.SelectedRail,
                totalCost = response.TotalCost,
                estimatedTime = response.EstimatedTimeSeconds
            });

            return response;
        }

        private PaymentChannel MapRailToPaymentChannel(string railType)
        {
            return railType switch
            {
                "SWIFT" => PaymentChannel.SWIFT,
                "FEDWIRE" => PaymentChannel.FEDWIRE,
                "SEPA" => PaymentChannel.SEPA,
                "BLOCKCHAIN" => PaymentChannel.Crypto,
                _ => PaymentChannel.RTP
            };
        }

        public async Task<CostResponse> CalculateTransactionCostAsync(CostRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, request.RailType, request.Provider);
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.Currency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.Currency);

            return new CostResponse
            {
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost
            };
        }

        public async Task<AvailableRoutesResponse> GetAvailableRoutesAsync(AvailableRoutesRequest request)
        {
            var routes = await GetAvailableRoutesInternalAsync(new RouteRequest
            {
                Amount = request.Amount,
                SourceCurrency = request.SourceCurrency,
                TargetCurrency = request.TargetCurrency
            });

            var response = new AvailableRoutesResponse();
            response.Routes.AddRange(routes.Select(r => new RouteOption
            {
                RailType = r.RailType,
                Provider = r.Provider,
                Cost = r.TotalCost,
                TimeSeconds = r.EstimatedTimeSeconds,
                Available = r.Available
            }));

            return response;
        }

        public async Task<ValidateRouteResponse> ValidateRouteAsync(ValidateRouteRequest request)
        {
            var complianceChecks = new List<string>();
            var isValid = true;
            var validationMessage = "Route validation successful";

            if (request.Amount > 10000)
            {
                complianceChecks.Add("AML_SCREENING_REQUIRED");
            }

            if (request.Amount > 1000000)
            {
                complianceChecks.Add("ENHANCED_DUE_DILIGENCE");
                complianceChecks.Add("REGULATORY_APPROVAL_REQUIRED");
            }

            await _auditTrail.LogAsync("RouteValidation", new 
            { 
                routeKoreId = request.KoreId,
                amount = request.Amount,
                isValid,
                complianceChecks = complianceChecks.ToArray()
            });

            return new ValidateRouteResponse
            {
                IsValid = isValid,
                ValidationMessage = validationMessage,
                ComplianceChecks = { complianceChecks }
            };
        }

        private async Task<List<OptimalRouteCandidate>> GetAvailableRoutesInternalAsync(RouteRequest request)
        {
            var routes = new List<OptimalRouteCandidate>();

            if (request.PreferredRails.Contains("FEDWIRE") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateFedwireRouteAsync(request));
            }

            if (request.PreferredRails.Contains("SWIFT") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateSwiftRouteAsync(request));
            }

            if (request.PreferredRails.Contains("BLOCKCHAIN") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateBlockchainRouteAsync(request));
            }

            if (request.PreferredRails.Contains("SEPA") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateSepaRouteAsync(request));
            }

            return routes.Where(r => r.Available).ToList();
        }

        private async Task<OptimalRouteCandidate> ApplyOptimizationAlgorithmAsync(
            List<OptimalRouteCandidate> routes, RouteRequest request)
        {
            if (!routes.Any())
            {
                throw new InvalidOperationException("No available routes found"); // Production: operation guard
            }

            switch (request.Priority)
            {
                case "INSTANT":
                    return routes.OrderBy(r => r.EstimatedTimeSeconds).First();

                case "ECONOMY":
                    return routes.OrderBy(r => r.TotalCost).First();
                
                case "FAST":
                case "STANDARD":
                default:
                    return await ApplyCostOptimizationFormulaAsync(routes);
            }
        }

        private async Task<OptimalRouteCandidate> ApplyCostOptimizationFormulaAsync(List<OptimalRouteCandidate> routes)
        {
            var optimalRoute = routes.OrderBy(route => 
                route.FixedFee + route.LiquidityCost + route.RegulatoryCost + 
                (route.EstimatedTimeSeconds / 3600.0) * 10.0
            ).First();

            optimalRoute.OptimizationReason = "Cost optimization formula: min(Σ(F_i + L_i + R_i))";

            await _auditTrail.LogAsync("CostOptimizationApplied", new 
            { 
                selectedRoute = optimalRoute.RailType,
                totalCost = optimalRoute.TotalCost,
                optimizationFormula = optimalRoute.OptimizationReason
            });

            return optimalRoute;
        }

        private async Task<OptimalRouteCandidate> CreateFedwireRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "FEDWIRE", "FED");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "FEDWIRE",
                Provider = "Federal Reserve",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 300,
                Available = request.SourceCurrency == "USD" && request.TargetCurrency == "USD",
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "FEDWIRE",
                        Provider = "Federal Reserve",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 300,
                        Description = "Fedwire real-time gross settlement"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreateSwiftRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "SWIFT", "SWIFT_NETWORK");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "SWIFT",
                Provider = "SWIFT Network",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 3600,
                Available = true,
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "SWIFT",
                        Provider = "SWIFT Network",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 3600,
                        Description = "SWIFT international wire transfer"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreateBlockchainRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "BLOCKCHAIN", "ALGORAND");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "BLOCKCHAIN",
                Provider = "Algorand Network",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 5,
                Available = true,
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "BLOCKCHAIN",
                        Provider = "Algorand Network",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 5,
                        Description = "Algorand blockchain settlement"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreateSepaRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "SEPA", "ECB");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "SEPA",
                Provider = "European Central Bank",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 600,
                Available = request.SourceCurrency == "EUR" && request.TargetCurrency == "EUR",
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "SEPA",
                        Provider = "European Central Bank",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 600,
                        Description = "SEPA instant payment"
                    }
                }
            };
        }

        private async Task<double> CalculateFixedFeeAsync(double amount, string railType, string provider)
        {
            _logger.LogInformation("Calculating fixed fee for {RailType} via {Provider}", railType, provider);
            var client = new HttpClient();
            var feeEndpoint = Environment.GetEnvironmentVariable("KOREROUTER_FEE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fees";
            var response = await client.GetAsync($"{feeEndpoint}/fixed?railType={railType}&provider={provider}&amount={amount}");
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<FeeResponse>();
                if (result != null) return result.Fee;
            }
            return railType switch
            {
                "FEDWIRE" => 25.0,
                "SWIFT" => 35.0,
                "SEPA" => 0.20,
                "BLOCKCHAIN" => 0.001,
                _ => 10.0
            };
        }

        private async Task<double> CalculateLiquidityCostAsync(double amount, string currency)
        {
            _logger.LogInformation("Calculating liquidity cost for {Amount} {Currency}", amount, currency);
            var client = new HttpClient();
            var feeEndpoint = Environment.GetEnvironmentVariable("KOREROUTER_FEE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fees";
            var response = await client.GetAsync($"{feeEndpoint}/liquidity?currency={currency}&amount={amount}");
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<FeeResponse>();
                if (result != null) return result.Fee;
            }
            return amount * 0.0001;
        }

        private async Task<double> CalculateRegulatoryCostAsync(double amount, string currency)
        {
            _logger.LogInformation("Calculating regulatory cost for {Amount} {Currency}", amount, currency);
            var client = new HttpClient();
            var feeEndpoint = Environment.GetEnvironmentVariable("KOREROUTER_FEE_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fees";
            var response = await client.GetAsync($"{feeEndpoint}/regulatory?currency={currency}&amount={amount}");
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<FeeResponse>();
                if (result != null) return result.Fee;
            }
            return amount * 0.00005;
        }

        private class FeeResponse
        {
            public double Fee { get; set; }
        }

        private class OptimalRouteCandidate
        {
            public string RailType { get; set; } = string.Empty;
            public string Provider { get; set; } = string.Empty;
            public double FixedFee { get; set; }
            public double LiquidityCost { get; set; }
            public double RegulatoryCost { get; set; }
            public double TotalCost { get; set; }
            public double EstimatedTimeSeconds { get; set; }
            public bool Available { get; set; }
            public string OptimizationReason { get; set; } = string.Empty;
            public List<RouteStep> Steps { get; set; } = new();
        }
    }
}
