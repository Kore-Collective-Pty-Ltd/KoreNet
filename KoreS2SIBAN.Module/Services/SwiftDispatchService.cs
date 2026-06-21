using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using KoreS2SIBAN.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreS2SIBAN.Module.Services;

public interface ISwiftDispatchService
{
    Task<SwiftDispatchResponse> DispatchToSwiftNetworkAsync(SwiftDispatchRequest request);
    Task<bool> RetryDispatchAsync(string uetr, string mt103Message, int attemptNumber);
    Task<bool> RouteToSecondaryCorrespondentAsync(string uetr, string mt103Message, string secondaryCorrespondent);
}

public class SwiftDispatchService : ISwiftDispatchService
{
    private readonly ILogger<SwiftDispatchService> _logger;
    private readonly IMessageBus _messageBus;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;

    public SwiftDispatchService(
        ILogger<SwiftDispatchService> logger,
        IMessageBus messageBus,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _messageBus = messageBus;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<SwiftDispatchResponse> DispatchToSwiftNetworkAsync(SwiftDispatchRequest request)
    {
        var response = new SwiftDispatchResponse
        {
            Uetr = request.Uetr,
            DispatchedAt = DateTime.UtcNow
        };

        try
        {
            await _structuredLogger.LogInformationAsync("SwiftDispatch.Start", new
            {
                Uetr = request.Uetr,
                Network = request.Network,
                MaxRetries = request.RetryAttempts
            });

            bool dispatched = false;
            int attempts = 0;

            for (int i = 0; i < request.RetryAttempts && !dispatched; i++)
            {
                attempts++;
                
                try
                {
                    dispatched = await SendToSwiftNetworkAsync(request.Mt103Message, request.Uetr);
                    
                    if (dispatched)
                    {
                        await _structuredLogger.LogInformationAsync("SwiftDispatch.Success", new
                        {
                            Uetr = request.Uetr,
                            Attempt = attempts
                        });
                        break;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "SWIFT dispatch attempt {Attempt} failed for UETR {Uetr}", attempts, request.Uetr);
                    
                    if (i < request.RetryAttempts - 1)
                    {
                        var backoffMs = (int)Math.Pow(2, i) * 1000;
                        await Task.Delay(backoffMs);
                    }
                }
            }

            if (!dispatched && !string.IsNullOrWhiteSpace(request.SecondaryCorrespondent))
            {
                _logger.LogInformation("Routing to secondary correspondent for UETR {Uetr}", request.Uetr);
                dispatched = await RouteToSecondaryCorrespondentAsync(request.Uetr, request.Mt103Message, request.SecondaryCorrespondent);
                response.UsedSecondaryCorrespondent = dispatched;
            }

            response.Success = dispatched;
            response.AttemptsUsed = attempts;
            response.NetworkStatus = dispatched ? "DISPATCHED" : "FAILED";
            response.Message = dispatched 
                ? "Message successfully dispatched to SWIFT network" 
                : "Failed to dispatch message after all retry attempts";

            await _auditTrail.LogAsync("SwiftDispatch.Completed", new
            {
                Uetr = request.Uetr,
                Success = dispatched,
                AttemptsUsed = attempts,
                UsedSecondaryCorrespondent = response.UsedSecondaryCorrespondent
            });

            await _messageBus.PublishAsync("swift.dispatch.completed", new
            {
                Uetr = request.Uetr,
                Success = dispatched,
                Timestamp = DateTime.UtcNow
            });

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error dispatching to SWIFT network: {Uetr}", request.Uetr);
            throw;
        }
    }

    public async Task<bool> RetryDispatchAsync(string uetr, string mt103Message, int attemptNumber)
    {
        try
        {
            await _structuredLogger.LogInformationAsync("SwiftDispatch.Retry", new
            {
                Uetr = uetr,
                AttemptNumber = attemptNumber
            });

            return await SendToSwiftNetworkAsync(mt103Message, uetr);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrying dispatch for UETR {Uetr}", uetr);
            return false;
        }
    }

    public async Task<bool> RouteToSecondaryCorrespondentAsync(string uetr, string mt103Message, string secondaryCorrespondent)
    {
        try
        {
            await _structuredLogger.LogInformationAsync("SwiftDispatch.SecondaryCorrespondent", new
            {
                Uetr = uetr,
                SecondaryCorrespondent = secondaryCorrespondent
            });

            await _auditTrail.LogAsync("SwiftDispatch.SecondaryRoute", new
            {
                Uetr = uetr,
                SecondaryCorrespondent = secondaryCorrespondent,
                Timestamp = DateTime.UtcNow
            });

            return await SendToSwiftNetworkAsync(mt103Message, uetr);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error routing to secondary correspondent for UETR {Uetr}", uetr);
            return false;
        }
    }

    private async Task<bool> SendToSwiftNetworkAsync(string mt103Message, string uetr)
    {
        // PRODUCTION: dispatch the MT103 to the configured SWIFTNet FIN gateway
        // (Alliance Access / SAA HTTP adapter). No simulated delivery in production.
        var gatewayEndpoint = Environment.GetEnvironmentVariable("SWIFT_FIN_GATEWAY_ENDPOINT")
            ?? throw new InvalidOperationException("SWIFT_FIN_GATEWAY_ENDPOINT must be configured for production SWIFT dispatch.");

        var client = _httpClientFactory.CreateClient("swift-fin-gateway");
        using var content = new System.Net.Http.StringContent(mt103Message, System.Text.Encoding.UTF8, "application/x-swift-mt");
        content.Headers.Add("X-SWIFT-UETR", uetr);

        var response = await client.PostAsync($"{gatewayEndpoint.TrimEnd('/')}/fin/mt103", content);
        _logger.LogInformation("SWIFT FIN gateway dispatch for UETR {Uetr}: HTTP {Status}", uetr, (int)response.StatusCode);
        return response.IsSuccessStatusCode;
    }
}
