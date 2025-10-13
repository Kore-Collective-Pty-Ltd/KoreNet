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
    public interface IMicrosoftFabricService
    {
        Task StorePersonaInteractionAsync(string personaName, string interactionType, object interactionData);
        Task StoreAIOrchestrationResultAsync(string orchestrationId, object resultData);
        Task<List<T>> QueryPersonaInteractionsAsync<T>(string personaName, DateTime from, DateTime to);
    }

    public class MicrosoftFabricService : IMicrosoftFabricService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<MicrosoftFabricService> _logger;
        private readonly string _workspaceId;
        private readonly string _lakehouseId;
        private readonly bool _isConfigured;

        public MicrosoftFabricService(
            HttpClient httpClient,
            IConfiguration configuration,
            ILogger<MicrosoftFabricService> logger)
        {
            _httpClient = httpClient;
            _logger = logger;
            _workspaceId = configuration["Azure:Fabric:WorkspaceId"] ?? "korenet-workspace";
            _lakehouseId = configuration["Azure:Fabric:LakehouseId"] ?? "korenet-lakehouse";
            
            var fabricEndpoint = configuration["Azure:Fabric:Endpoint"];
            _isConfigured = !string.IsNullOrEmpty(fabricEndpoint);

            if (_isConfigured)
            {
                _httpClient.BaseAddress = new Uri(fabricEndpoint);
                _logger.LogInformation("Microsoft Fabric service configured for workspace: {WorkspaceId}", _workspaceId);
            }
            else
            {
                _logger.LogWarning("Microsoft Fabric endpoint not configured, data storage will be skipped");
            }
        }

        public async Task StorePersonaInteractionAsync(string personaName, string interactionType, object interactionData)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("Fabric not configured, skipping persona interaction storage");
                return;
            }

            try
            {
                var payload = new
                {
                    WorkspaceId = _workspaceId,
                    LakehouseId = _lakehouseId,
                    TableName = "persona_interactions",
                    Data = new
                    {
                        PersonaName = personaName,
                        InteractionType = interactionType,
                        InteractionData = interactionData,
                        Timestamp = DateTime.UtcNow,
                        PartitionKey = personaName,
                        RowKey = Guid.NewGuid().ToString()
                    }
                };

                var response = await _httpClient.PostAsJsonAsync($"/workspaces/{_workspaceId}/lakehouses/{_lakehouseId}/tables", payload);
                response.EnsureSuccessStatusCode();

                _logger.LogInformation("Stored persona interaction in Fabric for {PersonaName}: {InteractionType}", 
                    personaName, interactionType);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error storing persona interaction in Fabric for {PersonaName}", personaName);
            }
        }

        public async Task StoreAIOrchestrationResultAsync(string orchestrationId, object resultData)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("Fabric not configured, skipping orchestration result storage");
                return;
            }

            try
            {
                var payload = new
                {
                    WorkspaceId = _workspaceId,
                    LakehouseId = _lakehouseId,
                    TableName = "ai_orchestration_results",
                    Data = new
                    {
                        OrchestrationId = orchestrationId,
                        ResultData = resultData,
                        Timestamp = DateTime.UtcNow,
                        PartitionKey = orchestrationId,
                        RowKey = Guid.NewGuid().ToString()
                    }
                };

                var response = await _httpClient.PostAsJsonAsync($"/workspaces/{_workspaceId}/lakehouses/{_lakehouseId}/tables", payload);
                response.EnsureSuccessStatusCode();

                _logger.LogInformation("Stored AI orchestration result in Fabric for {OrchestrationId}", orchestrationId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error storing orchestration result in Fabric for {OrchestrationId}", orchestrationId);
            }
        }

        public async Task<List<T>> QueryPersonaInteractionsAsync<T>(string personaName, DateTime from, DateTime to)
        {
            if (!_isConfigured)
            {
                _logger.LogWarning("Fabric not configured, returning empty results");
                return new List<T>();
            }

            try
            {
                var query = new
                {
                    WorkspaceId = _workspaceId,
                    LakehouseId = _lakehouseId,
                    TableName = "persona_interactions",
                    Filter = new
                    {
                        PersonaName = personaName,
                        TimestampFrom = from,
                        TimestampTo = to
                    }
                };

                var response = await _httpClient.PostAsJsonAsync($"/workspaces/{_workspaceId}/lakehouses/{_lakehouseId}/query", query);
                response.EnsureSuccessStatusCode();

                var result = await response.Content.ReadFromJsonAsync<List<T>>();
                _logger.LogInformation("Queried persona interactions from Fabric for {PersonaName}: {Count} results", 
                    personaName, result?.Count ?? 0);

                return result ?? new List<T>();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error querying persona interactions from Fabric for {PersonaName}", personaName);
                return new List<T>();
            }
        }
    }
}
