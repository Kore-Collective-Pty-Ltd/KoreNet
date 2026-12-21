using System.Collections.Concurrent;
using System.Globalization;
using System.Net;
using System.Text;
using System.Text.Json;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KoreAI.Integration.Module.Services;

public sealed class KoreAIIntegrationState
{
    internal ConcurrentDictionary<string, KoreAIIntegrationService.RegisteredModel> Models { get; } = new(StringComparer.OrdinalIgnoreCase);
    internal ConcurrentDictionary<string, KoreAIIntegrationService.TrainingState> TrainingJobs { get; } = new(StringComparer.OrdinalIgnoreCase);
    internal ConcurrentQueue<KoreAIIntegrationService.UsageEvent> UsageEvents { get; } = new();
}

public sealed partial class KoreAIIntegrationService
{
    private const string ServiceVersion = "7.7.7";
    private static readonly UTF8Encoding StrictUtf8 = new(false, true);

    private async Task<T> TrackAsync<T>(
        string modelId,
        string operation,
        Func<Task<(T Result, int Tokens)>> action,
        Func<T, bool> success,
        Func<Exception, T> failure)
    {
        var stopwatch = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            var (result, tokens) = await action();
            stopwatch.Stop();
            _usageEvents.Enqueue(new UsageEvent(DateTime.UtcNow, modelId, operation, success(result), tokens, stopwatch.ElapsedMilliseconds));
            if (result is InferenceResult inference)
                return (T)(object)(inference with { LatencyMs = stopwatch.ElapsedMilliseconds });
            return result;
        }
        catch (Exception ex)
        {
            stopwatch.Stop();
            _usageEvents.Enqueue(new UsageEvent(DateTime.UtcNow, modelId, operation, false, 0, stopwatch.ElapsedMilliseconds));
            await AuditFailureAsync(operation, ex, new { modelId });
            return failure(ex);
        }
    }

    private UsageEvent[] FilterUsage(DateTime from, DateTime to, string? modelId)
        => _usageEvents.Where(item => item.TimestampUtc >= from && item.TimestampUtc <= to &&
            (string.IsNullOrWhiteSpace(modelId) || string.Equals(item.ModelId, modelId, StringComparison.OrdinalIgnoreCase))).ToArray();

    private async Task AuditMutationAsync(string action, object data)
    {
        _logger.LogInformation("KoreAI state change {Action}: {@Data}", action, data);
        await SafeAuditAsync(action, data, LogLevel.Information);
    }

    private Task AuditReadOnlyAnalysisAsync(string action, string subjectId, object score)
        => _structuredLogger.LogInformationAsync(action, new
        {
            subjectId,
            score,
            mode = "read-only",
            actionTaken = "none",
            timestampUtc = DateTime.UtcNow
        });

    private Task AuditValidationFailureAsync(string action, string error, object? context = null)
        => AuditFailureAsync(action, new ArgumentException(error), context);

    private async Task AuditFailureAsync(string action, Exception exception, object? context = null)
    {
        _logger.LogError(exception, "KoreAI operation {Action} failed", action);
        await SafeAuditAsync($"KoreAI{action}Failed", new
        {
            error = exception.Message,
            exceptionType = exception.GetType().Name,
            context,
            timestampUtc = DateTime.UtcNow
        }, LogLevel.Error, exception);
    }

    private async Task SafeAuditAsync(string action, object data, LogLevel level, Exception? originalException = null)
    {
        try
        {
            await _auditTrail.LogAsync(action, data);
            await _structuredLogger.LogAsync(action, data, level);
        }
        catch (Exception auditException)
        {
            _logger.LogError(auditException,
                "Audit emission failed for KoreAI action {Action}; original error: {OriginalError}",
                action, originalException?.Message);
        }
    }

    private static string? ValidateModelConfiguration(DeployModelRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.ModelName)) return "ModelName is required.";
        if (string.IsNullOrWhiteSpace(request.Version)) return "Version is required.";
        if (request.Replicas is <= 0) return "Replicas must be greater than zero when supplied.";
        try
        {
            _ = ReadDouble(request.Config, "temperature", 0.2, 0, 2);
            _ = ReadInt(request.Config, "maxTokens", 4096, 1, 128_000);
            _ = ReadStrings(request.Config, "allowedUsers");
            _ = ReadBool(request.Config, "enabled", true);
            return null;
        }
        catch (ArgumentException ex)
        {
            return ex.Message;
        }
    }

    private static string InferModelType(Dictionary<string, object>? config)
        => config is not null && config.TryGetValue("type", out var type) && type is string text && !string.IsNullOrWhiteSpace(text)
            ? text.Trim()
            : "provider-configured";

    private static IEnumerable<string> CapabilitiesFor(string type)
        => type.ToLowerInvariant() switch
        {
            var value when value.Contains("embedding") => new[] { "embeddings", "similarity", "semantic-search" },
            var value when value.Contains("image") => new[] { "image-generation" },
            var value when value.Contains("transcription") || value.Contains("whisper") => new[] { "transcription" },
            _ => new[] { "inference", "generation", "completion", "summarization", "classification", "entity-extraction" }
        };

    private static double Cosine(float[] left, float[] right)
    {
        if (left.Length == 0 || left.Length != right.Length)
            throw new ArgumentException("Embedding vectors must have equal non-zero dimensions.");
        double dot = 0, leftMagnitude = 0, rightMagnitude = 0;
        for (var index = 0; index < left.Length; index++)
        {
            dot += left[index] * right[index];
            leftMagnitude += left[index] * left[index];
            rightMagnitude += right[index] * right[index];
        }
        return leftMagnitude == 0 || rightMagnitude == 0
            ? 0
            : Math.Clamp(dot / (Math.Sqrt(leftMagnitude) * Math.Sqrt(rightMagnitude)), -1, 1);
    }

    private static ExtractedEntity[] ParseEntities(string response, string sourceText)
    {
        using var document = JsonDocument.Parse(ExtractJson(response));
        var root = document.RootElement;
        if (root.ValueKind == JsonValueKind.Object && root.TryGetProperty("entities", out var entitiesProperty))
            root = entitiesProperty;
        if (root.ValueKind != JsonValueKind.Array)
            throw new JsonException("Expected an entity array or an object containing an entities array.");

        var result = new List<ExtractedEntity>();
        foreach (var item in root.EnumerateArray())
        {
            var text = item.GetProperty("text").GetString() ?? throw new JsonException("Entity text is required.");
            var type = item.GetProperty("type").GetString() ?? throw new JsonException("Entity type is required.");
            var start = item.GetProperty("startIndex").GetInt32();
            var end = item.GetProperty("endIndex").GetInt32();
            var confidence = item.GetProperty("confidence").GetDouble();
            if (start < 0 || end <= start || end > sourceText.Length ||
                !string.Equals(sourceText[start..end], text, StringComparison.Ordinal))
                throw new JsonException($"Entity '{text}' contains invalid source indexes.");
            if (confidence is < 0 or > 1) throw new JsonException("Entity confidence must be between zero and one.");
            result.Add(new ExtractedEntity(text, type, start, end, confidence));
        }
        return result.ToArray();
    }

    private static string ExtractJson(string value)
    {
        if (string.IsNullOrWhiteSpace(value)) throw new JsonException("Provider returned an empty response.");
        var trimmed = value.Trim();
        if (trimmed.StartsWith("```", StringComparison.Ordinal))
        {
            var firstLineEnd = trimmed.IndexOf('\n');
            var closingFence = trimmed.LastIndexOf("```", StringComparison.Ordinal);
            if (firstLineEnd < 0 || closingFence <= firstLineEnd)
                throw new JsonException("Provider returned an unterminated JSON fence.");
            trimmed = trimmed[(firstLineEnd + 1)..closingFence].Trim();
        }
        var arrayStart = trimmed.IndexOf('[');
        var objectStart = trimmed.IndexOf('{');
        var start = arrayStart < 0 ? objectStart : objectStart < 0 ? arrayStart : Math.Min(arrayStart, objectStart);
        var end = Math.Max(trimmed.LastIndexOf(']'), trimmed.LastIndexOf('}'));
        if (start < 0 || end < start) throw new JsonException("Provider response did not contain JSON.");
        return trimmed[start..(end + 1)];
    }

    private static string DetectDocumentType(byte[] data)
    {
        if (StartsWith(data, "%PDF-"u8)) return "pdf";
        if (data.Length >= 8 && data.AsSpan(0, 8).SequenceEqual(new byte[] { 0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A })) return "png";
        if (data.Length >= 3 && data[0] == 0xFF && data[1] == 0xD8 && data[2] == 0xFF) return "jpeg";
        if (StartsWith(data, "GIF87a"u8) || StartsWith(data, "GIF89a"u8)) return "gif";
        if (StartsWith(data, "BM"u8)) return "bmp";
        if (data.Length >= 4 && ((data[0] == 0x49 && data[1] == 0x49 && data[2] == 0x2A && data[3] == 0) ||
            (data[0] == 0x4D && data[1] == 0x4D && data[2] == 0 && data[3] == 0x2A))) return "tiff";
        if (data.Length >= 4 && data[0] == 0x50 && data[1] == 0x4B && data[2] is 0x03 or 0x05 or 0x07 && data[3] is 0x04 or 0x06 or 0x08) return "zip";
        try
        {
            var text = StrictUtf8.GetString(data).TrimStart('\uFEFF', ' ', '\t', '\r', '\n');
            if (text.StartsWith('{') || text.StartsWith('['))
            {
                using var _ = JsonDocument.Parse(text);
                return "json";
            }
            if (text.StartsWith('<')) return "xml";
            var firstLine = text.Split(new[] { "\r\n", "\n" }, 2, StringSplitOptions.None)[0];
            if (firstLine.Contains(',') && text.Contains('\n')) return "csv";
            return "text";
        }
        catch (DecoderFallbackException) { return "binary"; }
        catch (JsonException) { return "text"; }
    }

    private static Dictionary<string, object> ParseTextDocument(string type, string text)
    {
        var result = new Dictionary<string, object> { ["text"] = text };
        switch (type)
        {
            case "json":
                using (var json = JsonDocument.Parse(text)) result["json"] = json.RootElement.Clone();
                break;
            case "xml":
                var xml = System.Xml.Linq.XDocument.Parse(text);
                result["rootElement"] = xml.Root?.Name.LocalName ?? string.Empty;
                break;
            case "csv":
                var lines = text.Split(new[] { "\r\n", "\n" }, StringSplitOptions.RemoveEmptyEntries);
                result["headers"] = lines.Length == 0 ? Array.Empty<string>() : lines[0].Split(',').Select(value => value.Trim()).ToArray();
                result["rowCount"] = Math.Max(0, lines.Length - 1);
                break;
        }
        return result;
    }

    private static bool IsSupportedTextType(string type) => type is "text" or "json" or "xml" or "csv";

    private static string? NormalizeDocumentType(string type)
    {
        if (string.IsNullOrWhiteSpace(type) || type.Equals("auto", StringComparison.OrdinalIgnoreCase)) return null;
        return type.Trim().ToLowerInvariant() switch
        {
            "txt" or "text/plain" => "text",
            "application/json" => "json",
            "application/xml" or "text/xml" => "xml",
            "text/csv" => "csv",
            "image/jpg" or "image/jpeg" or "jpg" => "jpeg",
            "image/png" => "png",
            "application/pdf" => "pdf",
            var value => value
        };
    }

    private static bool StartsWith(byte[] data, ReadOnlySpan<byte> signature)
        => data.Length >= signature.Length && data.AsSpan(0, signature.Length).SequenceEqual(signature);

    private static bool TryValidateCallback(string? value, out Uri? uri, out string? error)
    {
        if (!Uri.TryCreate(value, UriKind.Absolute, out uri) || uri.Scheme is not ("http" or "https") || string.IsNullOrWhiteSpace(uri.Host))
        {
            uri = null;
            error = "CallbackUrl must be an absolute http or https URI with a host.";
            return false;
        }
        if (!string.IsNullOrEmpty(uri.UserInfo))
        {
            error = "CallbackUrl must not contain embedded credentials.";
            return false;
        }
        if (IsBlockedCallbackHost(uri.Host))
        {
            error = "CallbackUrl must not target loopback, link-local, private, or internal network addresses.";
            return false;
        }
        error = null;
        return true;
    }

    private static bool IsBlockedCallbackHost(string host)
    {
        if (host.Equals("localhost", StringComparison.OrdinalIgnoreCase) ||
            host.EndsWith(".localhost", StringComparison.OrdinalIgnoreCase) ||
            host.EndsWith(".local", StringComparison.OrdinalIgnoreCase) ||
            host.EndsWith(".internal", StringComparison.OrdinalIgnoreCase))
            return true;

        return IPAddress.TryParse(host, out var address) && IsBlockedCallbackAddress(address);
    }

    private static bool IsBlockedCallbackAddress(IPAddress address)
    {
        if (IPAddress.IsLoopback(address) || address.Equals(IPAddress.Any) ||
            address.Equals(IPAddress.IPv6Any) || address.Equals(IPAddress.IPv6None))
            return true;

        if (address.IsIPv4MappedToIPv6) address = address.MapToIPv4();
        var bytes = address.GetAddressBytes();
        if (address.AddressFamily == System.Net.Sockets.AddressFamily.InterNetwork)
        {
            return bytes[0] is 0 or 10 or 127 ||
                bytes[0] == 169 && bytes[1] == 254 ||
                bytes[0] == 172 && bytes[1] is >= 16 and <= 31 ||
                bytes[0] == 192 && bytes[1] == 168 ||
                bytes[0] >= 224;
        }

        return address.IsIPv6LinkLocal || address.IsIPv6SiteLocal ||
            bytes[0] is 0xFC or 0xFD || bytes[0] == 0xFF;
    }

    private static decimal ScoreBooleanFeature(Dictionary<string, object>? data, string key, decimal weight, ICollection<string> factors)
    {
        if (data is not null && ReadBool(data, key, false))
        {
            factors.Add(key);
            return weight;
        }
        return 0;
    }

    private static void AddRiskFactor(Dictionary<string, object> data, string key, decimal weight, string description,
        ICollection<RiskFactor> factors, ref decimal score)
    {
        if (!data.TryGetValue(key, out var value) || !TryBoolean(value, out var enabled) || !enabled) return;
        score += weight;
        factors.Add(new RiskFactor(key, (double)weight, description));
    }

    private static bool TryDecimal(IReadOnlyDictionary<string, object> data, string key, out decimal value)
    {
        value = 0;
        if (!data.TryGetValue(key, out var raw) || raw is null || raw is bool) return false;
        try
        {
            if (raw is JsonElement element)
                return element.ValueKind == JsonValueKind.Number && element.TryGetDecimal(out value);
            value = Convert.ToDecimal(raw, CultureInfo.InvariantCulture);
            return true;
        }
        catch (Exception ex) when (ex is FormatException or InvalidCastException or OverflowException) { return false; }
    }

    private static double ReadDouble(IReadOnlyDictionary<string, object>? data, string key, double fallback, double min, double max)
    {
        if (data is null || !data.TryGetValue(key, out var raw)) return fallback;
        if (!double.TryParse(Convert.ToString(raw, CultureInfo.InvariantCulture), NumberStyles.Float, CultureInfo.InvariantCulture, out var value) || value < min || value > max)
            throw new ArgumentException($"Config '{key}' must be a number from {min} through {max}.");
        return value;
    }

    private static int ReadInt(IReadOnlyDictionary<string, object>? data, string key, int fallback, int min, int max)
    {
        if (data is null || !data.TryGetValue(key, out var raw)) return fallback;
        if (!int.TryParse(Convert.ToString(raw, CultureInfo.InvariantCulture), NumberStyles.Integer, CultureInfo.InvariantCulture, out var value) || value < min || value > max)
            throw new ArgumentException($"Config '{key}' must be an integer from {min} through {max}.");
        return value;
    }

    private static string[] ReadStrings(IReadOnlyDictionary<string, object>? data, string key)
    {
        if (data is null || !data.TryGetValue(key, out var raw)) return Array.Empty<string>();
        return raw switch
        {
            string[] values => values.Where(value => !string.IsNullOrWhiteSpace(value)).ToArray(),
            IEnumerable<string> values => values.Where(value => !string.IsNullOrWhiteSpace(value)).ToArray(),
            JsonElement element when element.ValueKind == JsonValueKind.Array => element.EnumerateArray()
                .Select(value => value.GetString() ?? string.Empty).Where(value => value.Length > 0).ToArray(),
            _ => throw new ArgumentException($"Config '{key}' must be an array of strings.")
        };
    }

    private static bool ReadBool(IReadOnlyDictionary<string, object>? data, string key, bool fallback)
    {
        if (data is null || !data.TryGetValue(key, out var raw)) return fallback;
        if (TryBoolean(raw, out var value)) return value;
        throw new ArgumentException($"Field '{key}' must be a boolean.");
    }

    private static bool TryBoolean(object raw, out bool value)
    {
        if (raw is bool boolean) { value = boolean; return true; }
        if (raw is JsonElement element && element.ValueKind is JsonValueKind.True or JsonValueKind.False)
        { value = element.GetBoolean(); return true; }
        return bool.TryParse(Convert.ToString(raw, CultureInfo.InvariantCulture), out value);
    }

    private static double? ReadNullableDouble(IReadOnlyDictionary<string, object>? data, string key)
        => data is null || !data.ContainsKey(key) ? null : ReadDouble(data, key, 0, 0, 2);

    private static int? ReadNullableInt(IReadOnlyDictionary<string, object>? data, string key)
        => data is null || !data.ContainsKey(key) ? null : ReadInt(data, key, 1, 1, 128_000);

    private static bool IsQueued(string status)
        => status.Equals("queued", StringComparison.OrdinalIgnoreCase) ||
           status.Equals("pending_local_handoff", StringComparison.OrdinalIgnoreCase) ||
           status.Equals("pending_studio_action", StringComparison.OrdinalIgnoreCase);

    private static void RequireText(string value, string parameterName)
    {
        if (string.IsNullOrWhiteSpace(value))
            throw new ArgumentException($"{parameterName} is required.", parameterName);
    }

    internal sealed record RegisteredModel(
        string ModelId, string Name, string Type, string Version, string Status,
        DateTime ConfiguredAt, int Replicas)
    {
        public ModelInfo ToModelInfo() => new(ModelId, Name, Type, Version, Status, CapabilitiesFor(Type), ConfiguredAt);
    }

    internal sealed record TrainingState(
        string JobId, string BaseModelId, string Status, DateTime StartedAt,
        DateTime? CompletedAt, double Progress, Dictionary<string, double>? Metrics,
        bool LocalCancelable)
    {
        public TrainingJobStatus ToStatus() => new(JobId, Status, Progress, Metrics, StartedAt, CompletedAt);
    }

    internal sealed record UsageEvent(
        DateTime TimestampUtc, string ModelId, string Operation,
        bool Success, int Tokens, long LatencyMs);
}
