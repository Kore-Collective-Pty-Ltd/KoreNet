using ALIE.Module.Models;
using Fabric.Data.Data.Models;
using ALIE.Module.Protos;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace ALIE.Module.Services;

public sealed class ALIEGrpcService : ALIEGrpc.ALIEGrpcBase
{
    private readonly IALIEService _alie;
    private readonly ILiquidityTelemetryService _telemetry;
    private readonly IPredictiveLiquidityService _predictive;
    private readonly ILiquidityOptimizationService _optimization;
    private readonly IInterventionEngineService _intervention;
    private readonly IRailIntelligenceService _railIntelligence;
    private readonly ISovereignAwarenessService _sovereign;
    private readonly ILiquidityReportingService _reporting;
    private readonly ILiquidityStrategyService _strategy;
    private readonly ILogger<ALIEGrpcService> _logger;

    public ALIEGrpcService(
        IALIEService alie,
        ILiquidityTelemetryService telemetry,
        IPredictiveLiquidityService predictive,
        ILiquidityOptimizationService optimization,
        IInterventionEngineService intervention,
        IRailIntelligenceService railIntelligence,
        ISovereignAwarenessService sovereign,
        ILiquidityReportingService reporting,
        ILiquidityStrategyService strategy,
        ILogger<ALIEGrpcService> logger)
    {
        _alie = alie;
        _telemetry = telemetry;
        _predictive = predictive;
        _optimization = optimization;
        _intervention = intervention;
        _railIntelligence = railIntelligence;
        _sovereign = sovereign;
        _reporting = reporting;
        _strategy = strategy;
        _logger = logger;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _alie.GetHealthAsync(context.CancellationToken);
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Module = health.Module,
                Timestamp = health.Timestamp.ToString("O"),
                ActiveSignals = health.ActiveSignals,
                ActiveForecasts = health.ActiveForecasts,
                ActiveInterventions = health.ActiveInterventions,
                ActiveStrategies = health.ActiveStrategies,
                MonitoredAssets = health.MonitoredAssets,
                MonitoredRails = health.MonitoredRails
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }

    public override async Task<SystemIndexResponse> GetSystemIndex(SystemIndexRequest request, ServerCallContext context)
    {
        try
        {

            var index = await _alie.GetSystemIndexAsync(context.CancellationToken);
            var response = new SystemIndexResponse
            {
                IndexId = index.IndexId,
                GlobalLiquidityScore = (double)index.GlobalLiquidityScore,
                SystemicRiskIndex = (double)index.SystemicRiskIndex,
                CongestionIndex = (double)index.CongestionIndex,
                StabilityIndex = (double)index.StabilityIndex,
                TotalAssetsMonitored = index.TotalAssetsMonitored,
                AssetsAtRisk = index.AssetsAtRisk,
                ActiveInterventions = index.ActiveInterventions
            };
            foreach (var kv in index.RegionalIndices)
                response.RegionalIndices[kv.Key] = (double)kv.Value;
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetSystemIndex failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetSystemIndex failed: {ex.Message}"));
        }
    }

    public override async Task<IngestSignalResponse> IngestSignal(IngestSignalRequest request, ServerCallContext context)
    {
        try
        {

            if (!Enum.TryParse<SignalType>(request.SignalType, true, out var signalType))
            {
                return new IngestSignalResponse { Success = false, Message = $"Unknown signal type: {request.SignalType}" };
            }

            var signal = new LiquiditySignal
            {
                AssetId = request.AssetId,
                Type = signalType,
                Value = (decimal)request.Value,
                Unit = request.Unit,
                Source = request.Source,
                Metadata = new Dictionary<string, string>(request.Metadata)
            };

            await _telemetry.IngestSignalAsync(signal, context.CancellationToken);

            return new IngestSignalResponse
            {
                Success = true,
                SignalId = signal.SignalId,
                Message = "Signal ingested successfully"
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "IngestSignal failed");
            throw new RpcException(new Status(StatusCode.Internal, $"IngestSignal failed: {ex.Message}"));
        }
    }

    public override async Task<AssetScoresResponse> GetAssetScores(AssetScoresRequest request, ServerCallContext context)
    {
        try
        {

            var score = await _predictive.CalculateScoresAsync(request.AssetId, context.CancellationToken);
            var response = new AssetScoresResponse
            {
                ScoreId = score.ScoreId,
                AssetId = score.AssetId,
                LiquidityHealth = (double)score.LiquidityHealth,
                Stability = (double)score.Stability,
                Resilience = (double)score.Resilience,
                FlowEfficiency = (double)score.FlowEfficiency,
                SystemicRisk = (double)score.SystemicRisk,
                OverallScore = (double)score.OverallScore,
                ModelVersion = score.ModelVersion
            };
            foreach (var kv in score.ComponentScores)
                response.ComponentScores[kv.Key] = (double)kv.Value;
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetAssetScores failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAssetScores failed: {ex.Message}"));
        }
    }

    public override async Task<ForecastResponse> GetForecast(ForecastRequest request, ServerCallContext context)
    {
        try
        {

            if (!Enum.TryParse<ForecastType>(request.ForecastType, true, out var forecastType))
                forecastType = ForecastType.Shortage;

            var forecast = await _predictive.GenerateForecastAsync(
                request.AssetId, forecastType, TimeSpan.FromHours(request.HorizonHours), context.CancellationToken);

            return new ForecastResponse
            {
                ForecastId = forecast.ForecastId,
                AssetId = forecast.AssetId,
                ForecastType = forecast.Type.ToString(),
                PredictedValue = (double)forecast.PredictedValue,
                ConfidenceScore = (double)forecast.ConfidenceScore,
                LowerBound = (double)forecast.LowerBound,
                UpperBound = (double)forecast.UpperBound,
                Explanation = forecast.Explanation,
                ModelVersion = forecast.ModelVersion
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetForecast failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetForecast failed: {ex.Message}"));
        }
    }

    public override async Task<OptimizeRoutingResponse> OptimizeRouting(OptimizeRoutingRequest request, ServerCallContext context)
    {
        try
        {

            if (!Enum.TryParse<OptimizationTarget>(request.OptimizationTarget, true, out var target))
                target = OptimizationTarget.Balanced;

            var result = await _optimization.OptimizeRoutingAsync(
                request.AssetId, (decimal)request.Amount, target, context.CancellationToken);

            var response = new OptimizeRoutingResponse
            {
                OptimizationId = result.OptimizationId,
                RecommendedRailId = result.RecommendedRailId,
                ExpectedCost = (double)result.ExpectedCost,
                ExpectedLatency = (double)result.ExpectedLatency,
                StabilityScore = (double)result.StabilityScore,
                UtilizationScore = (double)result.UtilizationScore,
                SystemicRiskScore = (double)result.SystemicRiskScore
            };

            foreach (var step in result.RoutingPlan)
            {
                response.RoutingPlan.Add(new RoutingStepProto
                {
                    Order = step.Order,
                    FromEntity = step.FromEntity,
                    ToEntity = step.ToEntity,
                    RailId = step.RailId,
                    Amount = (double)step.Amount,
                    Currency = step.Currency,
                    EstimatedLatency = (double)step.EstimatedLatency,
                    EstimatedCost = (double)step.EstimatedCost
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "OptimizeRouting failed");
            throw new RpcException(new Status(StatusCode.Internal, $"OptimizeRouting failed: {ex.Message}"));
        }
    }

    public override async Task<ProposeInterventionResponse> ProposeIntervention(ProposeInterventionRequest request, ServerCallContext context)
    {
        try
        {

            if (!Enum.TryParse<DecisionType>(request.DecisionType, true, out var decisionType))
                decisionType = DecisionType.AlertOps;

            var decision = await _intervention.ProposeInterventionAsync(
                request.AssetId, decisionType, request.Rationale, context.CancellationToken);

            return new ProposeInterventionResponse
            {
                DecisionId = decision.DecisionId,
                Status = decision.Status.ToString(),
                PolicyApproved = decision.PolicyApproved,
                RiskApproved = decision.RiskApproved,
                ConstraintValidated = decision.ConstraintValidated,
                Signature = decision.Signature
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ProposeIntervention failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ProposeIntervention failed: {ex.Message}"));
        }
    }

    public override async Task<ExecuteInterventionResponse> ExecuteIntervention(ExecuteInterventionRequest request, ServerCallContext context)
    {
        try
        {

            var action = await _intervention.ExecuteInterventionAsync(request.DecisionId, context.CancellationToken);

            return new ExecuteInterventionResponse
            {
                ActionId = action.ActionId,
                Status = action.Status.ToString(),
                IsReversible = action.IsReversible,
                RollbackPlan = action.RollbackPlan,
                ExecutionSignature = action.ExecutionSignature,
                AuditTraceId = action.AuditTraceId
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ExecuteIntervention failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecuteIntervention failed: {ex.Message}"));
        }
    }

    public override async Task<RollbackActionResponse> RollbackAction(RollbackActionRequest request, ServerCallContext context)
    {
        try
        {
            var action = await _intervention.RollbackActionAsync(request.ActionId, request.Reason, context.CancellationToken);
            return new RollbackActionResponse
            {
                Success = true,
                Status = action.Status.ToString(),
                Message = "Action rolled back successfully"
            };
        }
        catch (InvalidOperationException ex)
        {
            return new RollbackActionResponse
            {
                Success = false,
                Status = "Failed",
                Message = ex.Message
            };
        }
    }

    public override async Task<RailMetricsResponse> GetRailMetrics(RailMetricsRequest request, ServerCallContext context)
    {
        try
        {

            var response = new RailMetricsResponse();

            if (!string.IsNullOrEmpty(request.RailId))
            {
                var metrics = await _railIntelligence.EvaluateRailAsync(request.RailId, context.CancellationToken);
                response.Rails.Add(MapRailMetrics(metrics));
            }
            else
            {
                var allMetrics = await _railIntelligence.GetAllRailMetricsAsync(context.CancellationToken);
                foreach (var m in allMetrics)
                    response.Rails.Add(MapRailMetrics(m));
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetRailMetrics failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetRailMetrics failed: {ex.Message}"));
        }
    }

    public override async Task<SelectRailResponse> SelectOptimalRail(SelectRailRequest request, ServerCallContext context)
    {
        try
        {

            var railId = await _railIntelligence.SelectOptimalRailAsync(
                request.SourceEntity, request.TargetEntity, (decimal)request.Amount, request.Currency,
                context.CancellationToken);

            return new SelectRailResponse { SelectedRailId = railId };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "SelectOptimalRail failed");
            throw new RpcException(new Status(StatusCode.Internal, $"SelectOptimalRail failed: {ex.Message}"));
        }
    }

    public override async Task<DashboardResponse> GetDashboard(DashboardRequest request, ServerCallContext context)
    {
        try
        {

            var snapshot = await _alie.GetDashboardAsync(context.CancellationToken);
            var response = new DashboardResponse
            {
                SnapshotId = snapshot.SnapshotId,
                Timestamp = snapshot.Timestamp.ToString("O")
            };

            if (snapshot.SystemIndex != null)
            {
                response.SystemIndex = new SystemIndexResponse
                {
                    IndexId = snapshot.SystemIndex.IndexId,
                    GlobalLiquidityScore = (double)snapshot.SystemIndex.GlobalLiquidityScore,
                    SystemicRiskIndex = (double)snapshot.SystemIndex.SystemicRiskIndex,
                    CongestionIndex = (double)snapshot.SystemIndex.CongestionIndex,
                    StabilityIndex = (double)snapshot.SystemIndex.StabilityIndex
                };
            }

            foreach (var entry in snapshot.AssetHeatmap)
            {
                response.Heatmap.Add(new AssetHeatmapProto
                {
                    AssetId = entry.AssetId,
                    AssetName = entry.AssetName,
                    LiquidityHealth = (double)entry.LiquidityHealth,
                    Stability = (double)entry.Stability,
                    SystemicRisk = (double)entry.SystemicRisk,
                    HeatLevel = entry.HeatLevel
                });
            }

            foreach (var rail in snapshot.RailEfficiency)
                response.RailEfficiency.Add(MapRailMetrics(rail));

            foreach (var point in snapshot.RiskSurface)
            {
                response.RiskSurface.Add(new RiskSurfaceProto
                {
                    AssetId = point.AssetId,
                    ProbabilityOfDefault = (double)point.ProbabilityOfDefault,
                    LossGivenDefault = (double)point.LossGivenDefault,
                    ExposureAtDefault = (double)point.ExposureAtDefault,
                    ContagionProbability = (double)point.ContagionProbability
                });
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetDashboard failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetDashboard failed: {ex.Message}"));
        }
    }

    public override async Task<GenerateReportResponse> GenerateReport(GenerateReportRequest request, ServerCallContext context)
    {
        try
        {

            if (!Enum.TryParse<ReportType>(request.ReportType, true, out var reportType))
                reportType = ReportType.DailyLiquidity;

            DateTime? periodStart = string.IsNullOrEmpty(request.PeriodStart) ? null : DateTime.Parse(request.PeriodStart);
            DateTime? periodEnd = string.IsNullOrEmpty(request.PeriodEnd) ? null : DateTime.Parse(request.PeriodEnd);

            var report = await _reporting.GenerateReportAsync(reportType, periodStart, periodEnd, context.CancellationToken);

            var response = new GenerateReportResponse
            {
                ReportId = report.ReportId,
                ReportType = report.Type.ToString(),
                Narrative = report.Narrative,
                GeneratedAt = report.GeneratedAt.ToString("O")
            };

            foreach (var kv in report.SummaryMetrics)
                response.SummaryMetrics[kv.Key] = (double)kv.Value;

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GenerateReport failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateReport failed: {ex.Message}"));
        }
    }

    public override async Task<RoutingComplianceResponse> ValidateRoutingCompliance(RoutingComplianceRequest request, ServerCallContext context)
    {
        try
        {

            var isCompliant = await _sovereign.ValidateRoutingComplianceAsync(
                request.SourceJurisdiction, request.TargetJurisdiction,
                request.AssetId, (decimal)request.Amount, context.CancellationToken);

            var restrictions = await _sovereign.GetRestrictionsAsync(request.TargetJurisdiction, context.CancellationToken);

            var response = new RoutingComplianceResponse { IsCompliant = isCompliant };
            response.Restrictions.AddRange(restrictions);
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ValidateRoutingCompliance failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ValidateRoutingCompliance failed: {ex.Message}"));
        }
    }

    public override async Task<StrategyResponse> CreateStrategy(CreateStrategyRequest request, ServerCallContext context)
    {
        try
        {

            if (!Enum.TryParse<StrategyType>(request.StrategyType, true, out var strategyType))
                strategyType = StrategyType.ConcentrationReduction;

            var strategy = await _strategy.CreateStrategyAsync(new LiquidityStrategy
            {
                Name = request.Name,
                Type = strategyType,
                Description = request.Description,
                Parameters = request.Parameters.ToDictionary(kv => kv.Key, kv => (decimal)kv.Value),
                Thresholds = request.Thresholds.ToDictionary(kv => kv.Key, kv => (decimal)kv.Value),
                TargetAssets = request.TargetAssets.ToList()
            }, context.CancellationToken);

            return MapStrategy(strategy);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CreateStrategy failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateStrategy failed: {ex.Message}"));
        }
    }

    public override async Task<StrategyResponse> ActivateStrategy(ActivateStrategyRequest request, ServerCallContext context)
    {
        try
        {

            var strategy = await _strategy.ActivateStrategyAsync(request.StrategyId, context.CancellationToken);
            return MapStrategy(strategy);
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ActivateStrategy failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ActivateStrategy failed: {ex.Message}"));
        }
    }

    public override async Task<TestStrategyResponse> TestStrategy(TestStrategyRequest request, ServerCallContext context)
    {
        try
        {

            var scenarioParams = request.ScenarioParams.ToDictionary(kv => kv.Key, kv => (decimal)kv.Value);
            var results = await _strategy.TestStrategyAsync(request.StrategyId, scenarioParams, context.CancellationToken);

            var response = new TestStrategyResponse();
            foreach (var result in results)
            {
                var proto = new TestResultProto
                {
                    TestId = result.TestId,
                    ScenarioName = result.ScenarioName,
                    Passed = result.Passed,
                    PerformanceScore = (double)result.PerformanceScore
                };
                foreach (var kv in result.Metrics)
                    proto.Metrics[kv.Key] = (double)kv.Value;
                response.Results.Add(proto);
            }

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "TestStrategy failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TestStrategy failed: {ex.Message}"));
        }
    }

    public override async Task<AnalysisCycleResponse> RunAnalysisCycle(AnalysisCycleRequest request, ServerCallContext context)
    {
        try
        {
            await _alie.RunContinuousAnalysisAsync(context.CancellationToken);
            return new AnalysisCycleResponse { Success = true, Message = "Analysis cycle completed successfully" };
        }
        catch (Exception ex)
        {
            throw;
        }
    }

    private static RailMetricProto MapRailMetrics(RailMetrics m) => new()
    {
        RailId = m.RailId,
        RailName = m.RailName,
        RailType = m.RailType.ToString(),
        Latency = (double)m.Latency,
        Reliability = (double)m.Reliability,
        Congestion = (double)m.Congestion,
        FailureRate = (double)m.FailureRate,
        Throughput = (double)m.Throughput,
        Cost = (double)m.Cost,
        OverallScore = (double)m.OverallScore,
        IsOperational = m.IsOperational
    };

    private static StrategyResponse MapStrategy(LiquidityStrategy s) => new()
    {
        StrategyId = s.StrategyId,
        Name = s.Name,
        StrategyType = s.Type.ToString(),
        Version = s.Version,
        IsActive = s.IsActive,
        IsSandboxed = s.IsSandboxed
    };
}
