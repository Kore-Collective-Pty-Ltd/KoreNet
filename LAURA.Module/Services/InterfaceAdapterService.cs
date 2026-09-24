using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace LAURA.Module.Services;

public sealed class InterfaceAdapterService : IInterfaceAdapterService
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<InterfaceAdapterService> _logger;

    public InterfaceAdapterService(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<InterfaceAdapterService> logger)
    {
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<string> InvokeServiceAsync(
        string targetService,
        string endpoint,
        IDictionary<string, string> parameters,
        CancellationToken ct)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(targetService);
        ArgumentException.ThrowIfNullOrWhiteSpace(endpoint);

        var baseUrl = ResolveServiceBaseUrl(targetService);
        var path = endpoint.StartsWith('/') ? endpoint : $"/{endpoint}";
        var client = _httpClientFactory.CreateClient("LauraAdapter");
        client.BaseAddress ??= new Uri(baseUrl.TrimEnd('/') + "/");

        var method = ResolveHttpMethod(parameters);
        HttpResponseMessage response;

        if (method == HttpMethod.Get)
        {
            var query = parameters.Count > 0
                ? "?" + string.Join("&", parameters.Select(p =>
                    $"{Uri.EscapeDataString(p.Key)}={Uri.EscapeDataString(p.Value)}"))
                : string.Empty;
            response = await client.GetAsync($"{path.TrimStart('/')}{query}", ct);
        }
        else
        {
            var body = JsonSerializer.Serialize(parameters);
            using var content = new StringContent(body, Encoding.UTF8, "application/json");
            response = method == HttpMethod.Put
                ? await client.PutAsync(path.TrimStart('/'), content, ct)
                : await client.PostAsync(path.TrimStart('/'), content, ct);
        }

        var responseBody = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError(
                "laura.interface.invoke.failed targetService={Service} endpoint={Endpoint} status={Status} body={Body}",
                targetService, endpoint, (int)response.StatusCode, responseBody);
            throw new HttpRequestException(
                $"LAURA adapter call failed: {targetService}{path} HTTP {(int)response.StatusCode}: {responseBody}");
        }

        _logger.LogInformation(
            "laura.interface.invoke.ok targetService={Service} endpoint={Endpoint} status={Status}",
            targetService, endpoint, (int)response.StatusCode);

        return responseBody;
    }

    private string ResolveServiceBaseUrl(string targetService)
    {
        var configured = _configuration[$"Laura:ServiceEndpoints:{targetService}"]
            ?? _configuration[$"EcosystemServices:{targetService}:Url"];
        if (!string.IsNullOrWhiteSpace(configured))
            return configured;

        var envKey = $"LAURA_{targetService.ToUpperInvariant()}_URL";
        var fromEnv = Environment.GetEnvironmentVariable(envKey);
        if (!string.IsNullOrWhiteSpace(fromEnv))
            return fromEnv;

        var slug = targetService.ToLowerInvariant().Replace('.', '-');
        return $"http://{slug}.korenet.svc:80";
    }

    private static HttpMethod ResolveHttpMethod(IDictionary<string, string> parameters)
    {
        if (parameters.TryGetValue("_method", out var method) && !string.IsNullOrWhiteSpace(method))
        {
            return method.ToUpperInvariant() switch
            {
                "GET" => HttpMethod.Get,
                "PUT" => HttpMethod.Put,
                "PATCH" => HttpMethod.Patch,
                "DELETE" => HttpMethod.Delete,
                _ => HttpMethod.Post,
            };
        }

        return HttpMethod.Post;
    }
}
