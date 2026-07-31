using System.Net;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreAI.Integration.Module.Services;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;
using ServiceUnderTest = KoreAI.Integration.Module.Services.KoreAIIntegrationService;

namespace KoreAI.Integration.Module.Tests;

public sealed class KoreAIIntegrationServiceTests
{
    [Fact]
    public async Task ModelLifecycle_RegistersOnlyAfterProviderConfigurationSucceeds()
    {
        var provider = new FakeKoreAIService { ConfigureResult = true };
        var service = CreateService(provider);

        var deployed = await service.DeployModelAsync(new DeployModelRequest(
            "risk-model", "2", new Dictionary<string, object> { ["type"] = "classification" }, 2));

        Assert.True(deployed.Success);
        Assert.Equal("risk-model:2", deployed.ModelId);
        Assert.Null(deployed.Endpoint);
        var model = await service.GetModelAsync(deployed.ModelId!);
        Assert.Equal("configured", model.Status);
        Assert.Equal(2, (await service.GetModelStatusAsync(deployed.ModelId!)).Replicas);
        Assert.True(await service.UndeployModelAsync(deployed.ModelId!));
        await Assert.ThrowsAsync<KeyNotFoundException>(() => service.GetModelAsync(deployed.ModelId!));

        provider.ConfigureResult = false;
        var rejected = await service.DeployModelAsync(new DeployModelRequest("rejected", "1"));
        Assert.False(rejected.Success);
        Assert.Contains("rejected", rejected.ErrorMessage!, StringComparison.OrdinalIgnoreCase);
        await Assert.ThrowsAsync<KeyNotFoundException>(() => service.GetModelAsync("rejected:1"));
    }

    [Fact]
    public async Task InferenceAndGeneration_MapProviderResponsesAndRecordMetrics()
    {
        var provider = new FakeKoreAIService();
        var service = CreateService(provider);
        var from = DateTime.UtcNow.AddMinutes(-1);

        var inference = await service.RunInferenceAsync(new InferenceRequest(
            "chat", new Dictionary<string, object> { ["question"] = "hello" }));
        var generation = await service.GenerateTextAsync(new TextGenerationRequest("chat", "write"));

        Assert.True(inference.Success);
        Assert.Equal("provider-answer", inference.Output!["result"]);
        Assert.True(generation.Success);
        Assert.Equal("provider-completion", generation.GeneratedText);
        Assert.Equal(7, generation.TokensUsed);
        var metrics = await service.GetUsageMetricsAsync(new UsageMetricsRequest(from, DateTime.UtcNow.AddMinutes(1), "chat"));
        Assert.Equal(2, metrics.TotalRequests);
        Assert.Equal(12, metrics.TotalTokens);
        Assert.Equal(2, metrics.ByModel["chat"]);
    }

    [Fact]
    public async Task Embeddings_SimilarityAndSearchUseProviderVectors()
    {
        var service = CreateService(new FakeKoreAIService());

        var embeddings = await service.GenerateEmbeddingsAsync(new IntegrationEmbeddingRequest("embed", new[] { "x", "y" }));
        var similarity = await service.ComputeSimilarityAsync(new SimilarityRequest("embed", "same", "same"));
        var search = await service.SemanticSearchAsync(new SemanticSearchRequest(
            "embed", "query", new[] { "query", "other" }, 1));

        Assert.True(embeddings.Success);
        Assert.Equal(2, embeddings.Dimensions);
        Assert.Equal(1d, similarity.Score!.Value, 10);
        Assert.Single(search.Matches);
        Assert.Equal("query", search.Matches.Single().Document);
    }

    [Fact]
    public async Task FinancialAndAnomalyAnalysis_AreDeterministicAndReadOnly()
    {
        var service = CreateService(new FakeKoreAIService());
        var fraud = await service.DetectFraudAsync(new FraudDetectionRequest(
            "tx-1", 1_500_000m, "ZAR", "a", "b",
            new Dictionary<string, object> { ["highRiskJurisdiction"] = true, ["velocityExceeded"] = true }));
        var transaction = await service.AnalyzeTransactionAsync(new TransactionAnalysisRequest(
            "tx-1", new Dictionary<string, object> { ["amount"] = 200_000m, ["velocityExceeded"] = true }));
        var anomaly = await service.DetectAnomaliesAsync(new AnomalyDetectionRequest(
            "deterministic", new[]
            {
                new Dictionary<string, object> { ["value"] = 1m },
                new Dictionary<string, object> { ["value"] = 1m },
                new Dictionary<string, object> { ["value"] = 100m }
            }, 1));

        Assert.True(fraud.IsFraudulent);
        Assert.Contains(fraud.RiskFactors!, factor => factor.Contains("READ-ONLY", StringComparison.Ordinal));
        Assert.Equal("none", transaction.Insights!["actionTaken"]);
        Assert.NotEmpty(anomaly.Anomalies!);
    }

    [Fact]
    public async Task TrainingLifecycle_CancelsOnlyLocalQueuedHandoff()
    {
        var provider = new FakeKoreAIService
        {
            FineTuningJob = new FineTuningJob("studio-local", "base", "queued", DateTime.UtcNow, null)
        };
        var service = CreateService(provider);
        var local = await service.StartTrainingJobAsync(new TrainingJobRequest("base", "https://data.example/train.jsonl"));
        Assert.True(local.Success);
        Assert.True(await service.CancelTrainingJobAsync(local.JobId!));
        Assert.Equal("cancelled", (await service.GetTrainingJobStatusAsync(local.JobId!)).Status);

        provider.FineTuningJob = new FineTuningJob("remote-1", "base", "running", DateTime.UtcNow, null);
        var remote = await service.StartTrainingJobAsync(new TrainingJobRequest("base", "https://data.example/train.jsonl"));
        Assert.False(await service.CancelTrainingJobAsync(remote.JobId!));
        Assert.Equal(2, (await service.ListTrainingJobsAsync()).Count());
    }

    [Fact]
    public async Task ValidationAndDocuments_ReturnActionableTruthfulErrors()
    {
        var service = CreateService(new FakeKoreAIService());

        var invalidCallback = await service.StartStreamingInferenceAsync(new StreamingInferenceRequest(
            "chat", new Dictionary<string, object> { ["x"] = 1 }, "file:///tmp/result"));
        var loopbackCallback = await service.StartStreamingInferenceAsync(new StreamingInferenceRequest(
            "chat", new Dictionary<string, object> { ["x"] = 1 }, "http://127.0.0.1/result"));
        var privateCallback = await service.StartStreamingInferenceAsync(new StreamingInferenceRequest(
            "chat", new Dictionary<string, object> { ["x"] = 1 }, "https://10.2.3.4/result"));
        var metadataCallback = await service.StartStreamingInferenceAsync(new StreamingInferenceRequest(
            "chat", new Dictionary<string, object> { ["x"] = 1 }, "http://169.254.169.254/metadata"));
        var json = await service.AnalyzeDocumentAsync(new DocumentAnalysisRequest(
            "chat", Encoding.UTF8.GetBytes("{\"name\":\"KoreNet\"}"), "application/json"));
        var image = new byte[] { 0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A };
        var classification = await service.ClassifyDocumentAsync(new DocumentClassificationRequest("chat", image));
        var ocr = await service.ExtractTextFromImageAsync(new OCRRequest(image));

        Assert.False(invalidCallback.Success);
        Assert.Contains("http or https", invalidCallback.ErrorMessage!);
        Assert.False(loopbackCallback.Success);
        Assert.Contains("private", loopbackCallback.ErrorMessage!);
        Assert.False(privateCallback.Success);
        Assert.Contains("private", privateCallback.ErrorMessage!);
        Assert.False(metadataCallback.Success);
        Assert.Contains("link-local", metadataCallback.ErrorMessage!);
        Assert.True(json.Success);
        Assert.Equal("json", json.ExtractedData!["documentType"]);
        Assert.Equal("png", classification.DocumentType);
        Assert.False(ocr.Success);
        Assert.Contains("IKoreAIService exposes no image-to-text", ocr.ErrorMessage!);
        Assert.Null(ocr.ExtractedText);
    }

    [Fact]
    public void ServiceSourceContainsNoFixedNotImplementedLiteral()
    {
        var repositoryRoot = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", ".."));
        var servicePath = Path.Combine(repositoryRoot, "KoreAI.Integration.Module", "Services", "KoreAI.IntegrationService.cs");
        Assert.DoesNotContain("Not implemented", File.ReadAllText(servicePath), StringComparison.Ordinal);
    }

    private static ServiceUnderTest CreateService(FakeKoreAIService provider)
        => new(
            NullLogger<ServiceUnderTest>.Instance,
            new FakeAuditTrail(),
            new FakeStructuredLogger(),
            provider,
            new FakeHttpClientFactory(),
            new KoreAIIntegrationState());

    private sealed class FakeKoreAIService : IKoreAIService
    {
        public bool ConfigureResult { get; set; } = true;
        public FineTuningJob FineTuningJob { get; set; } = new("studio-default", "base", "queued", DateTime.UtcNow, null);

        public Task<ChatCompletionResult> GetChatCompletionAsync(ChatCompletionRequest request)
            => Task.FromResult(new ChatCompletionResult("req-1", request.Model, new ChatMessage("assistant", "provider-answer"), 2, 3, 5, DateTime.UtcNow));

        public Task<EmbeddingResult> GetEmbeddingsAsync(EmbeddingRequest request)
        {
            var vectors = request.Texts.Select((text, index) =>
                new EmbeddingVector(index, text is "other" or "y" ? new[] { 0d, 1d } : new[] { 1d, 0d }));
            return Task.FromResult(new EmbeddingResult(request.Model, vectors, request.Texts.Length, DateTime.UtcNow));
        }

        public Task<CompletionResult> GetCompletionAsync(CompletionRequest request)
            => Task.FromResult(new CompletionResult("completion-1", request.Model, "provider-completion", 3, 4, DateTime.UtcNow));

        public Task<ImageGenerationResult> GenerateImageAsync(ImageGenerationRequest request)
            => Task.FromResult(new ImageGenerationResult(Array.Empty<GeneratedImage>(), DateTime.UtcNow));

        public Task<TranscriptionResult> TranscribeAudioAsync(TranscriptionRequest request)
            => Task.FromResult(new TranscriptionResult("", "en", 0, null));

        public Task<TranslationResult> TranslateTextAsync(TranslationRequest request)
            => Task.FromResult(new TranslationResult(request.Text, request.SourceLanguage, request.TargetLanguage, 1));

        public Task<SummarizationResult> SummarizeTextAsync(SummarizationRequest request)
            => Task.FromResult(new SummarizationResult("summary", request.Text.Length, 7, 0.5));

        public Task<ClassificationResult> ClassifyTextAsync(ClassificationRequest request)
        {
            var category = request.Categories[0];
            return Task.FromResult(new ClassificationResult(category, 0.9,
                request.Categories.ToDictionary(item => item, item => item == category ? 0.9 : 0.1)));
        }

        public Task<IEnumerable<AIModel>> GetAvailableModelsAsync()
            => Task.FromResult<IEnumerable<AIModel>>(Array.Empty<AIModel>());

        public Task<ModelUsage> GetModelUsageAsync(string modelId, DateTime from, DateTime to)
            => Task.FromResult(new ModelUsage(modelId, from, to, 0, 0, 0));

        public Task<AIServiceHealth> GetServiceHealthAsync()
            => Task.FromResult(new AIServiceHealth("Healthy", 1, 1, 0, DateTime.UtcNow));

        public Task<bool> ConfigureModelAsync(string modelId, ModelConfiguration config)
            => Task.FromResult(ConfigureResult);

        public Task<FineTuningJob> StartFineTuningAsync(FineTuningRequest request)
            => Task.FromResult(FineTuningJob);

        public Task<FineTuningStatus> GetFineTuningStatusAsync(string jobId)
            => Task.FromResult(new FineTuningStatus(jobId, "running", 0.5, DateTime.UtcNow, null, null, null));
    }

    private sealed class FakeAuditTrail : IAuditTrail
    {
        public Task LogAsync(string action, object data) => Task.CompletedTask;
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }

    private sealed class FakeStructuredLogger : IStructuredLogger
    {
        public Task LogAsync(string message, object? data = null, LogLevel logLevel = LogLevel.Information) => Task.CompletedTask;
        public Task LogInformationAsync(string message, object? data = null) => Task.CompletedTask;
        public Task LogWarningAsync(string message, object? data = null) => Task.CompletedTask;
        public Task LogErrorAsync(string message, Exception? exception = null, object? data = null) => Task.CompletedTask;
        public Task LogDebugAsync(string message, object? data = null) => Task.CompletedTask;
        public Task LogCriticalAsync(string message, Exception? exception = null, object? data = null) => Task.CompletedTask;
    }

    private sealed class FakeHttpClientFactory : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => new(new SuccessHandler());
    }

    private sealed class SuccessHandler : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
            => Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK));
    }
}
