using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public class AIPersonasClient : BaseKoreNetClient, IAIPersonasClient
    {
        public AIPersonasClient(
            HttpClient httpClient,
            ILogger<AIPersonasClient> logger,
            IOptions<KoreNetOptions> options) : base(httpClient, logger, options)
        {
        }

        public async Task<AIPersonasDashboard> GetDashboardAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting AI Personas dashboard");
            var result = await GetAsync<AIPersonasDashboard>("/ai/dashboard", ct);
            return result ?? new AIPersonasDashboard { LastUpdated = DateTime.UtcNow };
        }

        public async Task<List<AIPersona>> GetPersonasAsync(CancellationToken ct = default)
        {
            Logger.LogInformation("Getting AI personas");
            var result = await GetAsync<List<AIPersona>>("/ai/personas", ct);
            return result ?? new List<AIPersona>();
        }

        public async Task<AIPersona> GetPersonaAsync(string personaId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting AI persona {PersonaId}", personaId);
            var result = await GetAsync<AIPersona>($"/ai/personas/{personaId}", ct);
            return result ?? new AIPersona { PersonaId = personaId, Status = "UNKNOWN" };
        }

        public async Task<AIPersonaResult> ActivatePersonaAsync(string personaId, CancellationToken ct = default)
        {
            Logger.LogInformation("Activating AI persona {PersonaId}", personaId);
            var result = await PostAsync<object, AIPersonaResult>($"/ai/personas/{personaId}/activate", new { }, ct);
            return result ?? new AIPersonaResult { Success = false, PersonaId = personaId, ErrorMessage = "Failed to activate persona" };
        }

        public async Task<AIPersonaResult> DeactivatePersonaAsync(string personaId, CancellationToken ct = default)
        {
            Logger.LogInformation("Deactivating AI persona {PersonaId}", personaId);
            var result = await PostAsync<object, AIPersonaResult>($"/ai/personas/{personaId}/deactivate", new { }, ct);
            return result ?? new AIPersonaResult { Success = false, PersonaId = personaId, ErrorMessage = "Failed to deactivate persona" };
        }

        public async Task<AIPersonaResult> UpdatePersonaConfigAsync(string personaId, PersonaConfigUpdate config, CancellationToken ct = default)
        {
            Logger.LogInformation("Updating AI persona config {PersonaId}", personaId);
            var result = await PutAsync<PersonaConfigUpdate, AIPersonaResult>($"/ai/personas/{personaId}/config", config, ct);
            return result ?? new AIPersonaResult { Success = false, PersonaId = personaId, ErrorMessage = "Failed to update config" };
        }

        public async Task<AIAnalysisResult> RequestAnalysisAsync(AIAnalysisRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Requesting AI analysis from {PersonaId}", request.PersonaId);
            var result = await PostAsync<AIAnalysisRequest, AIAnalysisResult>("/ai/analysis", request, ct);
            return result ?? new AIAnalysisResult { Status = "FAILED", ErrorMessage = "Failed to request analysis" };
        }

        public async Task<AIAnalysisResult> GetAnalysisResultAsync(string analysisId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting analysis result {AnalysisId}", analysisId);
            var result = await GetAsync<AIAnalysisResult>($"/ai/analysis/{analysisId}", ct);
            return result ?? new AIAnalysisResult { AnalysisId = analysisId, Status = "UNKNOWN" };
        }

        public async Task<List<AIAnalysisResult>> GetAnalysisHistoryAsync(AnalysisHistoryQuery query, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting analysis history");
            var queryParams = new List<string>();
            if (!string.IsNullOrEmpty(query.PersonaId)) queryParams.Add($"personaId={query.PersonaId}");
            if (!string.IsNullOrEmpty(query.AnalysisType)) queryParams.Add($"analysisType={query.AnalysisType}");
            if (!string.IsNullOrEmpty(query.TargetEntityId)) queryParams.Add($"targetEntityId={query.TargetEntityId}");
            if (!string.IsNullOrEmpty(query.Status)) queryParams.Add($"status={query.Status}");
            queryParams.Add($"pageSize={query.PageSize}");
            queryParams.Add($"pageNumber={query.PageNumber}");
            
            var queryString = queryParams.Count > 0 ? "?" + string.Join("&", queryParams) : "";
            var result = await GetAsync<List<AIAnalysisResult>>($"/ai/analysis{queryString}", ct);
            return result ?? new List<AIAnalysisResult>();
        }

        public async Task<FraudDetectionResult> RunFraudDetectionAsync(FraudDetectionRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Running fraud detection for transaction {TransactionId}", request.TransactionId);
            var result = await PostAsync<FraudDetectionRequest, FraudDetectionResult>("/ai/fraud-detection", request, ct);
            return result ?? new FraudDetectionResult { Success = false, TransactionId = request.TransactionId, ErrorMessage = "Fraud detection failed" };
        }

        public async Task<RiskAssessmentResult> RunRiskAssessmentAsync(RiskAssessmentRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Running risk assessment for entity {EntityId}", request.EntityId);
            var result = await PostAsync<RiskAssessmentRequest, RiskAssessmentResult>("/ai/risk-assessment", request, ct);
            return result ?? new RiskAssessmentResult { Success = false, EntityId = request.EntityId, ErrorMessage = "Risk assessment failed" };
        }

        public async Task<AnomalyDetectionResult> RunAnomalyDetectionAsync(AnomalyDetectionRequest request, CancellationToken ct = default)
        {
            Logger.LogInformation("Running anomaly detection for {DataSource}", request.DataSource);
            var result = await PostAsync<AnomalyDetectionRequest, AnomalyDetectionResult>("/ai/anomaly-detection", request, ct);
            return result ?? new AnomalyDetectionResult { Success = false, ErrorMessage = "Anomaly detection failed" };
        }

        public async Task<AIModelMetrics> GetModelMetricsAsync(string personaId, CancellationToken ct = default)
        {
            Logger.LogInformation("Getting model metrics for {PersonaId}", personaId);
            var result = await GetAsync<AIModelMetrics>($"/ai/personas/{personaId}/metrics", ct);
            return result ?? new AIModelMetrics { PersonaId = personaId };
        }
    }
}
