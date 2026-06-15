using System.Text.Json;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Helpers;

/// <summary>
/// Merges live Sentinel cluster inference into controller payloads instead of local heuristics.
/// </summary>
public static class SentinelOrchestratorResponseHelper
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true
    };

    public static IActionResult OkFromOperation(
        SentinelOperationResult opResult,
        object payload,
        bool requireLiveInference = true)
    {
        if (requireLiveInference)
        {
            if (!TryExtractSuccess(opResult.ServiceResult, out var liveSuccess))
            {
                return FailClosed(opResult, "SENTINEL_INFERENCE_UNAVAILABLE");
            }

            if (liveSuccess == false)
            {
                return FailClosed(opResult, ExtractString(opResult.ServiceResult, "error") ?? "SENTINEL_INFERENCE_REJECTED");
            }
        }

        var merged = MergePayload(payload, opResult.ServiceResult);
        return new OkObjectResult(merged);
    }

    public static IActionResult FailClosed(SentinelOperationResult opResult, string error)
    {
        return new ObjectResult(new
        {
            success = false,
            error,
            mode = "api_failclosed",
            koreOperationId = opResult.OperationId,
            sovereignPassport = opResult.Passport,
            serviceResult = opResult.ServiceResult,
            timestamp = DateTime.UtcNow
        })
        {
            StatusCode = StatusCodes.Status503ServiceUnavailable
        };
    }

    public static double Score(
        SentinelOperationResult opResult,
        params string[] keys)
    {
        foreach (var key in keys)
        {
            if (TryGetDouble(opResult.ServiceResult, key, out var value))
            {
                return value;
            }
        }

        return 0.0;
    }

    public static bool Flag(SentinelOperationResult opResult, params string[] keys)
    {
        foreach (var key in keys)
        {
            if (TryGetBool(opResult.ServiceResult, key, out var value))
            {
                return value;
            }
        }

        return false;
    }

    public static string? Text(SentinelOperationResult opResult, params string[] keys)
    {
        foreach (var key in keys)
        {
            var value = ExtractString(opResult.ServiceResult, key);
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value;
            }
        }

        return null;
    }

    private static object MergePayload(object payload, object? serviceResult)
    {
        if (serviceResult == null)
        {
            return payload;
        }

        var baseJson = JsonSerializer.SerializeToElement(payload, JsonOptions);
        var serviceJson = serviceResult is JsonElement element
            ? element
            : JsonSerializer.SerializeToElement(serviceResult, JsonOptions);

        if (serviceJson.ValueKind != JsonValueKind.Object)
        {
            return payload;
        }

        var merged = new Dictionary<string, object?>(StringComparer.OrdinalIgnoreCase);
        foreach (var property in baseJson.EnumerateObject())
        {
            merged[property.Name] = property.Value.Clone();
        }

        foreach (var property in serviceJson.EnumerateObject())
        {
            if (!merged.ContainsKey(property.Name))
            {
                merged[property.Name] = property.Value.Clone();
            }
        }

        merged["liveInference"] = true;
        return merged;
    }

    private static bool TryExtractSuccess(object? serviceResult, out bool success)
    {
        success = false;
        if (serviceResult == null)
        {
            return false;
        }

        if (serviceResult is JsonElement element)
        {
            if (element.ValueKind == JsonValueKind.Object)
            {
                if (element.TryGetProperty("success", out var successProp) && successProp.ValueKind == JsonValueKind.True)
                {
                    success = true;
                    return true;
                }

                if (element.TryGetProperty("success", out var falseProp) && falseProp.ValueKind == JsonValueKind.False)
                {
                    success = false;
                    return true;
                }

                // Cluster returned structured inference without explicit success flag.
                return element.EnumerateObject().Any();
            }

            return false;
        }

        if (TryGetBool(serviceResult, "success", out var boolSuccess))
        {
            success = boolSuccess;
            return true;
        }

        return true;
    }

    private static bool TryGetDouble(object? source, string key, out double value)
    {
        value = 0;
        if (source is JsonElement element && element.ValueKind == JsonValueKind.Object &&
            element.TryGetProperty(key, out var property) &&
            property.TryGetDouble(out value))
        {
            return true;
        }

        try
        {
            var json = source is JsonElement ? ((JsonElement)source).GetRawText() : JsonSerializer.Serialize(source);
            using var doc = JsonDocument.Parse(json);
            if (doc.RootElement.TryGetProperty(key, out var prop) && prop.TryGetDouble(out value))
            {
                return true;
            }
        }
        catch (JsonException)
        {
            return false;
        }

        return false;
    }

    private static bool TryGetBool(object? source, string key, out bool value)
    {
        value = false;
        if (source is JsonElement element && element.ValueKind == JsonValueKind.Object &&
            element.TryGetProperty(key, out var property) &&
            (property.ValueKind == JsonValueKind.True || property.ValueKind == JsonValueKind.False))
        {
            value = property.GetBoolean();
            return true;
        }

        try
        {
            var json = source is JsonElement ? ((JsonElement)source).GetRawText() : JsonSerializer.Serialize(source);
            using var doc = JsonDocument.Parse(json);
            if (doc.RootElement.TryGetProperty(key, out var prop) &&
                (prop.ValueKind == JsonValueKind.True || prop.ValueKind == JsonValueKind.False))
            {
                value = prop.GetBoolean();
                return true;
            }
        }
        catch (JsonException)
        {
            return false;
        }

        return false;
    }

    private static string? ExtractString(object? source, string key)
    {
        if (source is JsonElement element && element.ValueKind == JsonValueKind.Object &&
            element.TryGetProperty(key, out var property) &&
            property.ValueKind == JsonValueKind.String)
        {
            return property.GetString();
        }

        try
        {
            var json = source is JsonElement ? ((JsonElement)source).GetRawText() : JsonSerializer.Serialize(source);
            using var doc = JsonDocument.Parse(json);
            if (doc.RootElement.TryGetProperty(key, out var prop) && prop.ValueKind == JsonValueKind.String)
            {
                return prop.GetString();
            }
        }
        catch (JsonException)
        {
            return null;
        }

        return null;
    }
}
