using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading.Tasks;

namespace Common.Fabric.Services.AI
{
    public interface IAzureMachineLearningService
    {
        Task<string> TrainPersonaModelAsync(string personaName, Dictionary<string, object> trainingConfig);
        Task<object> BatchInferenceAsync(string modelName, List<object> dataPoints);
        Task<Dictionary<string, double>> GetModelMetricsAsync(string modelName);
    }

    public class AzureMachineLearningService : IAzureMachineLearningService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<AzureMachineLearningService> _logger;
        private readonly string _workspaceName;
        private readonly bool _isConfigured;

        public AzureMachineLearningService(
            HttpClient httpClient,
            IConfiguration configuration,
            ILogger<AzureMachineLearningService> logger)
        {
            _httpClient = httpClient;
            _logger = logger;
            _workspaceName = configuration["Azure:MachineLearning:WorkspaceName"] ?? "korenet-ml-workspace";

            var mlEndpoint = configuration["Azure:MachineLearning:Endpoint"];
            var mlApiKey = configuration["Azure:MachineLearning:ApiKey"] ?? Environment.GetEnvironmentVariable("AZURE_ML_API_KEY");

            _isConfigured = !string.IsNullOrEmpty(mlApiKey) && !string.IsNullOrEmpty(mlEndpoint);

            if (_isConfigured)
            {
                _httpClient.BaseAddress = new Uri(mlEndpoint!);
                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {mlApiKey}");
                _logger.LogInformation("Azure ML service configured for workspace: {WorkspaceName}", _workspaceName);
            }
            else
            {
                _logger.LogWarning("Azure ML endpoint or API key not configured, ML services will use fallback");
            }
        }

        public async Task<string> TrainPersonaModelAsync(string personaName, Dictionary<string, object> trainingConfig)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("Azure ML not configured, returning mock training job ID");
                return $"mock-training-job-{personaName}-{Guid.NewGuid().ToString()[..8]}";
            }

            try
            {
                var payload = new
                {
                    workspace = _workspaceName,
                    experiment_name = $"persona-{personaName.ToLower()}-training",
                    compute_target = "gpu-cluster",
                    training_config = trainingConfig,
                    model_name = $"persona-{personaName.ToLower()}-model",
                    tags = new Dictionary<string, string>
                    {
                        ["persona"] = personaName,
                        ["training_type"] = "persona_specialization",
                        ["timestamp"] = DateTime.UtcNow.ToString("o")
                    }
                };

                var response = await _httpClient.PostAsJsonAsync($"/workspaces/{_workspaceName}/experiments/run", payload);
                response.EnsureSuccessStatusCode();

                var result = await response.Content.ReadFromJsonAsync<JsonDocument>();
                var jobId = result?.RootElement.GetProperty("job_id").GetString() ?? $"job-{Guid.NewGuid()}";

                _logger.LogInformation("Started training job {JobId} for persona {PersonaName}", jobId, personaName);
                return jobId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error starting training job for persona {PersonaName}", personaName);
                return $"error-{Guid.NewGuid()}";
            }
        }

        public async Task<object> BatchInferenceAsync(string modelName, List<object> dataPoints)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("Azure ML not configured, returning mock batch inference results");
                return new
                {
                    model = modelName,
                    data_points_processed = dataPoints.Count,
                    results = dataPoints.Select((dp, idx) => new
                    {
                        index = idx,
                        prediction = $"mock-prediction-{idx}",
                        confidence = 0.85 + (idx * 0.01)
                    }).ToList()
                };
            }

            try
            {
                var payload = new
                {
                    model_name = modelName,
                    data = dataPoints,
                    batch_size = 32,
                    timeout_seconds = 300
                };

                var response = await _httpClient.PostAsJsonAsync($"/workspaces/{_workspaceName}/models/{modelName}/batch-inference", payload);
                response.EnsureSuccessStatusCode();

                var result = await response.Content.ReadFromJsonAsync<object>();
                _logger.LogInformation("Completed batch inference for model {ModelName} with {DataPointCount} data points", 
                    modelName, dataPoints.Count);

                return result ?? new object();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during batch inference for model {ModelName}", modelName);
                return new
                {
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                };
            }
        }

        public async Task<Dictionary<string, double>> GetModelMetricsAsync(string modelName)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("Azure ML not configured, returning mock model metrics");
                return new Dictionary<string, double>
                {
                    ["accuracy"] = 0.95,
                    ["precision"] = 0.93,
                    ["recall"] = 0.94,
                    ["f1_score"] = 0.935,
                    ["auc_roc"] = 0.97
                };
            }

            try
            {
                var response = await _httpClient.GetAsync($"/workspaces/{_workspaceName}/models/{modelName}/metrics");
                response.EnsureSuccessStatusCode();

                var result = await response.Content.ReadFromJsonAsync<Dictionary<string, double>>();
                _logger.LogInformation("Retrieved metrics for model {ModelName}", modelName);

                return result ?? new Dictionary<string, double>();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving metrics for model {ModelName}", modelName);
                return new Dictionary<string, double>();
            }
        }
    }
}
