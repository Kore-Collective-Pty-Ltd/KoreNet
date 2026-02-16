using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace FX.Module.Services;

public class FXService : IFXService
{
    private readonly ILogger<FXService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    private static string FxEndpoint =>
        Environment.GetEnvironmentVariable("FX_API_ENDPOINT")
        ?? "https://api.korenet.cloud/api/v1/fx";

    public FXService(ILogger<FXService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    private async Task<JsonElement> PostAsync(string path, object payload, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.PostAsJsonAsync($"{FxEndpoint}{path}", payload, ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    private async Task<JsonElement> GetAsync(string path, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient();
        var response = await client.GetAsync($"{FxEndpoint}{path}", ct);
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
    }

    public async Task<FXQuoteResult> GetQuoteAsync(FXQuoteRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting FX quote {From}/{To} amount {Amount}", request.FromCurrency, request.ToCurrency, request.Amount);
        var body = await PostAsync("/quotes", request, ct);
        return body.Deserialize<FXQuoteResult>() ?? new FXQuoteResult();
    }

    public async Task<FXQuoteResult> GetQuoteByIdAsync(string quoteId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/quotes/{quoteId}", ct);
        return body.Deserialize<FXQuoteResult>() ?? new FXQuoteResult();
    }

    public async Task<ExecuteConversionResult> ExecuteConversionAsync(string quoteId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing FX conversion for quote {QuoteId}", quoteId);
        var body = await PostAsync($"/conversions/execute", new { quoteId }, ct);
        return body.Deserialize<ExecuteConversionResult>() ?? new ExecuteConversionResult();
    }

    public async Task<FXOrderResult> CreateOrderAsync(FXOrderRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Creating FX order {Type} {From}/{To}", request.OrderType, request.FromCurrency, request.ToCurrency);
        var body = await PostAsync("/orders", request, ct);
        return body.Deserialize<FXOrderResult>() ?? new FXOrderResult();
    }

    public async Task<FXOrderResult> GetOrderAsync(string orderId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/orders/{orderId}", ct);
        return body.Deserialize<FXOrderResult>() ?? new FXOrderResult();
    }

    public async Task<FXOrderResult> CancelOrderAsync(string orderId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/orders/{orderId}/cancel", new { orderId }, ct);
        return body.Deserialize<FXOrderResult>() ?? new FXOrderResult();
    }

    public async Task<FXOrderListResult> ListOrdersAsync(FXOrderFilterRequest filter, CancellationToken ct = default)
    {
        var body = await PostAsync("/orders/list", filter, ct);
        return body.Deserialize<FXOrderListResult>() ?? new FXOrderListResult();
    }

    public async Task<FXRateResult> GetLiveRateAsync(string fromCurrency, string toCurrency, CancellationToken ct = default)
    {
        var fxApiKey = Environment.GetEnvironmentVariable("FX_API_KEY")
            ?? throw new InvalidOperationException("FX_API_KEY environment variable is not configured");
        _logger.LogInformation("Getting live rate {From}/{To}", fromCurrency, toCurrency);
        var body = await GetAsync($"/rates/live?from={fromCurrency}&to={toCurrency}&apiKey={fxApiKey}", ct);
        return body.Deserialize<FXRateResult>() ?? new FXRateResult();
    }

    public async Task<FXRateResult> GetHistoricalRateAsync(string fromCurrency, string toCurrency, DateTime date, CancellationToken ct = default)
    {
        var fxApiKey = Environment.GetEnvironmentVariable("FX_API_KEY")
            ?? throw new InvalidOperationException("FX_API_KEY environment variable is not configured");
        var body = await GetAsync($"/rates/historical?from={fromCurrency}&to={toCurrency}&date={date:yyyy-MM-dd}&apiKey={fxApiKey}", ct);
        return body.Deserialize<FXRateResult>() ?? new FXRateResult();
    }

    public async Task<FXRateListResult> GetRateHistoryAsync(string fromCurrency, string toCurrency, DateTime startDate, DateTime endDate, CancellationToken ct = default)
    {
        var body = await GetAsync($"/rates/history?from={fromCurrency}&to={toCurrency}&start={startDate:yyyy-MM-dd}&end={endDate:yyyy-MM-dd}", ct);
        return body.Deserialize<FXRateListResult>() ?? new FXRateListResult();
    }

    public async Task<FXHedgeResult> CreateHedgeAsync(FXHedgeRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Creating FX hedge {From}/{To} amount {Amount}", request.FromCurrency, request.ToCurrency, request.Amount);
        var body = await PostAsync("/hedges", request, ct);
        return body.Deserialize<FXHedgeResult>() ?? new FXHedgeResult();
    }

    public async Task<FXHedgeResult> GetHedgeAsync(string hedgeId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/hedges/{hedgeId}", ct);
        return body.Deserialize<FXHedgeResult>() ?? new FXHedgeResult();
    }

    public async Task<FXHedgeResult> SettleHedgeAsync(string hedgeId, CancellationToken ct = default)
    {
        var body = await PostAsync($"/hedges/{hedgeId}/settle", new { hedgeId }, ct);
        return body.Deserialize<FXHedgeResult>() ?? new FXHedgeResult();
    }

    public async Task<FXHedgeListResult> ListHedgesAsync(FXHedgeFilterRequest filter, CancellationToken ct = default)
    {
        var body = await PostAsync("/hedges/list", filter, ct);
        return body.Deserialize<FXHedgeListResult>() ?? new FXHedgeListResult();
    }

    public async Task<FXExposureResult> GetExposureAsync(string portfolioId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/exposure/{portfolioId}", ct);
        return body.Deserialize<FXExposureResult>() ?? new FXExposureResult();
    }

    public async Task<FXSettlementResult> GetSettlementStatusAsync(string conversionId, CancellationToken ct = default)
    {
        var body = await GetAsync($"/settlements/{conversionId}", ct);
        return body.Deserialize<FXSettlementResult>() ?? new FXSettlementResult();
    }
}
