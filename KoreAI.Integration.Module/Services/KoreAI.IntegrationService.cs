using System.Collections.Concurrent;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KoreAI.Integration.Module.Services;

public sealed partial class KoreAIIntegrationService : IKoreAIIntegrationService
{
    private readonly ILogger<KoreAIIntegrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IKoreAIService _provider;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ConcurrentDictionary<string, RegisteredModel> _models = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, TrainingState> _trainingJobs = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentQueue<UsageEvent> _usageEvents = new();

    public KoreAIIntegrationService(
        ILogger<KoreAIIntegrationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IKoreAIService provider,
        IHttpClientFactory httpClientFactory,
        KoreAIIntegrationState state)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _structuredLogger = structuredLogger ?? throw new ArgumentNullException(nameof(structuredLogger));
        _provider = provider ?? throw new ArgumentNullException(nameof(provider));
        _httpClientFactory = httpClientFactory ?? throw new ArgumentNullException(nameof(httpClientFactory));
        ArgumentNullException.ThrowIfNull(state);
        _models = state.Models;
        _trainingJobs = state.TrainingJobs;
        _usageEvents = state.UsageEvents;
    }

    public async Task<HealthCheckResult> GetHealthAsync()
    {
        try
        {
            var health = await _provider.GetServiceHealthAsync();
            return new HealthCheckResult(
                string.Equals(health.Status, "Healthy", StringComparison.OrdinalIgnoreCase),
                ServiceVersion,
                DateTime.UtcNow,
                _models.Values.Count(model => model.Status == "configured"),
                _usageEvents.Count(item => item.TimestampUtc.Date == DateTime.UtcNow.Date));
        }
        catch (Exception ex)
        {
            await AuditFailureAsync("GetHealth", ex);
            return new HealthCheckResult(false, ServiceVersion, DateTime.UtcNow, _models.Count, 0);
        }
    }

    public async Task<IEnumerable<ModelInfo>> ListModelsAsync()
    {
        try
        {
            var providerModels = await _provider.GetAvailableModelsAsync();
            var result = providerModels.ToDictionary(
                model => model.ModelId,
                model => new ModelInfo(
                    model.ModelId,
                    model.Name,
                    model.Type,
                    "provider-managed",
                    model.IsAvailable ? "available" : "unavailable",
                    CapabilitiesFor(model.Type),
                    model.CreatedAt),
                StringComparer.OrdinalIgnoreCase);
            foreach (var local in _models.Values) result[local.ModelId] = local.ToModelInfo();
            return result.Values.OrderBy(model => model.ModelId, StringComparer.OrdinalIgnoreCase).ToArray();
        }
        catch (Exception ex)
        {
            await AuditFailureAsync("ListModels", ex);
            throw new InvalidOperationException(
                "Unable to list provider models. Verify the AI provider endpoint and credentials.", ex);
        }
    }

    public async Task<ModelInfo> GetModelAsync(string modelId)
    {
        RequireText(modelId, nameof(modelId));
        if (_models.TryGetValue(modelId, out var configured)) return configured.ToModelInfo();
        var providerModel = (await ListModelsAsync()).FirstOrDefault(
            model => string.Equals(model.ModelId, modelId, StringComparison.OrdinalIgnoreCase));
        return providerModel ?? throw new KeyNotFoundException(
            $"Model '{modelId}' is not configured locally and was not returned by the AI provider.");
    }

    public async Task<ModelDeployResult> DeployModelAsync(DeployModelRequest request)
    {
        if (request is null) return new ModelDeployResult(false, null, null, "Request is required.");
        var validationError = ValidateModelConfiguration(request);
        if (validationError is not null)
        {
            await AuditValidationFailureAsync("ConfigureModel", validationError);
            return new ModelDeployResult(false, null, null, validationError);
        }

        var modelId = $"{request.ModelName.Trim()}:{request.Version.Trim()}";
        try
        {
            var configured = await _provider.ConfigureModelAsync(modelId, new ModelConfiguration(
                ReadDouble(request.Config, "temperature", 0.2, 0, 2),
                ReadInt(request.Config, "maxTokens", 4096, 1, 128_000),
                ReadStrings(request.Config, "allowedUsers"),
                ReadBool(request.Config, "enabled", true)));
            if (!configured)
            {
                const string error = "The AI provider rejected model configuration; no model was registered or deployed.";
                await AuditValidationFailureAsync("ConfigureModel", error, new { modelId });
                return new ModelDeployResult(false, null, null, error);
            }

            var registration = new RegisteredModel(
                modelId, request.ModelName.Trim(), InferModelType(request.Config), request.Version.Trim(),
                "configured", DateTime.UtcNow, Math.Max(1, request.Replicas ?? 1));
            _models[modelId] = registration;
            await AuditMutationAsync("KoreAIModelConfigured", new
            {
                modelId,
                registration.Version,
                registration.Replicas,
                status = registration.Status,
                providerDeploymentClaimed = false
            });
            return new ModelDeployResult(true, modelId, null, null);
        }
        catch (Exception ex)
        {
            await AuditFailureAsync("ConfigureModel", ex, new { modelId });
            return new ModelDeployResult(false, null, null,
                $"Model configuration failed: {ex.Message}. Verify provider configuration and model parameters.");
        }
    }

    public async Task<bool> UndeployModelAsync(string modelId)
    {
        if (string.IsNullOrWhiteSpace(modelId))
        {
            await AuditValidationFailureAsync("RemoveModelConfiguration", "modelId is required.");
            return false;
        }
        if (!_models.TryRemove(modelId, out var removed))
        {
            await AuditValidationFailureAsync("RemoveModelConfiguration",
                $"Model '{modelId}' is not in the local configured-model registry.");
            return false;
        }
        await AuditMutationAsync("KoreAIModelConfigurationRemoved", new
        {
            modelId = removed.ModelId,
            previousStatus = removed.Status,
            providerResourceDeleted = false
        });
        return true;
    }

    public async Task<ModelStatus> GetModelStatusAsync(string modelId)
    {
        var model = await GetModelAsync(modelId);
        var events = _usageEvents.Where(item =>
            string.Equals(item.ModelId, modelId, StringComparison.OrdinalIgnoreCase)).ToArray();
        var replicas = _models.TryGetValue(modelId, out var configured) ? configured.Replicas : 0;
        return new ModelStatus(
            model.ModelId,
            model.Status,
            replicas,
            events.Length == 0 ? 0 : events.Average(item => item.LatencyMs),
            events.LongCount(item => item.TimestampUtc >= DateTime.UtcNow.AddMinutes(-1)),
            DateTime.UtcNow);
    }

    public async Task<InferenceResult> RunInferenceAsync(InferenceRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || request.Input is null || request.Input.Count == 0)
            return new InferenceResult(false, null, null, 0, "ModelId and at least one input field are required.");

        return await TrackAsync(request.ModelId, "inference", async () =>
        {
            var prompt = JsonSerializer.Serialize(new { input = request.Input, parameters = request.Parameters });
            var result = await _provider.GetChatCompletionAsync(new ChatCompletionRequest(
                request.ModelId,
                new[]
                {
                    new ChatMessage("system", "Return a concise JSON-compatible inference result based only on the supplied input."),
                    new ChatMessage("user", prompt)
                },
                ReadNullableDouble(request.Parameters, "temperature"),
                ReadNullableInt(request.Parameters, "maxTokens"),
                null));
            var mapped = new InferenceResult(true, new Dictionary<string, object>
            {
                ["result"] = result.Response.Content,
                ["providerRequestId"] = result.Id,
                ["providerModel"] = result.Model
            }, null, 0, null);
            return (mapped, result.TotalTokens);
        }, result => result.Success,
        ex => new InferenceResult(false, null, null, 0, $"Provider inference failed: {ex.Message}"));
    }

    public async Task<BatchInferenceResult> RunBatchInferenceAsync(BatchInferenceRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId))
            return new BatchInferenceResult(false, Array.Empty<InferenceResult>(), 0, "ModelId is required.");
        var inputs = request.Inputs?.ToArray() ?? Array.Empty<Dictionary<string, object>>();
        if (inputs.Length == 0)
            return new BatchInferenceResult(false, Array.Empty<InferenceResult>(), 0, "At least one batch input is required.");

        var stopwatch = System.Diagnostics.Stopwatch.StartNew();
        var results = new List<InferenceResult>(inputs.Length);
        foreach (var input in inputs)
            results.Add(await RunInferenceAsync(new InferenceRequest(request.ModelId, input, request.Parameters)));
        stopwatch.Stop();
        var success = results.All(result => result.Success);
        return new BatchInferenceResult(success, results, stopwatch.ElapsedMilliseconds,
            success ? null : "One or more provider inference requests failed; inspect individual results.");
    }

    public async Task<StreamingInferenceResult> StartStreamingInferenceAsync(StreamingInferenceRequest request)
    {
        if (request is null)
            return new StreamingInferenceResult(false, null, "Request is required.");
        if (!TryValidateCallback(request.CallbackUrl, out var callback, out var error))
            return new StreamingInferenceResult(false, null, error);
        var streamId = $"callback-{Guid.NewGuid():N}";
        var inference = await RunInferenceAsync(new InferenceRequest(request.ModelId, request.Input));
        if (!inference.Success) return new StreamingInferenceResult(false, null, inference.ErrorMessage);

        try
        {
            var response = await _httpClientFactory.CreateClient().PostAsJsonAsync(callback, new { streamId, inference });
            if (!response.IsSuccessStatusCode)
            {
                var callbackError = $"Callback returned HTTP {(int)response.StatusCode} ({response.ReasonPhrase}).";
                await AuditValidationFailureAsync("InferenceCallback", callbackError,
                    new { streamId, callback = callback!.GetLeftPart(UriPartial.Authority) });
                return new StreamingInferenceResult(false, null, callbackError);
            }
            await AuditMutationAsync("KoreAIInferenceCallbackDelivered", new
            {
                streamId,
                modelId = request.ModelId,
                callback = callback!.GetLeftPart(UriPartial.Authority)
            });
            return new StreamingInferenceResult(true, streamId, null);
        }
        catch (Exception ex)
        {
            await AuditFailureAsync("InferenceCallback", ex, new { streamId });
            return new StreamingInferenceResult(false, null, $"Inference completed, but callback delivery failed: {ex.Message}");
        }
    }

    public async Task<TextGenerationResult> GenerateTextAsync(TextGenerationRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || string.IsNullOrWhiteSpace(request.Prompt))
            return new TextGenerationResult(false, null, 0, "ModelId and Prompt are required.");
        return await TrackAsync(request.ModelId, "generation", async () =>
        {
            var result = await _provider.GetCompletionAsync(new CompletionRequest(
                request.ModelId, request.Prompt, request.Temperature, request.MaxTokens, request.StopSequences?.ToArray()));
            return (new TextGenerationResult(true, result.Text, result.PromptTokens + result.CompletionTokens, null),
                result.PromptTokens + result.CompletionTokens);
        }, result => result.Success,
        ex => new TextGenerationResult(false, null, 0, $"Provider text generation failed: {ex.Message}"));
    }

    public async Task<IntegrationCompletionResult> CompleteTextAsync(IntegrationCompletionRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || string.IsNullOrWhiteSpace(request.Text))
            return new IntegrationCompletionResult(false, null, 0, "ModelId and Text are required.");
        return await TrackAsync(request.ModelId, "completion", async () =>
        {
            var result = await _provider.GetCompletionAsync(new CompletionRequest(
                request.ModelId, request.Text, request.Temperature, request.MaxTokens, null));
            var tokens = result.PromptTokens + result.CompletionTokens;
            return (new IntegrationCompletionResult(true, result.Text, tokens, null), tokens);
        }, result => result.Success,
        ex => new IntegrationCompletionResult(false, null, 0, $"Provider completion failed: {ex.Message}"));
    }

    public async Task<IntegrationSummarizationResult> SummarizeTextAsync(IntegrationSummarizationRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || string.IsNullOrWhiteSpace(request.Text))
            return new IntegrationSummarizationResult(false, null, "ModelId and Text are required.");
        return await TrackAsync(request.ModelId, "summarization", async () =>
        {
            var result = await _provider.SummarizeTextAsync(new SummarizationRequest(request.Text, request.MaxLength, request.Style));
            return (new IntegrationSummarizationResult(true, result.Summary, null), 0);
        }, result => result.Success,
        ex => new IntegrationSummarizationResult(false, null, $"Provider summarization failed: {ex.Message}"));
    }

    public async Task<IntegrationEmbeddingResult> GenerateEmbeddingsAsync(IntegrationEmbeddingRequest request)
    {
        var texts = request?.Texts?.ToArray() ?? Array.Empty<string>();
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || texts.Length == 0 || texts.Any(string.IsNullOrWhiteSpace))
            return new IntegrationEmbeddingResult(false, null, 0, "ModelId and one or more non-empty texts are required.");
        return await TrackAsync(request.ModelId, "embedding", async () =>
        {
            var result = await _provider.GetEmbeddingsAsync(new EmbeddingRequest(request.ModelId, texts));
            var vectors = result.Embeddings.OrderBy(item => item.Index)
                .Select(item => item.Vector.Select(value => (float)value).ToArray()).ToArray();
            if (vectors.Length != texts.Length || vectors.Any(vector => vector.Length == 0) ||
                vectors.Select(vector => vector.Length).Distinct().Count() != 1)
                throw new InvalidOperationException("Provider returned missing or inconsistent embedding dimensions.");
            return (new IntegrationEmbeddingResult(true, vectors, vectors[0].Length, null), result.TotalTokens);
        }, result => result.Success,
        ex => new IntegrationEmbeddingResult(false, null, 0, $"Provider embedding generation failed: {ex.Message}"));
    }

    public async Task<SimilarityResult> ComputeSimilarityAsync(SimilarityRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.Text1) || string.IsNullOrWhiteSpace(request.Text2))
            return new SimilarityResult(false, null, "Text1 and Text2 are required.");
        var embeddings = await GenerateEmbeddingsAsync(new IntegrationEmbeddingRequest(request.ModelId, new[] { request.Text1, request.Text2 }));
        var vectors = embeddings.Embeddings?.ToArray();
        return !embeddings.Success || vectors is null || vectors.Length != 2
            ? new SimilarityResult(false, null, embeddings.ErrorMessage ?? "Provider did not return two embeddings.")
            : new SimilarityResult(true, Cosine(vectors[0], vectors[1]), null);
    }

    public async Task<SemanticSearchResult> SemanticSearchAsync(SemanticSearchRequest request)
    {
        var documents = request?.Documents?.ToArray() ?? Array.Empty<string>();
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || string.IsNullOrWhiteSpace(request.Query) ||
            documents.Length == 0 || documents.Any(string.IsNullOrWhiteSpace) || request.TopK <= 0)
            return new SemanticSearchResult(false, Array.Empty<SearchMatch>(),
                "ModelId, Query, non-empty Documents, and TopK greater than zero are required.");
        var embeddings = await GenerateEmbeddingsAsync(new IntegrationEmbeddingRequest(
            request.ModelId, new[] { request.Query }.Concat(documents)));
        var vectors = embeddings.Embeddings?.ToArray();
        if (!embeddings.Success || vectors is null || vectors.Length != documents.Length + 1)
            return new SemanticSearchResult(false, Array.Empty<SearchMatch>(),
                embeddings.ErrorMessage ?? "Provider returned an unexpected embedding count.");
        var matches = documents.Select((document, index) =>
                new SearchMatch(index, document, Cosine(vectors[0], vectors[index + 1])))
            .OrderByDescending(match => match.Score).ThenBy(match => match.Index)
            .Take(Math.Min(request.TopK, documents.Length)).ToArray();
        return new SemanticSearchResult(true, matches, null);
    }

    public async Task<IntegrationClassificationResult> ClassifyAsync(IntegrationClassificationRequest request)
    {
        var labels = request?.Labels?.Where(label => !string.IsNullOrWhiteSpace(label))
            .Distinct(StringComparer.OrdinalIgnoreCase).ToArray() ?? Array.Empty<string>();
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || string.IsNullOrWhiteSpace(request.Text) || labels.Length < 2)
            return new IntegrationClassificationResult(false, null, null, null,
                "ModelId, Text, and at least two distinct non-empty Labels are required.");
        return await TrackAsync(request.ModelId, "classification", async () =>
        {
            var result = await _provider.ClassifyTextAsync(new ClassificationRequest(request.Text, labels, request.ModelId));
            return (new IntegrationClassificationResult(true, result.PredictedCategory, result.Confidence,
                result.CategoryScores.Select(score => new LabelScore(score.Key, score.Value)).ToArray(), null), 0);
        }, result => result.Success,
        ex => new IntegrationClassificationResult(false, null, null, null, $"Provider classification failed: {ex.Message}"));
    }

    public async Task<SentimentResult> AnalyzeSentimentAsync(SentimentRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || string.IsNullOrWhiteSpace(request.Text))
            return new SentimentResult(false, null, null, null, "ModelId and Text are required.");
        return await TrackAsync(request.ModelId, "sentiment", async () =>
        {
            var result = await _provider.ClassifyTextAsync(new ClassificationRequest(
                request.Text, new[] { "positive", "neutral", "negative" }, request.ModelId));
            return (new SentimentResult(true, result.PredictedCategory, result.Confidence, result.CategoryScores, null), 0);
        }, result => result.Success,
        ex => new SentimentResult(false, null, null, null, $"Provider sentiment analysis failed: {ex.Message}"));
    }

    public async Task<EntityExtractionResult> ExtractEntitiesAsync(EntityExtractionRequest request)
    {
        var types = request?.EntityTypes?.Where(type => !string.IsNullOrWhiteSpace(type)).ToArray() ?? Array.Empty<string>();
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || string.IsNullOrWhiteSpace(request.Text))
            return new EntityExtractionResult(false, null, "ModelId and Text are required.");
        return await TrackAsync(request.ModelId, "entity-extraction", async () =>
        {
            var typeInstruction = types.Length == 0 ? "all relevant entity types" : string.Join(", ", types);
            var result = await _provider.GetChatCompletionAsync(new ChatCompletionRequest(
                request.ModelId,
                new[]
                {
                    new ChatMessage("system", $"Extract {typeInstruction}. Return only a JSON array with text, type, startIndex, endIndex, confidence. Indexes must refer to the supplied text."),
                    new ChatMessage("user", request.Text)
                }, 0, 4096, null));
            return (new EntityExtractionResult(true, ParseEntities(result.Response.Content, request.Text), null), result.TotalTokens);
        }, result => result.Success,
        ex => new EntityExtractionResult(false, null, $"Provider entity extraction failed or returned invalid JSON: {ex.Message}"));
    }

    public async Task<FraudDetectionResult> DetectFraudAsync(FraudDetectionRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.TransactionId) || request.Amount < 0 ||
            string.IsNullOrWhiteSpace(request.Currency) || string.IsNullOrWhiteSpace(request.SourceAccount) ||
            string.IsNullOrWhiteSpace(request.DestinationAccount))
            return new FraudDetectionResult(false, null, null, null,
                "TransactionId, non-negative Amount, Currency, SourceAccount, and DestinationAccount are required.");

        var factors = new List<string>
        {
            "READ-ONLY deterministic assessment; no transaction was approved, blocked, altered, or executed."
        };
        decimal score = 0;
        if (request.Amount >= 100_000m) { score += 0.35m; factors.Add("amount_at_or_above_100000"); }
        if (request.Amount >= 1_000_000m) { score += 0.25m; factors.Add("amount_at_or_above_1000000"); }
        if (string.Equals(request.SourceAccount, request.DestinationAccount, StringComparison.OrdinalIgnoreCase))
        { score += 0.25m; factors.Add("same_source_and_destination"); }
        score += ScoreBooleanFeature(request.Features, "highRiskJurisdiction", 0.25m, factors);
        score += ScoreBooleanFeature(request.Features, "velocityExceeded", 0.20m, factors);
        score = Math.Min(1m, score);
        await AuditReadOnlyAnalysisAsync("FraudAssessment", request.TransactionId, score);
        return new FraudDetectionResult(true, score >= 0.7m, (double)score, factors, null);
    }

    public async Task<RiskAssessmentResult> AssessRiskAsync(RiskAssessmentRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.EntityId) ||
            string.IsNullOrWhiteSpace(request.EntityType) || request.Data is null)
            return new RiskAssessmentResult(false, null, null, null, "EntityId, EntityType, and Data are required.");

        var factors = new List<RiskFactor>
        {
            new("read_only", 0, "Advisory deterministic assessment only; it does not approve, block, alter, or execute any transaction.")
        };
        decimal score = 0;
        AddRiskFactor(request.Data, "sanctionsHit", 0.8m, "Supplied sanctionsHit flag is true.", factors, ref score);
        AddRiskFactor(request.Data, "pep", 0.35m, "Supplied politically exposed person flag is true.", factors, ref score);
        AddRiskFactor(request.Data, "highRiskJurisdiction", 0.4m, "Supplied high-risk jurisdiction flag is true.", factors, ref score);
        AddRiskFactor(request.Data, "mfaEnabled", -0.1m, "Supplied MFA control is enabled.", factors, ref score);
        score = Math.Clamp(score, 0m, 1m);
        var level = score >= 0.7m ? "high" : score >= 0.35m ? "medium" : "low";
        await AuditReadOnlyAnalysisAsync("RiskAssessment", request.EntityId, score);
        return new RiskAssessmentResult(true, level, (double)score, factors, null);
    }

    public async Task<TransactionAnalysisResult> AnalyzeTransactionAsync(TransactionAnalysisRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.TransactionId) ||
            request.TransactionData is null || request.TransactionData.Count == 0)
            return new TransactionAnalysisResult(false, null, null, null, "TransactionId and TransactionData are required.");

        var patterns = new List<string>();
        var anomalies = new List<string>();
        if (TryDecimal(request.TransactionData, "amount", out var amount) && amount >= 100_000m)
            patterns.Add("high_value_amount");
        if (ReadBool(request.TransactionData, "roundAmount", false)) patterns.Add("round_amount_flag");
        if (ReadBool(request.TransactionData, "velocityExceeded", false)) anomalies.Add("velocity_exceeded");
        if (ReadBool(request.TransactionData, "beneficiaryRecentlyAdded", false)) anomalies.Add("recent_beneficiary");
        var insights = new Dictionary<string, object>
        {
            ["mode"] = "read-only",
            ["actionTaken"] = "none",
            ["disclaimer"] = "Analysis does not approve, block, alter, or execute the transaction.",
            ["suppliedFieldCount"] = request.TransactionData.Count
        };
        await AuditReadOnlyAnalysisAsync("TransactionAnalysis", request.TransactionId, anomalies.Count);
        return new TransactionAnalysisResult(true, patterns, anomalies, insights, null);
    }

    public async Task<AnomalyDetectionResult> DetectAnomaliesAsync(AnomalyDetectionRequest request)
    {
        var points = request?.DataPoints?.ToArray() ?? Array.Empty<Dictionary<string, object>>();
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) || points.Length < 2 || request.Threshold is <= 0)
            return new AnomalyDetectionResult(false, null,
                "ModelId, at least two data points, and an optional Threshold greater than zero are required.");

        var threshold = request.Threshold ?? 2.5;
        var numericKeys = points.SelectMany(point => point.Keys)
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .Where(key => points.All(point => TryDecimal(point, key, out _)))
            .OrderBy(key => key, StringComparer.OrdinalIgnoreCase)
            .ToArray();
        if (numericKeys.Length == 0)
            return new AnomalyDetectionResult(false, null, "No numeric fields common to every data point were supplied.");

        var statistics = numericKeys.ToDictionary(key => key, key =>
        {
            var values = points.Select(point => { TryDecimal(point, key, out var value); return value; }).ToArray();
            var mean = values.Average();
            var variance = values.Select(value => (value - mean) * (value - mean)).Average();
            return (Mean: mean, StandardDeviation: (decimal)Math.Sqrt((double)variance));
        }, StringComparer.OrdinalIgnoreCase);
        var anomalies = new List<AnomalyInfo>();
        for (var index = 0; index < points.Length; index++)
        {
            var featureScores = numericKeys.Select(key =>
            {
                TryDecimal(points[index], key, out var value);
                var stats = statistics[key];
                var featureScore = stats.StandardDeviation == 0
                    ? 0
                    : Math.Abs((double)((value - stats.Mean) / stats.StandardDeviation));
                return (Key: key, Score: featureScore);
            }).ToArray();
            var score = featureScores.Max(item => item.Score);
            if (score >= threshold)
                anomalies.Add(new AnomalyInfo(index, score,
                    featureScores.Where(item => item.Score >= threshold).Select(item => item.Key).ToArray()));
        }
        await AuditReadOnlyAnalysisAsync("AnomalyDetection", request.ModelId, anomalies.Count);
        return new AnomalyDetectionResult(true, anomalies, null);
    }

    public async Task<DocumentAnalysisResult> AnalyzeDocumentAsync(DocumentAnalysisRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) ||
            request.DocumentData is null || request.DocumentData.Length == 0)
            return new DocumentAnalysisResult(false, null, null, "ModelId and non-empty DocumentData are required.");

        var detectedType = DetectDocumentType(request.DocumentData);
        var requestedType = NormalizeDocumentType(request.DocumentType);
        if (requestedType is not null && detectedType != "text" &&
            !string.Equals(requestedType, detectedType, StringComparison.OrdinalIgnoreCase))
            return new DocumentAnalysisResult(false, null, null,
                $"DocumentType '{request.DocumentType}' conflicts with detected signature/type '{detectedType}'.");
        if (!IsSupportedTextType(detectedType))
            return new DocumentAnalysisResult(false, null, null,
                $"Document type '{detectedType}' requires OCR or a binary document parser. Configure a provider-backed OCR/document-intelligence capability; no text was fabricated.");

        try
        {
            var text = StrictUtf8.GetString(request.DocumentData);
            var extracted = ParseTextDocument(detectedType, text);
            extracted["documentType"] = detectedType;
            extracted["characterCount"] = text.Length;
            return new DocumentAnalysisResult(true, extracted, extracted.Keys.OrderBy(key => key).ToArray(), null);
        }
        catch (Exception ex) when (ex is DecoderFallbackException or JsonException or FormatException or System.Xml.XmlException)
        {
            await AuditFailureAsync("AnalyzeDocument", ex, new { detectedType });
            return new DocumentAnalysisResult(false, null, null, $"Unable to parse {detectedType} document: {ex.Message}");
        }
    }

    public async Task<OCRResult> ExtractTextFromImageAsync(OCRRequest request)
    {
        if (request is null || request.ImageData is null || request.ImageData.Length == 0)
            return new OCRResult(false, null, null, "Non-empty ImageData is required.");
        var detectedType = DetectDocumentType(request.ImageData);
        if (detectedType is not ("png" or "jpeg" or "gif" or "bmp" or "tiff"))
            return new OCRResult(false, null, null, $"Input signature is '{detectedType}', not a supported image format.");

        const string error = "OCR capability is unavailable: IKoreAIService exposes no image-to-text operation. Configure and add an authenticated OCR/Document Intelligence provider before retrying; no text was fabricated.";
        await AuditValidationFailureAsync("OCRCapabilityUnavailable", error, new { detectedType, request.Language });
        return new OCRResult(false, null, null, error);
    }

    public Task<DocumentClassificationResult> ClassifyDocumentAsync(DocumentClassificationRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.ModelId) ||
            request.DocumentData is null || request.DocumentData.Length == 0)
            return Task.FromResult(new DocumentClassificationResult(false, null, null,
                "ModelId and non-empty DocumentData are required."));
        return Task.FromResult(new DocumentClassificationResult(true, DetectDocumentType(request.DocumentData), 1.0, null));
    }

    public async Task<TrainingJobResult> StartTrainingJobAsync(TrainingJobRequest request)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.BaseModelId) || string.IsNullOrWhiteSpace(request.DatasetId))
            return new TrainingJobResult(false, null, "BaseModelId and DatasetId are required.");
        if (!Uri.TryCreate(request.DatasetId, UriKind.Absolute, out var datasetUri) || datasetUri.Scheme is not ("https" or "http"))
            return new TrainingJobResult(false, null,
                "DatasetId must be an absolute http or https provider-accessible dataset URI.");

        try
        {
            var providerJob = await _provider.StartFineTuningAsync(new FineTuningRequest(
                request.BaseModelId, datasetUri.AbsoluteUri, null, request.Hyperparameters));
            if (string.IsNullOrWhiteSpace(providerJob.JobId))
                throw new InvalidOperationException("Provider returned an empty training job identifier.");
            var localCancelable = providerJob.JobId.StartsWith("studio-", StringComparison.OrdinalIgnoreCase) &&
                string.Equals(providerJob.Status, "queued", StringComparison.OrdinalIgnoreCase);
            _trainingJobs[providerJob.JobId] = new TrainingState(
                providerJob.JobId, request.BaseModelId, providerJob.Status, providerJob.StartedAt,
                null, 0, null, localCancelable);
            await AuditMutationAsync("KoreAITrainingJobStarted", new
            {
                providerJob.JobId,
                request.BaseModelId,
                providerJob.Status,
                localCancelable,
                executionAuthority = "provider"
            });
            return new TrainingJobResult(true, providerJob.JobId, null);
        }
        catch (Exception ex)
        {
            await AuditFailureAsync("StartTrainingJob", ex, new { request.BaseModelId });
            return new TrainingJobResult(false, null, $"Provider training handoff failed: {ex.Message}");
        }
    }

    public async Task<TrainingJobStatus> GetTrainingJobStatusAsync(string jobId)
    {
        RequireText(jobId, nameof(jobId));
        if (!_trainingJobs.TryGetValue(jobId, out var local))
            throw new KeyNotFoundException($"Training job '{jobId}' is not present in the local registry.");
        if (local.Status == "cancelled") return local.ToStatus();

        try
        {
            var providerStatus = await _provider.GetFineTuningStatusAsync(jobId);
            var updated = local with
            {
                Status = providerStatus.Status,
                Progress = providerStatus.Progress,
                Metrics = providerStatus.Metrics,
                CompletedAt = providerStatus.CompletedAt,
                LocalCancelable = local.LocalCancelable && IsQueued(providerStatus.Status)
            };
            _trainingJobs[jobId] = updated;
            return updated.ToStatus();
        }
        catch (Exception ex)
        {
            await AuditFailureAsync("GetTrainingJobStatus", ex, new { jobId });
            throw new InvalidOperationException(
                $"Unable to retrieve provider status for training job '{jobId}': {ex.Message}", ex);
        }
    }

    public async Task<bool> CancelTrainingJobAsync(string jobId)
    {
        if (string.IsNullOrWhiteSpace(jobId) || !_trainingJobs.TryGetValue(jobId, out var state))
        {
            await AuditValidationFailureAsync("CancelTrainingJob", "A known jobId is required.", new { jobId });
            return false;
        }
        if (!state.LocalCancelable || !IsQueued(state.Status))
        {
            await AuditValidationFailureAsync("CancelTrainingJob",
                "Cancellation was refused: the job has been handed to the provider or is active, and IKoreAIService exposes no remote cancellation operation.",
                new { jobId, state.Status });
            return false;
        }

        var cancelled = state with
        {
            Status = "cancelled",
            Progress = 0,
            CompletedAt = DateTime.UtcNow,
            LocalCancelable = false
        };
        if (!_trainingJobs.TryUpdate(jobId, cancelled, state)) return await CancelTrainingJobAsync(jobId);
        await AuditMutationAsync("KoreAITrainingHandoffCancelled", new
        {
            jobId,
            previousStatus = state.Status,
            remoteProviderCancellationClaimed = false
        });
        return true;
    }

    public Task<IEnumerable<TrainingJobInfo>> ListTrainingJobsAsync()
        => Task.FromResult<IEnumerable<TrainingJobInfo>>(_trainingJobs.Values
            .OrderByDescending(job => job.StartedAt)
            .Select(job => new TrainingJobInfo(job.JobId, job.BaseModelId, job.Status, job.StartedAt))
            .ToArray());

    public Task<UsageMetrics> GetUsageMetricsAsync(UsageMetricsRequest request)
    {
        if (request is null || request.From > request.To)
            throw new ArgumentException("Usage metric range requires From less than or equal to To.", nameof(request));
        var events = FilterUsage(request.From, request.To, request.ModelId);
        return Task.FromResult(new UsageMetrics(
            events.LongLength,
            events.Sum(item => (long)item.Tokens),
            events.Length == 0 ? 0 : events.Average(item => item.LatencyMs),
            events.GroupBy(item => item.ModelId, StringComparer.OrdinalIgnoreCase)
                .ToDictionary(group => group.Key, group => group.LongCount(), StringComparer.OrdinalIgnoreCase),
            request.From,
            request.To));
    }

    public Task<ModelMetrics> GetModelMetricsAsync(string modelId, DateTime from, DateTime to)
    {
        RequireText(modelId, nameof(modelId));
        if (from > to) throw new ArgumentException("Metric range requires from less than or equal to to.", nameof(from));
        var events = FilterUsage(from, to, modelId);
        return Task.FromResult(new ModelMetrics(
            modelId,
            events.LongLength,
            events.Sum(item => (long)item.Tokens),
            events.Length == 0 ? 0 : events.Average(item => item.LatencyMs),
            events.Length == 0 ? 0 : (double)events.LongCount(item => !item.Success) / events.LongLength,
            from,
            to));
    }
}
