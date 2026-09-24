using System.Diagnostics;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KoreAI.Integration.Module.Services;

public sealed class KoreAiPlatformIntegrationService : IKoreAiIntegrationService
{
    public const string PipelineModelIdKey = "__modelId";
    public const string PipelineModelVersionKey = "__modelVersion";
    private const int MaxFeatures = 256;
    private const int MaxAbCases = 100;
    private const decimal DriftThreshold = 0.20m;

    private readonly IKoreAIIntegrationService _adapter;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly KoreAiPlatformIntegrationState _state;

    public KoreAiPlatformIntegrationService(
        IKoreAIIntegrationService adapter,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        KoreAiPlatformIntegrationState state)
    {
        _adapter = adapter ?? throw new ArgumentNullException(nameof(adapter));
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _structuredLogger = structuredLogger ?? throw new ArgumentNullException(nameof(structuredLogger));
        _state = state ?? throw new ArgumentNullException(nameof(state));
    }

    public async Task<ModelInferenceResultDto> RunInferenceAsync(ModelInferenceRequestDto request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await ValidateAsync("RunInference", request.CorrelationId, () =>
        {
            if (string.IsNullOrWhiteSpace(request.ModelId)) return "ModelId is required.";
            if (string.IsNullOrWhiteSpace(request.ModelVersion)) return "ModelVersion is required.";
            if (request.Features is null) return "Features are required.";
            if (request.Features.Count > MaxFeatures) return $"Features cannot exceed {MaxFeatures} entries.";
            if (request.Features.Keys.Any(string.IsNullOrWhiteSpace)) return "Feature names cannot be empty.";
            if (_state.TryGetModel(request.ModelId, out var registered) &&
                !string.Equals(registered.ModelVersion, request.ModelVersion, StringComparison.OrdinalIgnoreCase))
                return $"Registered model '{request.ModelId}' requires version '{registered.ModelVersion}'.";
            return null;
        });

        var stopwatch = Stopwatch.StartNew();
        try
        {
            ct.ThrowIfCancellationRequested();
            var parameters = request.Context?.ToDictionary(item => item.Key, item => (object)item.Value, StringComparer.OrdinalIgnoreCase);
            var result = await _adapter.RunInferenceAsync(new InferenceRequest(
                request.ModelId.Trim(),
                KoreAiPlatformIntegrationState.CopyObjects(request.Features),
                parameters));
            ct.ThrowIfCancellationRequested();
            stopwatch.Stop();

            var latency = result.LatencyMs > 0 ? result.LatencyMs : stopwatch.ElapsedMilliseconds;
            var predictions = result.Output is null
                ? new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase)
                : KoreAiPlatformIntegrationState.CopyObjects(result.Output);
            var confidence = result.Confidence.HasValue
                ? Math.Clamp(Convert.ToDecimal(result.Confidence.Value, CultureInfo.InvariantCulture), 0m, 1m)
                : 0m;
            PredictionSnapshot? snapshot = null;
            if (result.Success)
            {
                var predictionId = $"pred-{Guid.NewGuid():N}";
                predictions["predictionId"] = predictionId;
                snapshot = new PredictionSnapshot(
                    predictionId,
                    request.ModelId.Trim(),
                    request.ModelVersion.Trim(),
                    DateTime.UtcNow,
                    KoreAiPlatformIntegrationState.CopyObjects(request.Features),
                    predictions,
                    confidence);
            }

            await RecordInferenceAsync(request.CorrelationId, request.ModelId, request.ModelVersion, result.Success, latency, snapshot);
            if (!result.Success)
                await RecordFailureAsync("RunInference", request.CorrelationId, result.ErrorMessage ?? "Adapter inference failed.", request.ModelId);

            return new ModelInferenceResultDto(
                result.Success,
                request.ModelId.Trim(),
                request.ModelVersion.Trim(),
                predictions,
                confidence,
                latency,
                result.ErrorMessage);
        }
        catch (OperationCanceledException)
        {
            throw;
        }
        catch (Exception ex)
        {
            stopwatch.Stop();
            await RecordFailureAsync("RunInference", request.CorrelationId, ex.Message, request.ModelId, ex);
            return new ModelInferenceResultDto(false, request.ModelId, request.ModelVersion,
                new Dictionary<string, object>(), 0m, stopwatch.ElapsedMilliseconds, ex.Message);
        }
    }

    public async Task<FeatureStoreResultDto> GetFeaturesAsync(FeatureStoreRequestDto request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await ValidateAsync("GetFeatures", request.CorrelationId, () =>
        {
            if (string.IsNullOrWhiteSpace(request.EntityId)) return "EntityId is required.";
            if (string.IsNullOrWhiteSpace(request.EntityType)) return "EntityType is required.";
            if (request.FeatureNames is null) return "FeatureNames are required.";
            if (request.FeatureNames.Any(string.IsNullOrWhiteSpace)) return "Feature names cannot be empty.";
            return null;
        });
        ct.ThrowIfCancellationRequested();

        var snapshot = _state.GetFeatures(request.EntityId, request.EntityType, ToUtc(request.AsOfTimestamp));
        var requested = request.FeatureNames.Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        if (snapshot is null)
            return new FeatureStoreResultDto(false, request.EntityId, new Dictionary<string, object>(), DateTime.MinValue, requested);

        var selected = requested.Length == 0
            ? KoreAiPlatformIntegrationState.CopyObjects(snapshot.Features)
            : snapshot.Features.Where(item => requested.Contains(item.Key, StringComparer.OrdinalIgnoreCase))
                .ToDictionary(item => item.Key, item => item.Value, StringComparer.OrdinalIgnoreCase);
        var missing = requested.Where(name => !snapshot.Features.ContainsKey(name)).ToArray();
        return new FeatureStoreResultDto(
            missing.Length == 0,
            request.EntityId,
            KoreAiPlatformIntegrationState.CopyObjects(selected),
            snapshot.TimestampUtc,
            missing);
    }

    public async Task<WriteFeatureResultDto> WriteFeaturesToStoreAsync(WriteFeatureRequestDto request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await ValidateAsync("WriteFeatures", request.CorrelationId, () =>
        {
            if (string.IsNullOrWhiteSpace(request.EntityId)) return "EntityId is required.";
            if (string.IsNullOrWhiteSpace(request.EntityType)) return "EntityType is required.";
            if (request.Features is null || request.Features.Count == 0) return "At least one feature is required.";
            if (request.Features.Count > MaxFeatures) return $"Features cannot exceed {MaxFeatures} entries.";
            if (request.Features.Keys.Any(string.IsNullOrWhiteSpace)) return "Feature names cannot be empty.";
            return null;
        });
        ct.ThrowIfCancellationRequested();

        var timestamp = ToUtc(request.Timestamp) ?? DateTime.UtcNow;
        try
        {
            await AuditStateChangeAsync("KoreAiFeaturesWritten", request.CorrelationId, new
            {
                entityId = request.EntityId,
                entityType = request.EntityType,
                featureNames = request.Features.Keys.OrderBy(name => name, StringComparer.OrdinalIgnoreCase).ToArray(),
                featureCount = request.Features.Count,
                timestampUtc = timestamp,
                financialAction = false
            });
            _state.WriteFeatures(request.EntityId, request.EntityType, request.Features, timestamp);
            return new WriteFeatureResultDto(true, request.EntityId, request.Features.Count, timestamp, null);
        }
        catch (Exception ex)
        {
            await RecordFailureAsync("WriteFeatures", request.CorrelationId, ex.Message, request.EntityId, ex);
            return new WriteFeatureResultDto(false, request.EntityId, 0, timestamp, ex.Message);
        }
    }

    public async Task<PipelineRunResultDto> RunPredictionPipelineAsync(PipelineRunRequestDto request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await ValidateAsync("RunPredictionPipeline", request.CorrelationId, () =>
        {
            if (string.IsNullOrWhiteSpace(request.PipelineId)) return "PipelineId is required.";
            if (request.Inputs is null) return "Inputs are required.";
            if (!TryReadText(request.Inputs, PipelineModelIdKey, out _)) return $"Inputs must contain string '{PipelineModelIdKey}'.";
            if (!TryReadText(request.Inputs, PipelineModelVersionKey, out _)) return $"Inputs must contain string '{PipelineModelVersionKey}'.";
            if (request.Inputs.Count - 2 > MaxFeatures) return $"Pipeline features cannot exceed {MaxFeatures} entries.";
            return null;
        });

        var started = Stopwatch.StartNew();
        var runId = $"run-{Guid.NewGuid():N}";
        TryReadText(request.Inputs, PipelineModelIdKey, out var modelId);
        TryReadText(request.Inputs, PipelineModelVersionKey, out var modelVersion);
        var features = request.Inputs
            .Where(item => !string.Equals(item.Key, PipelineModelIdKey, StringComparison.OrdinalIgnoreCase) &&
                           !string.Equals(item.Key, PipelineModelVersionKey, StringComparison.OrdinalIgnoreCase))
            .ToDictionary(item => item.Key, item => item.Value, StringComparer.OrdinalIgnoreCase);
        var inference = await RunInferenceAsync(new ModelInferenceRequestDto(
            modelId!, modelVersion!, features, new Dictionary<string, string> { ["pipelineId"] = request.PipelineId }, request.CorrelationId), ct);
        started.Stop();
        return new PipelineRunResultDto(
            inference.Success,
            request.PipelineId.Trim(),
            runId,
            KoreAiPlatformIntegrationState.CopyObjects(inference.Predictions),
            started.ElapsedMilliseconds,
            inference.Success ? "completed" : "failed",
            inference.ErrorMessage);
    }

    public async Task<RegisterModelResultDto> RegisterModelAsync(RegisterModelRequestDto request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await ValidateAsync("RegisterModel", request.CorrelationId, () => ValidateRegistration(request));
        ct.ThrowIfCancellationRequested();

        var name = request.ModelName.Trim();
        var version = request.ModelVersion.Trim();
        var artifact = request.ArtifactPath.Trim();
        var modelKey = ModelKey(name, version);
        if (_state.TryGetModelByKey(modelKey, out var existing))
        {
            var same = string.Equals(existing.ArtifactPath, artifact, StringComparison.Ordinal) &&
                       string.Equals(existing.ModelType, request.ModelType.Trim(), StringComparison.OrdinalIgnoreCase);
            if (same) return new RegisterModelResultDto(true, existing.ModelId, existing.ModelVersion, existing.RegisteredAtUtc, null);
            var conflict = $"Model '{name}' version '{version}' is already registered with a different artifact or type.";
            await RecordFailureAsync("RegisterModel", request.CorrelationId, conflict, existing.ModelId);
            return new RegisterModelResultDto(false, existing.ModelId, existing.ModelVersion, existing.RegisteredAtUtc, conflict);
        }

        var registeredAt = DateTime.UtcNow;
        var model = new PlatformModelRegistration(
            StableModelId(name, version), name, version, request.ModelType.Trim(), artifact, "registered",
            registeredAt, null, KoreAiPlatformIntegrationState.CopyStrings(request.Metadata));
        try
        {
            await AuditStateChangeAsync("KoreAiModelRegistered", request.CorrelationId, new
            {
                model.ModelId,
                model.ModelName,
                model.ModelVersion,
                model.ModelType,
                artifactReference = RedactArtifact(artifact),
                registeredBy = request.RegisteredBy.Trim(),
                metadataKeys = model.Metadata.Keys.OrderBy(key => key, StringComparer.OrdinalIgnoreCase).ToArray(),
                financialAction = false
            });
            if (!_state.TryAddModel(modelKey, model))
                return await RegisterModelAsync(request, ct);
            return new RegisterModelResultDto(true, model.ModelId, model.ModelVersion, registeredAt, null);
        }
        catch (Exception ex)
        {
            await RecordFailureAsync("RegisterModel", request.CorrelationId, ex.Message, model.ModelId, ex);
            return new RegisterModelResultDto(false, model.ModelId, model.ModelVersion, registeredAt, ex.Message);
        }
    }

    public async Task<ModelRegistryDto> GetModelRegistryEntryAsync(string modelId, string correlationId, CancellationToken ct = default)
    {
        await ValidateAsync("GetModelRegistryEntry", correlationId, () =>
            string.IsNullOrWhiteSpace(modelId) ? "ModelId is required." : null);
        ct.ThrowIfCancellationRequested();
        if (!_state.TryGetModel(modelId.Trim(), out var model))
            throw new KeyNotFoundException($"Model '{modelId}' is not registered.");
        return ToDto(model);
    }

    public async Task<IReadOnlyList<ModelRegistryDto>> ListModelsAsync(string? modelType = null, string? correlationId = null, CancellationToken ct = default)
    {
        if (correlationId is not null) await ValidateAsync("ListModels", correlationId, static () => null);
        ct.ThrowIfCancellationRequested();
        return _state.ListModels()
            .Where(model => string.IsNullOrWhiteSpace(modelType) || string.Equals(model.ModelType, modelType.Trim(), StringComparison.OrdinalIgnoreCase))
            .OrderBy(model => model.ModelName, StringComparer.OrdinalIgnoreCase)
            .ThenBy(model => model.ModelVersion, StringComparer.OrdinalIgnoreCase)
            .Select(ToDto)
            .ToArray();
    }

    public async Task<DeployModelResultDto> DeployModelAsync(DeployModelRequestDto request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await ValidateAsync("DeployModel", request.CorrelationId, () =>
        {
            if (string.IsNullOrWhiteSpace(request.ModelId)) return "ModelId is required.";
            if (string.IsNullOrWhiteSpace(request.ModelVersion)) return "ModelVersion is required.";
            if (string.IsNullOrWhiteSpace(request.DeploymentTarget)) return "DeploymentTarget is required.";
            if (string.IsNullOrWhiteSpace(request.OperatorId)) return "OperatorId is required.";
            if (request.TrafficPercentage is < 0 or > 100) return "TrafficPercentage must be between 0 and 100.";
            return null;
        });
        ct.ThrowIfCancellationRequested();
        if (!_state.TryGetModel(request.ModelId.Trim(), out var model) ||
            !string.Equals(model.ModelVersion, request.ModelVersion.Trim(), StringComparison.OrdinalIgnoreCase))
        {
            var error = $"Model '{request.ModelId}' version '{request.ModelVersion}' is not registered.";
            await RecordFailureAsync("DeployModel", request.CorrelationId, error, request.ModelId);
            return new DeployModelResultDto(false, request.ModelId, string.Empty, "rejected", DateTime.MinValue, error);
        }

        try
        {
            await AuditStateChangeAsync("KoreAiModelDeploymentRequested", request.CorrelationId, new
            {
                model.ModelId,
                model.ModelVersion,
                deploymentTarget = request.DeploymentTarget.Trim(),
                request.TrafficPercentage,
                operatorId = request.OperatorId.Trim(),
                financialAction = false
            });
            var config = new Dictionary<string, object>(StringComparer.OrdinalIgnoreCase)
            {
                ["deploymentTarget"] = request.DeploymentTarget.Trim(),
                ["trafficPercentage"] = request.TrafficPercentage ?? 100m
            };
            var deployed = await _adapter.DeployModelAsync(new DeployModelRequest(model.ModelName, model.ModelVersion, config));
            ct.ThrowIfCancellationRequested();
            if (!deployed.Success || string.IsNullOrWhiteSpace(deployed.ModelId))
            {
                var error = deployed.ErrorMessage ?? "The adapter did not confirm deployment.";
                await RecordFailureAsync("DeployModel", request.CorrelationId, error, request.ModelId);
                return new DeployModelResultDto(false, request.ModelId, string.Empty, "failed", DateTime.MinValue, error);
            }
            if (string.IsNullOrWhiteSpace(deployed.Endpoint))
            {
                const string error = "The adapter configured the model but did not return a provider deployment endpoint; registry status remains registered.";
                await RecordFailureAsync("DeployModel", request.CorrelationId, error, request.ModelId);
                return new DeployModelResultDto(false, request.ModelId, deployed.ModelId, "configuration-only", DateTime.MinValue, error);
            }

            var deployedAt = DateTime.UtcNow;
            await AuditStateChangeAsync("KoreAiModelDeployed", request.CorrelationId, new
            {
                model.ModelId,
                model.ModelVersion,
                providerDeploymentId = deployed.ModelId,
                providerEndpointPresent = !string.IsNullOrWhiteSpace(deployed.Endpoint),
                deploymentTarget = request.DeploymentTarget.Trim(),
                financialAction = false
            });
            if (!_state.TryMarkDeployed(model.ModelId, deployedAt))
                throw new InvalidOperationException("The registered model disappeared before deployment state could be recorded.");
            return new DeployModelResultDto(true, model.ModelId, deployed.ModelId, "deployed", deployedAt, null);
        }
        catch (Exception ex)
        {
            await RecordFailureAsync("DeployModel", request.CorrelationId, ex.Message, request.ModelId, ex);
            return new DeployModelResultDto(false, request.ModelId, string.Empty, "failed", DateTime.MinValue, ex.Message);
        }
    }

    public async Task<AbEvaluationResultDto> RunAbEvaluationAsync(AbEvaluationRequestDto request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await ValidateAsync("RunAbEvaluation", request.CorrelationId, () =>
        {
            if (string.IsNullOrWhiteSpace(request.ModelAId) || string.IsNullOrWhiteSpace(request.ModelBId)) return "Both model IDs are required.";
            if (string.Equals(request.ModelAId, request.ModelBId, StringComparison.OrdinalIgnoreCase)) return "A/B evaluation requires two different models.";
            if (request.TestCases is null || request.TestCases.Count == 0) return "At least one test case is required.";
            if (request.TestCases.Count > MaxAbCases) return $"A/B evaluation cannot exceed {MaxAbCases} test cases.";
            if (!SupportedMetric(request.EvaluationMetric)) return "EvaluationMetric must be success-rate, confidence, or latency.";
            if (!_state.TryGetModel(request.ModelAId, out _)) return $"Model '{request.ModelAId}' is not registered.";
            if (!_state.TryGetModel(request.ModelBId, out _)) return $"Model '{request.ModelBId}' is not registered.";
            return null;
        });
        _state.TryGetModel(request.ModelAId, out var modelA);
        _state.TryGetModel(request.ModelBId, out var modelB);

        var resultsA = new List<ModelInferenceResultDto>(request.TestCases.Count);
        var resultsB = new List<ModelInferenceResultDto>(request.TestCases.Count);
        foreach (var testCase in request.TestCases)
        {
            ct.ThrowIfCancellationRequested();
            resultsA.Add(await RunInferenceAsync(new ModelInferenceRequestDto(
                modelA.ModelId, modelA.ModelVersion, KoreAiPlatformIntegrationState.CopyObjects(testCase), null, request.CorrelationId), ct));
            resultsB.Add(await RunInferenceAsync(new ModelInferenceRequestDto(
                modelB.ModelId, modelB.ModelVersion, KoreAiPlatformIntegrationState.CopyObjects(testCase), null, request.CorrelationId), ct));
        }

        var scoreA = EvaluationScore(resultsA, request.EvaluationMetric);
        var scoreB = EvaluationScore(resultsB, request.EvaluationMetric);
        var winner = scoreA == scoreB
            ? string.Compare(modelA.ModelId, modelB.ModelId, StringComparison.OrdinalIgnoreCase) <= 0 ? modelA.ModelId : modelB.ModelId
            : scoreA > scoreB ? modelA.ModelId : modelB.ModelId;
        var significance = scoreA == scoreB ? 0m : Math.Min(1m, Math.Abs(scoreA - scoreB) / Math.Max(Math.Max(Math.Abs(scoreA), Math.Abs(scoreB)), 0.000001m));
        return new AbEvaluationResultDto(
            true,
            $"eval-{Guid.NewGuid():N}",
            winner,
            new Dictionary<string, decimal>(StringComparer.OrdinalIgnoreCase) { [modelA.ModelId] = scoreA, [modelB.ModelId] = scoreB },
            significance,
            DateTime.UtcNow);
    }

    public async Task<ModelHealthDto> GetModelHealthAsync(string modelId, string correlationId, CancellationToken ct = default)
    {
        await ValidateAsync("GetModelHealth", correlationId, () => string.IsNullOrWhiteSpace(modelId) ? "ModelId is required." : null);
        ct.ThrowIfCancellationRequested();
        if (!_state.TryGetModel(modelId.Trim(), out _)) throw new KeyNotFoundException($"Model '{modelId}' is not registered.");
        var usage = _state.GetUsage(modelId.Trim());
        var failed = usage.Count(item => !item.Success);
        var successRate = usage.Length == 0 ? 0m : decimal.Round((usage.Length - failed) * 100m / usage.Length, 4);
        var status = usage.Length == 0 ? "unknown" : failed == 0 ? "healthy" : failed == usage.Length ? "unhealthy" : "degraded";
        return new ModelHealthDto(modelId.Trim(), status, successRate,
            usage.Length == 0 ? 0m : decimal.Round((decimal)usage.Average(item => item.LatencyMs), 4),
            usage.Length, failed, DateTime.UtcNow);
    }

    public async Task<ExplainabilityResultDto> GetPredictionExplanationAsync(ExplainabilityRequestDto request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await ValidateAsync("GetPredictionExplanation", request.CorrelationId, () =>
        {
            if (string.IsNullOrWhiteSpace(request.ModelId)) return "ModelId is required.";
            if (string.IsNullOrWhiteSpace(request.PredictionId)) return "PredictionId is required.";
            if (!SupportedExplanation(request.ExplanationMethod)) return "ExplanationMethod must be normalized-contribution or feature-importance.";
            return null;
        });
        ct.ThrowIfCancellationRequested();
        if (!_state.TryGetPrediction(request.PredictionId.Trim(), out var snapshot) ||
            !string.Equals(snapshot.ModelId, request.ModelId.Trim(), StringComparison.OrdinalIgnoreCase))
            return new ExplainabilityResultDto(false, request.ModelId, request.PredictionId,
                new Dictionary<string, decimal>(), string.Empty, "No stored prediction snapshot matches the requested model and prediction ID.");

        var values = snapshot.Features
            .Select(item => (item.Key, Value: NumericContribution(item.Value)))
            .Where(item => item.Value.HasValue)
            .ToArray();
        if (values.Length == 0)
            return new ExplainabilityResultDto(false, request.ModelId, request.PredictionId,
                new Dictionary<string, decimal>(), string.Empty, "The stored prediction has no numeric or boolean features to explain.");
        var denominator = values.Sum(item => Math.Abs(item.Value!.Value));
        var importance = values.ToDictionary(
            item => item.Key,
            item => denominator == 0m ? 1m / values.Length : Math.Abs(item.Value!.Value) / denominator,
            StringComparer.OrdinalIgnoreCase);
        var top = importance.OrderByDescending(item => item.Value).ThenBy(item => item.Key, StringComparer.OrdinalIgnoreCase).First().Key;
        return new ExplainabilityResultDto(true, snapshot.ModelId, snapshot.PredictionId, importance, top,
            "Deterministic normalized input contribution; this is not a provider-native causal or SHAP explanation.");
    }

    public async Task<DataDriftResultDto> DetectDataDriftAsync(DataDriftRequestDto request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        await ValidateAsync("DetectDataDrift", request.CorrelationId, () =>
        {
            if (string.IsNullOrWhiteSpace(request.ModelId)) return "ModelId is required.";
            if (!_state.TryGetModel(request.ModelId, out _)) return $"Model '{request.ModelId}' is not registered.";
            if (request.RecentData is null) return "RecentData is required.";
            if (request.BaselineSampleSize < 2) return "BaselineSampleSize must be at least 2.";
            if (request.RecentData.Count < request.BaselineSampleSize + 2) return "RecentData must contain the baseline plus at least two current samples.";
            return null;
        });
        ct.ThrowIfCancellationRequested();

        var baseline = request.RecentData.Take(request.BaselineSampleSize).ToArray();
        var current = request.RecentData.Skip(request.BaselineSampleSize).ToArray();
        var commonNames = baseline.Concat(current).SelectMany(point => point.Keys).Distinct(StringComparer.OrdinalIgnoreCase);
        var featureDrift = new List<FeatureDriftDto>();
        foreach (var name in commonNames.OrderBy(value => value, StringComparer.OrdinalIgnoreCase))
        {
            if (!TryNumericSeries(baseline, name, out var baselineValues) || !TryNumericSeries(current, name, out var currentValues)) continue;
            var baselineMean = baselineValues.Average();
            var currentMean = currentValues.Average();
            var scale = Math.Max(1m, Math.Max(Math.Abs(baselineMean), Math.Abs(currentMean)));
            var score = Math.Min(1m, Math.Abs(currentMean - baselineMean) / scale);
            featureDrift.Add(new FeatureDriftDto(name, score, baselineMean, currentMean,
                score >= DriftThreshold ? "mean-shift" : "stable"));
        }
        if (featureDrift.Count == 0)
            throw new ArgumentException("RecentData must contain at least one numeric feature present in every baseline and current sample.");
        var drifted = featureDrift.Where(item => item.DriftScore >= DriftThreshold).ToArray();
        return new DataDriftResultDto(true, request.ModelId, drifted.Length > 0,
            featureDrift.Average(item => item.DriftScore), drifted, DateTime.UtcNow);
    }

    public async Task<AiIntegrationMetricsDto> GetMetricsAsync(
        string? modelId,
        DateTime from,
        DateTime to,
        string correlationId,
        CancellationToken ct = default)
    {
        await ValidateAsync("GetMetrics", correlationId, () =>
        {
            if (from == default || to == default) return "From and To are required.";
            if (from > to) return "From must be before or equal to To.";
            if (!string.IsNullOrWhiteSpace(modelId) && !_state.TryGetModel(modelId, out _)) return $"Model '{modelId}' is not registered.";
            return null;
        });
        ct.ThrowIfCancellationRequested();
        var fromUtc = ToUtc(from);
        var toUtc = ToUtc(to);
        var usage = _state.GetUsage(modelId, fromUtc, toUtc);
        var failed = usage.LongCount(item => !item.Success);
        var latencies = usage.Select(item => item.LatencyMs).OrderBy(value => value).ToArray();
        var p99 = latencies.Length == 0 ? 0m : latencies[Math.Max(0, (int)Math.Ceiling(latencies.Length * 0.99m) - 1)];
        return new AiIntegrationMetricsDto(
            string.IsNullOrWhiteSpace(modelId) ? null : modelId.Trim(),
            usage.LongLength,
            failed,
            usage.Length == 0 ? 0m : decimal.Round((usage.LongLength - failed) * 100m / usage.LongLength, 4),
            usage.Length == 0 ? 0m : decimal.Round((decimal)usage.Average(item => item.LatencyMs), 4),
            p99,
            string.IsNullOrWhiteSpace(modelId) ? _state.ListModels().Length : 1,
            fromUtc,
            toUtc);
    }

    private async Task ValidateAsync(string operation, string correlationId, Func<string?> validation)
    {
        var error = ValidateCorrelation(correlationId) ?? validation();
        if (error is null) return;
        await RecordFailureAsync(operation, correlationId, error, null);
        throw new ArgumentException(error);
    }

    private async Task RecordInferenceAsync(
        string correlationId,
        string modelId,
        string modelVersion,
        bool success,
        long latencyMs,
        PredictionSnapshot? snapshot)
    {
        await AuditStateChangeAsync("KoreAiInferenceRecorded", correlationId, new
        {
            modelId,
            modelVersion,
            success,
            latencyMs,
            predictionId = snapshot?.PredictionId,
            featureCount = snapshot?.Features.Count ?? 0,
            rawFeaturesLogged = false,
            financialAction = false
        });
        _state.RecordUsage(new PlatformUsageEvent(DateTime.UtcNow, modelId.Trim(), success, Math.Max(0, latencyMs)), snapshot);
    }

    private async Task AuditStateChangeAsync(string action, string correlationId, object payload)
    {
        var data = new { correlationId, timestampUtc = DateTime.UtcNow, source = nameof(KoreAiPlatformIntegrationService), payload };
        await _auditTrail.LogAsync(action, data);
        await _structuredLogger.LogInformationAsync(action, data);
    }

    private async Task RecordFailureAsync(string operation, string? correlationId, string error, string? subjectId, Exception? exception = null)
    {
        var data = new
        {
            correlationId,
            severity = "Error",
            timestampUtc = DateTime.UtcNow,
            source = nameof(KoreAiPlatformIntegrationService),
            operation,
            subjectId,
            error,
            exceptionType = exception?.GetType().Name,
            rawFeaturesLogged = false
        };
        Exception? auditError = null;
        try { await _auditTrail.LogAsync($"KoreAi{operation}Failed", data); }
        catch (Exception ex) { auditError = ex; }
        try { await _structuredLogger.LogErrorAsync($"KoreAI operation {operation} failed", exception, data); }
        catch when (auditError is not null) { throw new AggregateException(auditError); }
        if (auditError is not null) throw new InvalidOperationException("Failure audit emission failed.", auditError);
    }

    private static string? ValidateRegistration(RegisterModelRequestDto request)
    {
        if (string.IsNullOrWhiteSpace(request.ModelName)) return "ModelName is required.";
        if (string.IsNullOrWhiteSpace(request.ModelVersion)) return "ModelVersion is required.";
        if (string.IsNullOrWhiteSpace(request.ModelType)) return "ModelType is required.";
        if (string.IsNullOrWhiteSpace(request.ArtifactPath)) return "ArtifactPath is required.";
        if (request.Metadata is null) return "Metadata is required.";
        if (string.IsNullOrWhiteSpace(request.RegisteredBy)) return "RegisteredBy is required.";
        return ValidateArtifact(request.ArtifactPath.Trim());
    }

    private static string? ValidateArtifact(string artifact)
    {
        if (Uri.TryCreate(artifact, UriKind.Absolute, out var uri))
        {
            if (uri.Scheme is not ("https" or "azureml" or "abfss" or "s3")) return "Artifact URI scheme is not allowed.";
            if (!string.IsNullOrEmpty(uri.UserInfo) || !string.IsNullOrEmpty(uri.Query) || !string.IsNullOrEmpty(uri.Fragment))
                return "Artifact URI cannot contain credentials, query parameters, or fragments.";
            return null;
        }
        if (Path.IsPathRooted(artifact)) return "ArtifactPath must be a URI or safe relative logical path.";
        var segments = artifact.Replace('\\', '/').Split('/', StringSplitOptions.RemoveEmptyEntries);
        if (segments.Length == 0 || segments.Any(segment => segment is "." or "..")) return "ArtifactPath cannot contain traversal segments.";
        if (artifact.Contains(':', StringComparison.Ordinal)) return "ArtifactPath contains an invalid logical path character.";
        return null;
    }

    private static string? ValidateCorrelation(string correlationId)
        => Guid.TryParse(correlationId, out var parsed) && parsed.Version == 4
            ? null
            : "CorrelationId must be a UUID version 4.";

    private static string StableModelId(string name, string version)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(ModelKey(name, version)));
        return $"model-{Convert.ToHexString(hash[..12]).ToLowerInvariant()}";
    }

    private static string ModelKey(string name, string version) => $"{name.Trim().ToUpperInvariant()}\u001f{version.Trim().ToUpperInvariant()}";

    private static ModelRegistryDto ToDto(PlatformModelRegistration model)
        => new(model.ModelId, model.ModelName, model.ModelVersion, model.ModelType, model.ArtifactPath,
            model.Status, model.RegisteredAtUtc, model.DeployedAtUtc, KoreAiPlatformIntegrationState.CopyStrings(model.Metadata));

    private static string RedactArtifact(string artifact)
        => Uri.TryCreate(artifact, UriKind.Absolute, out var uri) ? $"{uri.Scheme}://{uri.Host}/..." : artifact;

    private static bool TryReadText(IDictionary<string, object> values, string key, out string? value)
    {
        var item = values.FirstOrDefault(item => string.Equals(item.Key, key, StringComparison.OrdinalIgnoreCase));
        value = item.Value as string;
        return !string.IsNullOrWhiteSpace(value);
    }

    private static bool SupportedMetric(string metric)
        => metric?.Trim().ToLowerInvariant() is "success-rate" or "confidence" or "latency";

    private static decimal EvaluationScore(IReadOnlyList<ModelInferenceResultDto> results, string metric)
        => metric.Trim().ToLowerInvariant() switch
        {
            "success-rate" => results.Count(item => item.Success) / (decimal)results.Count,
            "confidence" => results.Average(item => item.Success ? item.ConfidenceScore : 0m),
            "latency" => 1m / (1m + results.Average(item => (decimal)Math.Max(0, item.InferenceMs))),
            _ => throw new ArgumentOutOfRangeException(nameof(metric))
        };

    private static bool SupportedExplanation(string method)
        => method?.Trim().ToLowerInvariant() is "normalized-contribution" or "feature-importance";

    private static decimal? NumericContribution(object value)
    {
        if (value is bool boolean) return boolean ? 1m : 0m;
        return TryDecimal(value, out var number) ? number : null;
    }

    private static bool TryNumericSeries(
        IReadOnlyList<IDictionary<string, object>> points,
        string featureName,
        out decimal[] values)
    {
        var result = new decimal[points.Count];
        for (var index = 0; index < points.Count; index++)
        {
            var item = points[index].FirstOrDefault(item => string.Equals(item.Key, featureName, StringComparison.OrdinalIgnoreCase));
            if (item.Key is null || item.Value is bool || !TryDecimal(item.Value, out result[index]))
            {
                values = Array.Empty<decimal>();
                return false;
            }
        }
        values = result;
        return true;
    }

    private static bool TryDecimal(object value, out decimal result)
    {
        try
        {
            result = value switch
            {
                decimal number => number,
                byte number => number,
                sbyte number => number,
                short number => number,
                ushort number => number,
                int number => number,
                uint number => number,
                long number => number,
                ulong number => number,
                float number when float.IsFinite(number) => Convert.ToDecimal(number, CultureInfo.InvariantCulture),
                double number when double.IsFinite(number) => Convert.ToDecimal(number, CultureInfo.InvariantCulture),
                _ => throw new InvalidCastException()
            };
            return true;
        }
        catch (Exception) when (value is not decimal)
        {
            result = 0m;
            return false;
        }
    }

    private static DateTime? ToUtc(DateTime? value)
        => value.HasValue ? ToUtc(value.Value) : null;

    private static DateTime ToUtc(DateTime value)
        => value.Kind == DateTimeKind.Utc ? value : value.ToUniversalTime();
}