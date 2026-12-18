using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IWorldExpertFeaturesService
    {
        Task<WorldExpertResult> ExecuteWorldExpertAnalysisAsync(string analysisType, Dictionary<string, object> parameters);
        Task<WorldExpertResult> OptimizeGlobalInfrastructureAsync(string region);
        Task<WorldExpertResult> PerformQuantumAnalysisAsync(Dictionary<string, object> data);
        Task<WorldExpertResult> ExecuteAIModelOptimizationAsync(string modelType);
    }

    public class WorldExpertFeaturesService : IWorldExpertFeaturesService
    {
        private readonly ILogger<WorldExpertFeaturesService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private static readonly string FabricDataBaseUrl = Environment.GetEnvironmentVariable("FABRIC_DATA_URL") ?? "http://fabric-data.korenet.svc.cluster.local:5000";

        public WorldExpertFeaturesService(
            ILogger<WorldExpertFeaturesService> logger,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
        }

        private async Task<WorldExpertResult> PostToFabricDataAsync(string endpoint, object payload, string analysisType)
        {
            var client = _httpClientFactory.CreateClient("WorldExpert");
            var jsonPayload = JsonSerializer.Serialize(payload);
            var httpContent = new StringContent(jsonPayload, Encoding.UTF8, "application/json");
            var response = await client.PostAsync($"{FabricDataBaseUrl}{endpoint}", httpContent);
            response.EnsureSuccessStatusCode();

            var json = await response.Content.ReadAsStringAsync();
            var data = JsonSerializer.Deserialize<JsonElement>(json);

            return new WorldExpertResult
            {
                Success = data.TryGetProperty("success", out var s) && (s.ValueKind == JsonValueKind.True || s.ValueKind == JsonValueKind.False) && s.GetBoolean(),
                Message = data.TryGetProperty("message", out var m) ? (m.ValueKind == JsonValueKind.String ? m.GetString() ?? "" : m.ToString()) : "",
                AnalysisType = analysisType,
                Insights = data.TryGetProperty("insights", out var ins) ? DeserializeStringList(ins) : new List<string>(),
                Recommendations = data.TryGetProperty("recommendations", out var rec) ? DeserializeObjectDict(rec) : new Dictionary<string, object>(),
                Data = data.TryGetProperty("data", out var d) ? DeserializeObjectDict(d) : new Dictionary<string, object>(),
                Timestamp = DateTime.UtcNow
            };
        }

        public async Task<WorldExpertResult> ExecuteWorldExpertAnalysisAsync(string analysisType, Dictionary<string, object> parameters)
        {
            _logger.LogInformation("Executing world expert analysis: {AnalysisType}", analysisType);
            return await PostToFabricDataAsync(
                "/api/world-expert/analysis/execute",
                new { analysisType, parameters },
                analysisType);
        }

        public async Task<WorldExpertResult> OptimizeGlobalInfrastructureAsync(string region)
        {
            _logger.LogInformation("Optimizing global infrastructure for region: {Region}", region);
            return await PostToFabricDataAsync(
                "/api/world-expert/infrastructure/optimize",
                new { region },
                "InfrastructureOptimization");
        }

        public async Task<WorldExpertResult> PerformQuantumAnalysisAsync(Dictionary<string, object> analysisData)
        {
            _logger.LogInformation("Performing quantum analysis");
            return await PostToFabricDataAsync(
                "/api/world-expert/quantum/analyze",
                new { analysisData },
                "QuantumAnalysis");
        }

        public async Task<WorldExpertResult> ExecuteAIModelOptimizationAsync(string modelType)
        {
            _logger.LogInformation("Executing AI model optimization: {ModelType}", modelType);
            return await PostToFabricDataAsync(
                "/api/world-expert/ai/optimize",
                new { modelType },
                "AIModelOptimization");
        }

        private static List<string> DeserializeStringList(JsonElement element)
        {
            if (element.ValueKind != JsonValueKind.Array)
                return new List<string>();
            var list = new List<string>();
            foreach (var item in element.EnumerateArray())
            {
                if (item.ValueKind == JsonValueKind.String)
                    list.Add(item.GetString() ?? "");
                else
                    list.Add(item.ToString());
            }
            return list;
        }

        private static Dictionary<string, object> DeserializeObjectDict(JsonElement element)
        {
            if (element.ValueKind == JsonValueKind.Object)
            {
                var dict = new Dictionary<string, object>();
                foreach (var prop in element.EnumerateObject())
                    dict[prop.Name] = ConvertJsonElementToObject(prop.Value);
                return dict;
            }
            if (element.ValueKind == JsonValueKind.Array)
            {
                var dict = new Dictionary<string, object>();
                int idx = 0;
                foreach (var item in element.EnumerateArray())
                    dict[idx++.ToString()] = ConvertJsonElementToObject(item);
                return dict;
            }
            return new Dictionary<string, object>();
        }

        private static object ConvertJsonElementToObject(JsonElement element)
        {
            switch (element.ValueKind)
            {
                case JsonValueKind.Object:
                    var obj = new Dictionary<string, object>();
                    foreach (var p in element.EnumerateObject())
                        obj[p.Name] = ConvertJsonElementToObject(p.Value);
                    return obj;
                case JsonValueKind.Array:
                    var arr = new List<object>();
                    foreach (var i in element.EnumerateArray())
                        arr.Add(ConvertJsonElementToObject(i));
                    return arr;
                case JsonValueKind.String:
                    return element.GetString() ?? "";
                case JsonValueKind.Number:
                    if (element.TryGetInt64(out var l))
                        return l;
                    if (element.TryGetDouble(out var d))
                        return d;
                    return element.ToString();
                case JsonValueKind.True:
                case JsonValueKind.False:
                    return element.GetBoolean();
                case JsonValueKind.Null:
                case JsonValueKind.Undefined:
                    return "";
                default:
                    return element.ToString();
            }
        }
    }
}
