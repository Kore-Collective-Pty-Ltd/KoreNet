using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface ISentinelTracerService
    {
        Task TraceSignatureGeneration(string operationId, string module, string authorizedBy);
        Task TraceSignatureValidation(string operationId, string module, bool isValid);
        Task TraceCrossModuleOperation(string operationId, Dictionary<string, bool> moduleResults);
    }

    public class SentinelTracerService : ISentinelTracerService
    {
        private readonly ILogger<SentinelTracerService>  _logger;
        private readonly IHttpClientFactory              _httpClientFactory;
        private readonly string                          _sentinelEndpoint;
        private readonly bool                            _enableTracing;

        public SentinelTracerService(
            ILogger<SentinelTracerService> logger,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _logger            = logger            ?? throw new ArgumentNullException(nameof(logger));
            _httpClientFactory = httpClientFactory ?? throw new ArgumentNullException(nameof(httpClientFactory));

            // Failgate: Sentinel:TracerEndpoint must be configured
            var endpoint = configuration["Sentinel:TracerEndpoint"]
                           ?? Environment.GetEnvironmentVariable("SENTINEL_TRACER_ENDPOINT");
            if (string.IsNullOrWhiteSpace(endpoint))
            {
                _logger.LogError("[SENTINEL_TRACER_ENDPOINT_MISCONFIGURED] Sentinel:TracerEndpoint is not configured");
                throw new InvalidOperationException(
                    "[SENTINEL_TRACER_ENDPOINT_MISCONFIGURED] Sentinel:TracerEndpoint must be set");
            }

            _sentinelEndpoint = endpoint.TrimEnd('/');
            _enableTracing    = configuration.GetValue<bool>("Sentinel:EnableTracing", true);
        }

        public async Task TraceSignatureGeneration(string operationId, string module, string authorizedBy)
        {
            if (!_enableTracing) return;

            _logger.LogInformation("[Sentinel] Trace signature generation: {OperationId} in {Module} by {AuthorizedBy}",
                operationId, module, authorizedBy);

            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(10);

                var payload = new
                {
                    eventType    = "SIGNATURE_GENERATION",
                    operationId,
                    module,
                    authorizedBy,
                    sovereignLevel = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                    timestamp    = DateTime.UtcNow
                };

                var response = await client.PostAsJsonAsync(
                    $"{_sentinelEndpoint}/api/trace/signature-generation", payload);

                if (!response.IsSuccessStatusCode)
                    _logger.LogWarning("[Sentinel] Trace endpoint returned {Status} for op {OperationId}",
                        (int)response.StatusCode, operationId);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                // Tracer is non-blocking — log and continue sovereign execution
                _logger.LogWarning(ex, "[Sentinel] Trace delivery failed for operation {OperationId} — non-fatal", operationId);
            }
        }

        public async Task TraceSignatureValidation(string operationId, string module, bool isValid)
        {
            if (!_enableTracing) return;

            _logger.LogInformation("[Sentinel] Trace signature validation: {OperationId} in {Module} valid={IsValid}",
                operationId, module, isValid);

            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(10);

                var payload = new
                {
                    eventType    = "SIGNATURE_VALIDATION",
                    operationId,
                    module,
                    isValid,
                    sovereignLevel = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                    timestamp    = DateTime.UtcNow
                };

                var response = await client.PostAsJsonAsync(
                    $"{_sentinelEndpoint}/api/trace/signature-validation", payload);

                if (!response.IsSuccessStatusCode)
                    _logger.LogWarning("[Sentinel] Validation trace returned {Status} for op {OperationId}",
                        (int)response.StatusCode, operationId);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "[Sentinel] Validation trace delivery failed for {OperationId} — non-fatal", operationId);
            }
        }

        public async Task TraceCrossModuleOperation(string operationId, Dictionary<string, bool> moduleResults)
        {
            if (!_enableTracing) return;

            var succeeded = 0;
            var failed    = 0;
            foreach (var r in moduleResults)
            {
                if (r.Value) succeeded++; else failed++;
                _logger.LogInformation("[Sentinel] Pipeline module {Module}: {Status}",
                    r.Key, r.Value ? "SUCCESS" : "FAILED");
            }

            _logger.LogInformation("[Sentinel] Cross-module trace: {OperationId} modules={Count} succeeded={S} failed={F}",
                operationId, moduleResults.Count, succeeded, failed);

            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(10);

                var payload = new
                {
                    eventType      = "CROSS_MODULE_PIPELINE",
                    operationId,
                    moduleResults,
                    totalModules   = moduleResults.Count,
                    succeeded,
                    failed,
                    sovereignLevel = "OMEGA-CELESTIAL-SOVEREIGN-QUANTUM",
                    timestamp      = DateTime.UtcNow
                };

                var response = await client.PostAsJsonAsync(
                    $"{_sentinelEndpoint}/api/trace/cross-module", payload);

                if (!response.IsSuccessStatusCode)
                    _logger.LogWarning("[Sentinel] Cross-module trace returned {Status} for op {OperationId}",
                        (int)response.StatusCode, operationId);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "[Sentinel] Cross-module trace delivery failed for {OperationId} — non-fatal", operationId);
            }
        }
    }
}
