using System.Diagnostics;

namespace KoreNet.Shared.Core.HealthGate;

public sealed class HttpHealthGateDependency : IHealthGateDependency
{
    private readonly HttpClient _httpClient;
    public string DependencyName { get; }
    public string EndpointUrl { get; }

    public HttpHealthGateDependency(string dependencyName, string endpointUrl, HttpClient httpClient)
    {
        DependencyName = dependencyName;
        EndpointUrl = endpointUrl;
        _httpClient = httpClient;
    }

    public async Task<HealthGateCheckResult> CheckAsync(CancellationToken cancellationToken = default)
    {
        var sw = Stopwatch.StartNew();
        try
        {
            var response = await _httpClient.GetAsync($"{EndpointUrl}/health", cancellationToken);
            sw.Stop();
            return new HealthGateCheckResult
            {
                DependencyName = DependencyName,
                IsReachable = response.IsSuccessStatusCode,
                ErrorMessage = response.IsSuccessStatusCode ? null : $"HTTP {(int)response.StatusCode}",
                ResponseTime = sw.Elapsed
            };
        }
        catch (Exception ex)
        {
            sw.Stop();
            return new HealthGateCheckResult
            {
                DependencyName = DependencyName,
                IsReachable = false,
                ErrorMessage = ex.Message,
                ResponseTime = sw.Elapsed
            };
        }
    }
}
