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
                "ACH" => PaymentChannel.ACH,
                "CHIPS" => PaymentChannel.CHIPS,
                "RTGS" => PaymentChannel.RTGS,
                "PASA" => PaymentChannel.PASA,
                "FASTER_PAYMENTS" => PaymentChannel.FASTER_PAYMENTS,
                "TARGET2" => PaymentChannel.TARGET2,
                "INTERNAL" => PaymentChannel.INTERNAL,
                "RTP" => PaymentChannel.RTP,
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

            if (request.PreferredRails.Contains("ACH") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateAchRouteAsync(request));
            }

            if (request.PreferredRails.Contains("RTGS") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateRtgsRouteAsync(request));
            }

            if (request.PreferredRails.Contains("PASA") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreatePasaRouteAsync(request));
            }

            if (request.PreferredRails.Contains("CHIPS") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateChipsRouteAsync(request));
            }

            if (request.PreferredRails.Contains("FASTER_PAYMENTS") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateFasterPaymentsRouteAsync(request));
            }

            if (request.PreferredRails.Contains("TARGET2") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateTarget2RouteAsync(request));
            }

            if (request.PreferredRails.Contains("RTP") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateRtpRouteAsync(request));
            }

            if (request.PreferredRails.Contains("INTERNAL") || request.PreferredRails.Count == 0)
            {
                routes.Add(await CreateInternalRouteAsync(request));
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

        private async Task<OptimalRouteCandidate> CreateAchRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "ACH", "ACH_NETWORK");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "ACH",
                Provider = "ACH Clearing Network",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 86400, // T+1 typical
                Available = request.SourceCurrency == "USD" && request.TargetCurrency == "USD",
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "ACH",
                        Provider = "ACH Clearing Network",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 86400,
                        Description = "ACH clearing network batch settlement"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreateRtgsRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "RTGS", "SARB");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "RTGS",
                Provider = "South African Reserve Bank",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 60, // Real-time
                Available = request.SourceCurrency == "ZAR" && request.TargetCurrency == "ZAR",
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "RTGS",
                        Provider = "South African Reserve Bank",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 60,
                        Description = "SARB RTGS real-time gross settlement"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreatePasaRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "PASA", "PASA");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "PASA",
                Provider = "Payments Association of South Africa",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 3600, // Same-day
                Available = request.SourceCurrency == "ZAR" && request.TargetCurrency == "ZAR",
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "PASA",
                        Provider = "Payments Association of South Africa",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 3600,
                        Description = "PASA universal settlement"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreateChipsRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "CHIPS", "CHIPS");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "CHIPS",
                Provider = "Clearing House Interbank Payments System",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 600,
                Available = request.SourceCurrency == "USD" && request.TargetCurrency == "USD",
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "CHIPS",
                        Provider = "Clearing House Interbank Payments System",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 600,
                        Description = "CHIPS netting and settlement"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreateFasterPaymentsRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "FASTER_PAYMENTS", "UK_FPS");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "FASTER_PAYMENTS",
                Provider = "UK Faster Payments Service",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 10, // Near real-time
                Available = request.SourceCurrency == "GBP" && request.TargetCurrency == "GBP",
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "FASTER_PAYMENTS",
                        Provider = "UK Faster Payments Service",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 10,
                        Description = "UK Faster Payments instant settlement"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreateTarget2RouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "TARGET2", "ECB_TARGET2");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "TARGET2",
                Provider = "European Central Bank TARGET2",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 120,
                Available = request.SourceCurrency == "EUR" && request.TargetCurrency == "EUR",
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "TARGET2",
                        Provider = "European Central Bank TARGET2",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 120,
                        Description = "TARGET2 Euro RTGS settlement"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreateRtpRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "RTP", "TCH_RTP");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "RTP",
                Provider = "The Clearing House RTP",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 15, // Near real-time
                Available = request.SourceCurrency == "USD" && request.TargetCurrency == "USD",
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "RTP",
                        Provider = "The Clearing House RTP",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 15,
                        Description = "RTP real-time payment network"
                    }
                }
            };
        }

        private async Task<OptimalRouteCandidate> CreateInternalRouteAsync(RouteRequest request)
        {
            var fixedFee = await CalculateFixedFeeAsync(request.Amount, "INTERNAL", "KORENET_INTERNAL");
            var liquidityCost = await CalculateLiquidityCostAsync(request.Amount, request.SourceCurrency);
            var regulatoryCost = await CalculateRegulatoryCostAsync(request.Amount, request.SourceCurrency);

            return new OptimalRouteCandidate
            {
                RailType = "INTERNAL",
                Provider = "KoreNet Internal Ledger",
                FixedFee = fixedFee,
                LiquidityCost = liquidityCost,
                RegulatoryCost = regulatoryCost,
                TotalCost = fixedFee + liquidityCost + regulatoryCost,
                EstimatedTimeSeconds = 1, // Instant internal transfer
                Available = request.SourceCurrency == request.TargetCurrency,
                Steps = new List<RouteStep>
                {
                    new RouteStep
                    {
                        KoreId = _koreIdService.GenerateKoreId(KoreIdType.Entity),
                        RailType = "INTERNAL",
                        Provider = "KoreNet Internal Ledger",
                        Cost = fixedFee + liquidityCost + regulatoryCost,
                        TimeSeconds = 1,
                        Description = "KoreNet internal ledger transfer"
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
                "ACH" => 0.50,
                "RTGS" => 50.0,
                "PASA" => 5.0,
                "CHIPS" => 15.0,
                "FASTER_PAYMENTS" => 0.10,
                "TARGET2" => 0.80,
                "RTP" => 0.25,
                "INTERNAL" => 0.0,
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
