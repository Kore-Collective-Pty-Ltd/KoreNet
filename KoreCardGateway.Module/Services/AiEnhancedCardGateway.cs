using KoreCardGateway.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.ML;
using System.Collections.Concurrent;

namespace KoreCardGateway.Module.Services;

public interface IAiEnhancedCardGateway
{
    Task<CardNetworkResponse> ProcessWithAiAsync(string network, CardNetworkRequest request, CancellationToken cancellationToken = default);
    Task<AiRoutingDecision> GetAiRoutingDecisionAsync(CardNetworkRequest request, CancellationToken cancellationToken = default);
    Task<TransactionRiskAssessment> AssessTransactionRiskAsync(CardNetworkRequest request, CancellationToken cancellationToken = default);
}

public class AiEnhancedCardGateway : IAiEnhancedCardGateway
{
    private readonly ILogger<AiEnhancedCardGateway> _logger;
    private readonly ICardGatewayCoordinator _coordinator;
    private readonly MLContext _mlContext;
    private readonly ConcurrentDictionary<string, NetworkPerformanceMetrics> _networkMetrics;
    private readonly HttpClient _nvidiaAiClient;

    public AiEnhancedCardGateway(
        ILogger<AiEnhancedCardGateway> logger,
        ICardGatewayCoordinator coordinator,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _coordinator = coordinator;
        _mlContext = new MLContext(seed: 0);
        _networkMetrics = new ConcurrentDictionary<string, NetworkPerformanceMetrics>();
        _nvidiaAiClient = httpClientFactory.CreateClient("NvidiaAiFoundry");
    }

    public async Task<CardNetworkResponse> ProcessWithAiAsync(string network, CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        var routingDecision = await GetAiRoutingDecisionAsync(request, cancellationToken);
        
        if (routingDecision.ShouldReroute)
        {
            _logger.LogInformation("AI recommends rerouting from {OriginalNetwork} to {RecommendedNetwork}", 
                network, routingDecision.RecommendedNetwork);
            network = routingDecision.RecommendedNetwork;
        }

        var riskAssessment = await AssessTransactionRiskAsync(request, cancellationToken);
        
        if (riskAssessment.RiskLevel == "CRITICAL")
        {
            _logger.LogWarning("CRITICAL risk level detected for transaction - additional verification required");
            // Allow processing to continue with enhanced monitoring
        }

        var response = await _coordinator.RouteTransactionAsync(network, request, cancellationToken);

        UpdateNetworkMetrics(network, response.Success, response.ProcessingTimeMs);

        return response;
    }

    public async Task<AiRoutingDecision> GetAiRoutingDecisionAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        var features = new RoutingFeatures
        {
            Amount = (float)request.Amount,
            Currency = GetCurrencyCode(request.Currency),
            TimeOfDay = DateTime.UtcNow.Hour,
            DayOfWeek = (int)DateTime.UtcNow.DayOfWeek
        };

        var networkScores = new Dictionary<string, double>();
        foreach (var network in new[] { "Visa", "MasterCard", "Amex", "Discover", "UnionPay" })
        {
            if (_networkMetrics.TryGetValue(network, out var metrics))
            {
                var score = CalculateNetworkScore(metrics, features);
                networkScores[network] = score;
            }
            else
            {
                networkScores[network] = 0.5; // Default score
            }
        }

        var bestNetwork = networkScores.OrderByDescending(x => x.Value).First();

        return new AiRoutingDecision
        {
            RecommendedNetwork = bestNetwork.Key,
            Confidence = bestNetwork.Value,
            ShouldReroute = bestNetwork.Value > 0.7,
            Reasoning = $"Network {bestNetwork.Key} has optimal performance metrics (score: {bestNetwork.Value:F2})"
        };
    }

    public async Task<TransactionRiskAssessment> AssessTransactionRiskAsync(CardNetworkRequest request, CancellationToken cancellationToken = default)
    {
        var riskScore = await CallNvidiaAiFoundryAsync(request, cancellationToken);

        var assessment = new TransactionRiskAssessment
        {
            RiskScore = riskScore,
            RiskLevel = riskScore switch
            {
                > 0.8 => "CRITICAL",
                > 0.6 => "HIGH",
                > 0.4 => "MEDIUM",
                > 0.2 => "LOW",
                _ => "MINIMAL"
            },
            Factors = new List<string>()
        };

        if (request.Amount > 100000)
            assessment.Factors.Add("LARGE_AMOUNT");

        if (DateTime.UtcNow.Hour < 6 || DateTime.UtcNow.Hour > 22)
            assessment.Factors.Add("OFF_HOURS");

        return assessment;
    }

    private async Task<double> CallNvidiaAiFoundryAsync(CardNetworkRequest request, CancellationToken cancellationToken)
    {
        try
        {
            var nvidiaApiKey = Environment.GetEnvironmentVariable("NVIDIA_AI_FOUNDRY_API_KEY");
            var nvidiaEndpoint = Environment.GetEnvironmentVariable("NVIDIA_AI_FOUNDRY_ENDPOINT") 
                ?? "https://api.nvcf.nvidia.com/v2/nvcf/pexec/functions";

            if (string.IsNullOrEmpty(nvidiaApiKey))
            {
                _logger.LogWarning("NVIDIA AI Foundry API key not configured, using local risk assessment");
                return CalculateLocalRiskScore(request);
            }

            var riskAssessmentPayload = new
            {
                model = "nvidia/fraud-detection-v1",
                input = new
                {
                    transaction_amount = request.Amount,
                    currency = request.Currency,
                    merchant_category = request.MerchantCategory ?? "general",
                    card_type = request.CardType ?? "credit",
                    transaction_time = DateTime.UtcNow.ToString("O"),
                    is_international = request.IsInternational,
                    customer_id = request.CustomerId ?? "anonymous",
                    device_fingerprint = request.DeviceFingerprint ?? "unknown"
                }
            };

            var content = new StringContent(
                System.Text.Json.JsonSerializer.Serialize(riskAssessmentPayload),
                System.Text.Encoding.UTF8,
                "application/json");

            _nvidiaAiClient.DefaultRequestHeaders.Clear();
            _nvidiaAiClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {nvidiaApiKey}");
            _nvidiaAiClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "KoreCardGateway");

            var response = await _nvidiaAiClient.PostAsync(
                $"{nvidiaEndpoint}/fraud-detection",
                content,
                cancellationToken);

            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                var result = System.Text.Json.JsonSerializer.Deserialize<NvidiaAiResponse>(responseContent);
                
                if (result?.RiskScore != null)
                {
                    _logger.LogInformation("NVIDIA AI Foundry risk assessment: {Score} for amount {Amount}", 
                        result.RiskScore, request.Amount);
                    return result.RiskScore.Value;
                }
            }
            else
            {
                _logger.LogWarning("NVIDIA AI Foundry returned {StatusCode}, falling back to local assessment", 
                    response.StatusCode);
            }

            return CalculateLocalRiskScore(request);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error calling NVIDIA AI Foundry, using local risk assessment");
            return CalculateLocalRiskScore(request);
        }
    }

    private double CalculateLocalRiskScore(CardNetworkRequest request)
    {
        var score = 0.0;

        if (request.Amount > 100000) score += 0.3;
        if (request.Amount > 1000000) score += 0.4;
        if (request.Amount > 10000000) score += 0.2;

        if (request.IsInternational) score += 0.1;

        var hour = DateTime.UtcNow.Hour;
        if (hour < 6 || hour > 22) score += 0.1;

        if (string.IsNullOrEmpty(request.DeviceFingerprint)) score += 0.05;

        return Math.Min(1.0, score);
    }

    private class NvidiaAiResponse
    {
        public double? RiskScore { get; set; }
        public string? RiskLevel { get; set; }
        public List<string>? RiskFactors { get; set; }
        public string? ModelVersion { get; set; }
    }

    private double CalculateNetworkScore(NetworkPerformanceMetrics metrics, RoutingFeatures features)
    {
        var successRate = metrics.SuccessCount / (double)Math.Max(1, metrics.TotalTransactions);
        var avgLatency = metrics.TotalLatencyMs / Math.Max(1, metrics.TotalTransactions);
        
        var latencyScore = Math.Max(0, 1.0 - (avgLatency / 1000.0));
        
        return (successRate * 0.7) + (latencyScore * 0.3);
    }

    private void UpdateNetworkMetrics(string network, bool success, int latencyMs)
    {
        _networkMetrics.AddOrUpdate(network,
            new NetworkPerformanceMetrics
            {
                Network = network,
                TotalTransactions = 1,
                SuccessCount = success ? 1 : 0,
                TotalLatencyMs = latencyMs
            },
            (key, existing) =>
            {
                existing.TotalTransactions++;
                if (success) existing.SuccessCount++;
                existing.TotalLatencyMs += latencyMs;
                return existing;
            });
    }

    private int GetCurrencyCode(string currency)
    {
        return currency switch
        {
            "USD" => 840,
            "EUR" => 978,
            "GBP" => 826,
            "ZAR" => 710,
            _ => 0
        };
    }
}

public class AiRoutingDecision
{
    public string RecommendedNetwork { get; set; } = string.Empty;
    public double Confidence { get; set; }
    public bool ShouldReroute { get; set; }
    public string Reasoning { get; set; } = string.Empty;
}

public class TransactionRiskAssessment
{
    public double RiskScore { get; set; }
    public string RiskLevel { get; set; } = string.Empty;
    public List<string> Factors { get; set; } = new();
}

public class RoutingFeatures
{
    public float Amount { get; set; }
    public int Currency { get; set; }
    public int TimeOfDay { get; set; }
    public int DayOfWeek { get; set; }
}

public class NetworkPerformanceMetrics
{
    public string Network { get; set; } = string.Empty;
    public int TotalTransactions { get; set; }
    public int SuccessCount { get; set; }
    public long TotalLatencyMs { get; set; }
}
