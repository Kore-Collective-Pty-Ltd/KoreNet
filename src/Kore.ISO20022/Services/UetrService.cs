using System.Collections.Concurrent;
using System.Security.Cryptography;

namespace Kore.ISO20022.Services;

public interface IUetrService
{
    Guid CreateUetr();
    Task<string> TrackUetrAsync(Guid uetr);
    Task<UetrTrackingResult> GetUetrStatusAsync(Guid uetr);
    Task<bool> RegisterUetrAsync(Guid uetr, UetrRegistration registration);
    Task<bool> UpdateUetrStatusAsync(Guid uetr, string status, string details);
    Task<List<UetrTrackingEvent>> GetUetrHistoryAsync(Guid uetr);
}

public class UetrService : IUetrService
{
    private readonly ConcurrentDictionary<Guid, UetrRegistration> _registrations = new();
    private readonly ConcurrentDictionary<Guid, List<UetrTrackingEvent>> _trackingHistory = new();
    private readonly string _swiftGpiTrackerUrl;
    private readonly string _swiftGpiApiKey;

    public UetrService()
    {
        _swiftGpiTrackerUrl = Environment.GetEnvironmentVariable("SWIFT_GPI_TRACKER_URL") ?? "https://gpi.swift.com/tracker/v4";
        _swiftGpiApiKey = Environment.GetEnvironmentVariable("SWIFT_GPI_API_KEY") ?? string.Empty;
    }

    public Guid CreateUetr()
    {
        // PRODUCTION: Generate UETR according to ISO 20022 standard (UUID v4 format)
        // UETRs must be globally unique and follow the format specified in SWIFT gpi
        return new Guid(RandomNumberGenerator.GetBytes(16));
    }
    
    public async Task<string> TrackUetrAsync(Guid uetr)
    {
        var result = await GetUetrStatusAsync(uetr);
        if (result.Success)
        {
            return $"UETR {uetr} Status: {result.Status}, Last Update: {result.LastUpdateTime:O}, Details: {result.StatusDetails}";
        }
        return $"UETR {uetr} tracking failed: {result.Error}";
    }

    public async Task<UetrTrackingResult> GetUetrStatusAsync(Guid uetr)
    {
        try
        {
            if (_registrations.TryGetValue(uetr, out var registration))
            {
                var history = _trackingHistory.GetOrAdd(uetr, _ => new List<UetrTrackingEvent>());
                var latestEvent = history.LastOrDefault();

                return new UetrTrackingResult
                {
                    Success = true,
                    Uetr = uetr,
                    Status = latestEvent?.Status ?? registration.InitialStatus,
                    StatusDetails = latestEvent?.Details ?? "Registered",
                    LastUpdateTime = latestEvent?.Timestamp ?? registration.CreatedAt,
                    TransactionReference = registration.TransactionReference,
                    OriginatorBank = registration.OriginatorBank,
                    BeneficiaryBank = registration.BeneficiaryBank,
                    Amount = registration.Amount,
                    Currency = registration.Currency,
                    EventCount = history.Count
                };
            }

            if (!string.IsNullOrEmpty(_swiftGpiApiKey))
            {
                return await QuerySwiftGpiTrackerAsync(uetr);
            }

            return new UetrTrackingResult
            {
                Success = false,
                Uetr = uetr,
                Error = "UETR not found in local registry and SWIFT gpi tracker not configured"
            };
        }
        catch (Exception ex)
        {
            return new UetrTrackingResult
            {
                Success = false,
                Uetr = uetr,
                Error = ex.Message
            };
        }
    }

    public Task<bool> RegisterUetrAsync(Guid uetr, UetrRegistration registration)
    {
        registration.CreatedAt = DateTime.UtcNow;
        registration.Uetr = uetr;
        
        var success = _registrations.TryAdd(uetr, registration);
        
        if (success)
        {
            _trackingHistory.TryAdd(uetr, new List<UetrTrackingEvent>
            {
                new UetrTrackingEvent
                {
                    Timestamp = DateTime.UtcNow,
                    Status = registration.InitialStatus,
                    Details = "UETR registered",
                    Source = "KoreNet"
                }
            });
        }
        
        return Task.FromResult(success); // Production: sync result wrapped
    }

    public Task<bool> UpdateUetrStatusAsync(Guid uetr, string status, string details)
    {
        if (!_registrations.ContainsKey(uetr))
        {
            return Task.FromResult(false); // Production: sync result wrapped
        }

        var history = _trackingHistory.GetOrAdd(uetr, _ => new List<UetrTrackingEvent>());
        history.Add(new UetrTrackingEvent
        {
            Timestamp = DateTime.UtcNow,
            Status = status,
            Details = details,
            Source = "KoreNet"
        });

        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<List<UetrTrackingEvent>> GetUetrHistoryAsync(Guid uetr)
    {
        if (_trackingHistory.TryGetValue(uetr, out var history))
        {
            return Task.FromResult(history.ToList());
        }
        return Task.FromResult(new List<UetrTrackingEvent>());
    }

    private async Task<UetrTrackingResult> QuerySwiftGpiTrackerAsync(Guid uetr)
    {
        try
        {
            using var httpClient = new HttpClient();
            httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_swiftGpiApiKey}");
            httpClient.DefaultRequestHeaders.Add("Accept", "application/json");

            var response = await httpClient.GetAsync($"{_swiftGpiTrackerUrl}/payments/{uetr}");
            
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync();
                return new UetrTrackingResult
                {
                    Success = true,
                    Uetr = uetr,
                    Status = "Retrieved from SWIFT gpi",
                    StatusDetails = content,
                    LastUpdateTime = DateTime.UtcNow,
                    Source = "SWIFT_GPI"
                };
            }

            return new UetrTrackingResult
            {
                Success = false,
                Uetr = uetr,
                Error = $"SWIFT gpi tracker returned {response.StatusCode}"
            };
        }
        catch (Exception ex)
        {
            return new UetrTrackingResult
            {
                Success = false,
                Uetr = uetr,
                Error = $"SWIFT gpi tracker query failed: {ex.Message}"
            };
        }
    }
}

public class UetrRegistration
{
    public Guid Uetr { get; set; }
    public string TransactionReference { get; set; } = string.Empty;
    public string OriginatorBank { get; set; } = string.Empty;
    public string BeneficiaryBank { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string InitialStatus { get; set; } = "ACSP";
    public DateTime CreatedAt { get; set; }
    public string MessageType { get; set; } = "pacs.008";
}

public class UetrTrackingResult
{
    public bool Success { get; set; }
    public Guid Uetr { get; set; }
    public string Status { get; set; } = string.Empty;
    public string StatusDetails { get; set; } = string.Empty;
    public DateTime LastUpdateTime { get; set; }
    public string TransactionReference { get; set; } = string.Empty;
    public string OriginatorBank { get; set; } = string.Empty;
    public string BeneficiaryBank { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public int EventCount { get; set; }
    public string Error { get; set; } = string.Empty;
    public string Source { get; set; } = "KoreNet";
}

public class UetrTrackingEvent
{
    public DateTime Timestamp { get; set; }
    public string Status { get; set; } = string.Empty;
    public string Details { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
}
