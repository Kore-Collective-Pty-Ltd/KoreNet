using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Polly;
using Polly.CircuitBreaker;
using Polly.Retry;

namespace KoreReconcile.Services.Connectors
{
    /// <summary>
    /// Generic HTTP-based bank connector that can be configured for different bank APIs.
    /// Supports REST JSON endpoints with configurable authentication, retries, and circuit breakers.
    /// </summary>
    public class GenericHttpBankConnector : IMessageAckProvider, INostroProvider, IGpiProvider, IInboundVisibilityProvider
    {
        private readonly HttpClient _httpClient;
        private readonly BankConnectorConfiguration _config;
        private readonly ILogger<GenericHttpBankConnector> _logger;
        private readonly AsyncRetryPolicy<HttpResponseMessage> _retryPolicy;
        private readonly AsyncCircuitBreakerPolicy<HttpResponseMessage> _circuitBreakerPolicy;
        private const int MaxResponseBytes = 1024 * 1024;
        private const int MaxBatchSize = 1000;

        public string ConnectorName => _config.ConnectorName;
        public string BankCode => _config.BankCode;
        public bool IsEnabled => _config.Enabled;

        public GenericHttpBankConnector(
            HttpClient httpClient,
            IOptions<BankConnectorConfiguration> config,
            ILogger<GenericHttpBankConnector> logger)
        {
            _httpClient = httpClient;
            _config = config.Value;
            _logger = logger;

            _retryPolicy = Policy<HttpResponseMessage>
                .Handle<HttpRequestException>()
                .OrResult(r => (int)r.StatusCode >= 500)
                .WaitAndRetryAsync(
                    Math.Clamp(_config.RetryCount, 0, 5),
                    retryAttempt => TimeSpan.FromMilliseconds(Math.Min(30000, Math.Clamp(_config.RetryDelayMs, 0, 30000) * Math.Pow(2, retryAttempt - 1))),
                    (outcome, timespan, retryCount, context) =>
                    {
                        outcome.Result?.Dispose();
                        LogOutcome(context.OperationKey, "RETRY");
                    });

            _circuitBreakerPolicy = Policy<HttpResponseMessage>
                .Handle<HttpRequestException>()
                .OrResult(r => (int)r.StatusCode >= 500)
                .CircuitBreakerAsync(
                    Math.Clamp(_config.CircuitBreakerThreshold, 1, 100),
                    TimeSpan.FromSeconds(Math.Clamp(_config.CircuitBreakerDurationSeconds, 1, 300)));
        }

        public async Task<bool> TestConnectionAsync(CancellationToken cancellationToken = default)
        {
            return await ObserveAsync("health", "GET", null, _ => true, _ => false, cancellationToken);
        }

        public async Task<MessageAckResult> GetAckStatusAsync(string uetr, CancellationToken cancellationToken = default)
        {
            var endpoint = _config.MessageAckEndpoint;
            return await ObserveAsync(endpoint?.Path, endpoint?.Method, new() { ["uetr"] = uetr },
                content => ParseMessageAckResponse(content, uetr, endpoint?.ResponseMapping),
                code => new MessageAckResult { Uetr = uetr, ErrorCode = code, ErrorMessage = "Bank observation unavailable." }, cancellationToken);
        }

        public async Task<IEnumerable<MessageAckResult>> GetAckStatusBatchAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default)
        {
            return await ReadBatchAsync(uetrs, GetAckStatusAsync, cancellationToken);
        }

        public async Task<NostroStatusResult> GetNostroStatusAsync(string uetr, decimal amount, string currency, CancellationToken cancellationToken = default)
        {
            var endpoint = _config.NostroEndpoint;
            return await ObserveAsync(endpoint?.Path, endpoint?.Method,
                new() { ["uetr"] = uetr, ["amount"] = amount.ToString(CultureInfo.InvariantCulture), ["currency"] = currency },
                content => ParseNostroResponse(content, uetr, endpoint?.ResponseMapping),
                code => new NostroStatusResult { Uetr = uetr, ErrorCode = code, ErrorMessage = "Bank observation unavailable." }, cancellationToken);
        }

        public async Task<NostroStatusResult> GetNostroStatusByReferenceAsync(string nostroRef, CancellationToken cancellationToken = default)
        {
            var endpoint = _config.NostroEndpoint;
            return await ObserveAsync(endpoint?.Path, endpoint?.Method, new() { ["nostroRef"] = nostroRef },
                content => ParseNostroResponse(content, string.Empty, endpoint?.ResponseMapping),
                code => new NostroStatusResult { ErrorCode = code, ErrorMessage = "Bank observation unavailable." }, cancellationToken);
        }

        public async Task<IEnumerable<NostroStatusResult>> GetNostroStatusBatchAsync(IEnumerable<NostroQuery> queries, CancellationToken cancellationToken = default)
        {
            return await ReadBatchAsync(queries, (query, token) => GetNostroStatusAsync(query.Uetr, query.Amount, query.Currency, token), cancellationToken);
        }

        public async Task<GpiStatusResult> GetGpiStatusAsync(string uetr, CancellationToken cancellationToken = default)
        {
            var endpoint = _config.GpiEndpoint;
            return await ObserveAsync(endpoint?.Path, endpoint?.Method, new() { ["uetr"] = uetr },
                content => ParseGpiResponse(content, uetr, endpoint?.ResponseMapping),
                code => new GpiStatusResult { Uetr = uetr, ErrorCode = code, ErrorMessage = "Bank observation unavailable." }, cancellationToken);
        }

        public async Task<IEnumerable<GpiStatusResult>> GetGpiStatusBatchAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default)
        {
            return await ReadBatchAsync(uetrs, GetGpiStatusAsync, cancellationToken);
        }

        public async Task<InboundVisibilityResult> GetInboundVisibilityAsync(string uetr, decimal amount, string currency, CancellationToken cancellationToken = default)
        {
            var endpoint = _config.InboundVisibilityEndpoint;
            return await ObserveAsync(endpoint?.Path, endpoint?.Method,
                new() { ["uetr"] = uetr, ["amount"] = amount.ToString(CultureInfo.InvariantCulture), ["currency"] = currency },
                content => ParseInboundVisibilityResponse(content, uetr, endpoint?.ResponseMapping),
                code => new InboundVisibilityResult { Uetr = uetr, ErrorCode = code, ErrorMessage = "Bank observation unavailable." }, cancellationToken);
        }

        public async Task<IEnumerable<InboundVisibilityResult>> GetInboundVisibilityBatchAsync(IEnumerable<InboundVisibilityQuery> queries, CancellationToken cancellationToken = default)
        {
            return await ReadBatchAsync(queries, (query, token) => GetInboundVisibilityAsync(query.Uetr, query.Amount, query.Currency, token), cancellationToken);
        }

        private async Task<T> ObserveAsync<T>(string? path, string? method, Dictionary<string, string>? values,
            Func<string, T> parse, Func<string, T> failure, CancellationToken cancellationToken)
        {
            var correlationId = Guid.NewGuid().ToString("D");
            try
            {
                cancellationToken.ThrowIfCancellationRequested();
                if (!_config.Enabled)
                {
                    LogOutcome(correlationId, "DISABLED");
                    return failure("DISABLED");
                }
                if (path == null)
                {
                    LogOutcome(correlationId, "NOT_CONFIGURED");
                    return failure("NOT_CONFIGURED");
                }
                var uri = BuildRequestUri(path, method, values);
                using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
                timeout.CancelAfter(TimeSpan.FromSeconds(Math.Clamp(_config.TimeoutSeconds, 1, 300)));
                using var response = await ExecuteRequestAsync(uri, correlationId, timeout.Token);
                timeout.Token.ThrowIfCancellationRequested();
                if (!response.IsSuccessStatusCode)
                {
                    var code = "HTTP_" + ((int)response.StatusCode).ToString(CultureInfo.InvariantCulture);
                    LogOutcome(correlationId, code);
                    return failure(code);
                }
                var content = await ReadBoundedResponseAsync(response, timeout.Token);
                var result = parse(content);
                timeout.Token.ThrowIfCancellationRequested();
                LogOutcome(correlationId, "OBSERVED");
                return result;
            }
            catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
            {
                LogOutcome(correlationId, "TIMEOUT");
                return failure("TIMEOUT");
            }
            catch (OperationCanceledException)
            {
                LogOutcome(correlationId, "CANCELLED");
                throw new OperationCanceledException("Bank observation cancelled.", cancellationToken);
            }
            catch (Exception exception)
            {
                var code = exception switch
                {
                    BrokenCircuitException => "CIRCUIT_OPEN",
                    JsonException => "INVALID_RESPONSE",
                    DecoderFallbackException => "INVALID_RESPONSE",
                    ResponseLimitException => "RESPONSE_TOO_LARGE",
                    ArgumentException => "INVALID_CONFIGURATION",
                    _ => "TRANSPORT_ERROR"
                };
                LogOutcome(correlationId, code);
                return failure(code);
            }
        }

        private Uri BuildRequestUri(string path, string? method, Dictionary<string, string>? values)
        {
            if (!string.Equals(method, "GET", StringComparison.OrdinalIgnoreCase) ||
                !Uri.TryCreate(_config.BaseUrl, UriKind.Absolute, out var baseUri) ||
                baseUri.Scheme != Uri.UriSchemeHttps || string.IsNullOrEmpty(baseUri.Host) ||
                _config.BaseUrl.Contains('\\') || _config.BaseUrl.Any(char.IsControl) ||
                !string.IsNullOrEmpty(baseUri.UserInfo) || !string.IsNullOrEmpty(baseUri.Fragment) ||
                !string.IsNullOrEmpty(baseUri.Query) || string.IsNullOrWhiteSpace(path) ||
                path.StartsWith("//", StringComparison.Ordinal) || path.Contains('\\') || path.Contains('#') ||
                path.Any(char.IsControl) || (!path.StartsWith('/') && Uri.TryCreate(path, UriKind.Absolute, out _)))
            {
                throw new ArgumentException("Invalid read-only endpoint configuration.");
            }
            if (values != null)
            {
                foreach (var value in values)
                {
                    if (string.IsNullOrWhiteSpace(value.Value) || value.Value == "." || value.Value == "..")
                        throw new ArgumentException("Invalid query value.");
                    path = path.Replace("{" + value.Key + "}", Uri.EscapeDataString(value.Value), StringComparison.Ordinal);
                }
            }
            if (path.Contains('{') || path.Contains('}'))
                throw new ArgumentException("Unresolved endpoint parameter.");

            var rootPath = baseUri.AbsolutePath.TrimEnd('/') + "/";
            var root = new Uri(baseUri.GetLeftPart(UriPartial.Authority) + rootPath);
            var uri = new Uri(root, path.TrimStart('/'));
            if (uri.Scheme != baseUri.Scheme || uri.Host != baseUri.Host || uri.Port != baseUri.Port ||
                !string.IsNullOrEmpty(uri.UserInfo) || !string.IsNullOrEmpty(uri.Fragment) ||
                !uri.AbsolutePath.StartsWith(rootPath, StringComparison.Ordinal))
                throw new ArgumentException("Endpoint is outside the configured base.");
            var decodedPath = Uri.UnescapeDataString(uri.AbsolutePath);
            if (decodedPath.Contains('\\') || decodedPath.Split('/').Any(segment => segment == "." || segment == ".."))
                throw new ArgumentException("Invalid endpoint path.");
            return uri;
        }

        private async Task<HttpResponseMessage> ExecuteRequestAsync(Uri uri, string correlationId, CancellationToken cancellationToken)
        {
            var combinedPolicy = Policy.WrapAsync(_retryPolicy, _circuitBreakerPolicy);
            return await combinedPolicy.ExecuteAsync(async (_, token) =>
            {
                using var request = new HttpRequestMessage(HttpMethod.Get, uri);
                if (_httpClient.DefaultRequestHeaders.Any(header => IsUnsafeHeader(header.Key)))
                    throw new ArgumentException("Request overrides are not permitted.");
                if (_config.CustomHeaders != null)
                {
                    foreach (var header in _config.CustomHeaders)
                    {
                        if (IsUnsafeHeader(header.Key) ||
                            !request.Headers.TryAddWithoutValidation(header.Key, header.Value) ||
                            header.Value.Any(char.IsControl))
                            throw new ArgumentException("Invalid request headers.");
                    }
                }
                var response = await _httpClient.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, token);
                if (response.RequestMessage?.RequestUri is Uri finalUri && finalUri != uri)
                {
                    response.Dispose();
                    throw new ArgumentException("Redirected responses are not permitted.");
                }
                return response;
            }, new Context(correlationId), cancellationToken);
        }

        private static bool IsUnsafeHeader(string name)
        {
            return name.Equals("Host", StringComparison.OrdinalIgnoreCase) ||
                name.Equals("X-HTTP-Method-Override", StringComparison.OrdinalIgnoreCase) ||
                name.Equals("X-HTTP-Method", StringComparison.OrdinalIgnoreCase) ||
                name.Equals("X-Method-Override", StringComparison.OrdinalIgnoreCase) ||
                name.Equals("Transfer-Encoding", StringComparison.OrdinalIgnoreCase);
        }

        private static async Task<string> ReadBoundedResponseAsync(HttpResponseMessage response, CancellationToken cancellationToken)
        {
            if (response.Content.Headers.ContentLength > MaxResponseBytes)
                throw new ResponseLimitException();
            using var stream = await response.Content.ReadAsStreamAsync(cancellationToken);
            using var buffer = new MemoryStream();
            var chunk = new byte[8192];
            while (true)
            {
                var read = await stream.ReadAsync(chunk.AsMemory(0, Math.Min(chunk.Length, MaxResponseBytes + 1 - (int)buffer.Length)), cancellationToken);
                if (read == 0) break;
                if (buffer.Length + read > MaxResponseBytes) throw new ResponseLimitException();
                buffer.Write(chunk, 0, read);
            }
            return new UTF8Encoding(false, true).GetString(buffer.GetBuffer(), 0, (int)buffer.Length).TrimStart('\uFEFF');
        }

        private async Task<IEnumerable<TResult>> ReadBatchAsync<TQuery, TResult>(IEnumerable<TQuery> queries,
            Func<TQuery, CancellationToken, Task<TResult>> read, CancellationToken cancellationToken)
        {
            var correlationId = Guid.NewGuid().ToString("D");
            try
            {
                cancellationToken.ThrowIfCancellationRequested();
                var batch = new List<TQuery>();
                foreach (var query in queries)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    if (batch.Count == MaxBatchSize || query is null)
                        throw new ArgumentException("Invalid observation batch.");
                    batch.Add(query);
                }
                cancellationToken.ThrowIfCancellationRequested();
                var results = new List<TResult>(batch.Count);
                foreach (var query in batch)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    results.Add(await read(query, cancellationToken));
                }
                return results;
            }
            catch (OperationCanceledException)
            {
                LogOutcome(correlationId, "CANCELLED");
                throw new OperationCanceledException("Bank observation cancelled.", cancellationToken);
            }
            catch (Exception)
            {
                LogOutcome(correlationId, "INVALID_BATCH");
                throw new ArgumentException("Invalid observation batch.");
            }
        }

        private void LogOutcome(string correlationId, string code)
        {
            _logger.Log(code == "OBSERVED" ? LogLevel.Information : LogLevel.Warning,
                "{source} {eventType} {correlationId} {causationId} {timestampUtc} {severity} {code}",
                nameof(GenericHttpBankConnector), "bank.observation", correlationId, correlationId, DateTime.UtcNow,
                code == "OBSERVED" ? "INFO" : "WARNING", code);
        }

        private sealed class ResponseLimitException : Exception
        {
        }

        private MessageAckResult ParseMessageAckResponse(string content, string uetr, Dictionary<string, string>? mapping)
        {
            var result = new MessageAckResult { Uetr = uetr };

            try
            {
                var json = ParseObject(content);

                result.AckReceived = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("ackReceived") ?? "ackReceived", required: true);
                result.AckTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("ackTimestamp") ?? "ackTimestamp");
                result.AckReference = GetJsonValue<string>(json, mapping?.GetValueOrDefault("ackReference") ?? "ackReference");
                result.AckType = GetJsonValue<string>(json, mapping?.GetValueOrDefault("ackType") ?? "ackType");
                result.AckStatus = GetJsonValue<string>(json, mapping?.GetValueOrDefault("ackStatus") ?? "status");
                result.ObservedUetr = GetJsonValue<string>(json, mapping?.GetValueOrDefault("observedUetr") ?? "uetr");
                result.ParsedFields = ExtractAllFields(json);
            }
            catch (Exception)
            {
                throw new JsonException("Invalid bank response.");
            }

            result.Success = true;
            result.RawPayload = content;
            return result;
        }

        private NostroStatusResult ParseNostroResponse(string content, string uetr, Dictionary<string, string>? mapping)
        {
            var result = new NostroStatusResult { Uetr = uetr };

            try
            {
                var json = ParseObject(content);

                result.DebitConfirmed = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("debitConfirmed") ?? "debitConfirmed", required: true);
                result.DebitTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("debitTimestamp") ?? "debitTimestamp");
                result.NostroReference = GetJsonValue<string>(json, mapping?.GetValueOrDefault("nostroReference") ?? "nostroReference");
                result.Mt900Reference = GetJsonValue<string>(json, mapping?.GetValueOrDefault("mt900Reference") ?? "mt900Reference");
                result.DebitAmount = GetJsonValue<decimal?>(json, mapping?.GetValueOrDefault("debitAmount") ?? "amount");
                result.DebitCurrency = GetJsonValue<string>(json, mapping?.GetValueOrDefault("debitCurrency") ?? "currency");
                result.NostroAccountNumber = GetJsonValue<string>(json, mapping?.GetValueOrDefault("nostroAccountNumber") ?? "accountNumber");
                result.ObservedUetr = GetJsonValue<string>(json, mapping?.GetValueOrDefault("observedUetr") ?? "uetr");

                if (!string.IsNullOrEmpty(result.ObservedUetr) && !string.IsNullOrEmpty(uetr))
                {
                    result.UetrMismatch = !result.ObservedUetr.Equals(uetr, StringComparison.OrdinalIgnoreCase);
                    result.UetrTruncated = result.ObservedUetr.Length == 35;
                }

                result.ParsedFields = ExtractAllFields(json);
            }
            catch (Exception)
            {
                throw new JsonException("Invalid bank response.");
            }

            result.Success = true;
            result.RawPayload = content;
            return result;
        }

        private GpiStatusResult ParseGpiResponse(string content, string uetr, Dictionary<string, string>? mapping)
        {
            var result = new GpiStatusResult { Uetr = uetr };

            try
            {
                var json = ParseObject(content);

                result.GpiStatus = GetJsonValue<string>(json, mapping?.GetValueOrDefault("gpiStatus") ?? "status", required: true);
                result.GpiStatusCode = GetJsonValue<string>(json, mapping?.GetValueOrDefault("gpiStatusCode") ?? "statusCode");
                result.LastUpdateTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("lastUpdateTimestamp") ?? "lastUpdate");
                result.ObservedUetr = GetJsonValue<string>(json, mapping?.GetValueOrDefault("observedUetr") ?? "uetr");
                result.CorrespondentBankCode = GetJsonValue<string>(json, mapping?.GetValueOrDefault("correspondentBankCode") ?? "correspondentBic");
                result.CorrespondentBankName = GetJsonValue<string>(json, mapping?.GetValueOrDefault("correspondentBankName") ?? "correspondentName");
                result.CorrespondentHold = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("correspondentHold") ?? "onHold", required: true);
                result.HoldReason = GetJsonValue<string>(json, mapping?.GetValueOrDefault("holdReason") ?? "holdReason");
                result.SettledAmount = GetJsonValue<decimal?>(json, mapping?.GetValueOrDefault("settledAmount") ?? "settledAmount");
                result.SettledCurrency = GetJsonValue<string>(json, mapping?.GetValueOrDefault("settledCurrency") ?? "settledCurrency");
                result.SettledTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("settledTimestamp") ?? "settledAt");

                if (!string.IsNullOrEmpty(result.ObservedUetr) && !string.IsNullOrEmpty(uetr))
                {
                    result.UetrMismatch = !result.ObservedUetr.Equals(uetr, StringComparison.OrdinalIgnoreCase);
                    result.UetrTruncated = result.ObservedUetr.Length == 35;
                }

                var legs = ParseGpiLegs(GetJsonValue<JsonArray>(json, mapping?.GetValueOrDefault("legs") ?? "legs", rejectNull: true));
                var paymentLegs = ParseGpiLegs(GetJsonValue<JsonArray>(json, mapping?.GetValueOrDefault("paymentLegs") ?? "paymentLegs", rejectNull: true));
                result.Legs = legs ?? paymentLegs;

                result.ParsedFields = ExtractAllFields(json);
            }
            catch (Exception)
            {
                throw new JsonException("Invalid bank response.");
            }

            result.Success = true;
            result.RawPayload = content;
            return result;
        }

        private InboundVisibilityResult ParseInboundVisibilityResponse(string content, string uetr, Dictionary<string, string>? mapping)
        {
            var result = new InboundVisibilityResult { Uetr = uetr };

            try
            {
                var json = ParseObject(content);

                result.InboundVisible = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("inboundVisible") ?? "visible", required: true);
                result.InboundTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("inboundTimestamp") ?? "visibleAt");
                result.InboundReference = GetJsonValue<string>(json, mapping?.GetValueOrDefault("inboundReference") ?? "inboundRef");
                result.CreditPosted = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("creditPosted") ?? "credited", required: true);
                result.CreditTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("creditTimestamp") ?? "creditedAt");
                result.CreditReference = GetJsonValue<string>(json, mapping?.GetValueOrDefault("creditReference") ?? "creditRef");
                result.CreditAmount = GetJsonValue<decimal?>(json, mapping?.GetValueOrDefault("creditAmount") ?? "amount");
                result.CreditCurrency = GetJsonValue<string>(json, mapping?.GetValueOrDefault("creditCurrency") ?? "currency");
                result.BeneficiaryAccountNumber = GetJsonValue<string>(json, mapping?.GetValueOrDefault("beneficiaryAccountNumber") ?? "accountNumber");
                result.BeneficiaryName = GetJsonValue<string>(json, mapping?.GetValueOrDefault("beneficiaryName") ?? "beneficiaryName");
                result.ObservedUetr = GetJsonValue<string>(json, mapping?.GetValueOrDefault("observedUetr") ?? "uetr");

                if (!string.IsNullOrEmpty(result.ObservedUetr) && !string.IsNullOrEmpty(uetr))
                {
                    result.UetrMismatch = !result.ObservedUetr.Equals(uetr, StringComparison.OrdinalIgnoreCase);
                    result.UetrTruncated = result.ObservedUetr.Length == 35;
                }

                result.ParsedFields = ExtractAllFields(json);
            }
            catch (Exception)
            {
                throw new JsonException("Invalid bank response.");
            }

            result.Success = true;
            result.RawPayload = content;
            return result;
        }

        private static JsonObject ParseObject(string content)
        {
            return JsonNode.Parse(content, documentOptions: new JsonDocumentOptions { MaxDepth = 64 }) as JsonObject
                ?? throw new JsonException("Expected a bank response object.");
        }

        private static List<GpiLegStatus>? ParseGpiLegs(JsonArray? legs)
        {
            if (legs == null) return null;
            var results = new List<GpiLegStatus>();
            foreach (var leg in legs)
            {
                if (leg is not JsonObject) throw new JsonException("Invalid bank response.");
                results.Add(new GpiLegStatus
                {
                    LegNumber = results.Count + 1,
                    BankCode = GetJsonValue<string>(leg, "bankCode") ?? GetJsonValue<string>(leg, "bic"),
                    BankName = GetJsonValue<string>(leg, "bankName"),
                    Status = GetJsonValue<string>(leg, "status"),
                    Timestamp = GetJsonValue<DateTime?>(leg, "timestamp"),
                    Amount = GetJsonValue<decimal?>(leg, "amount"),
                    Currency = GetJsonValue<string>(leg, "currency"),
                    Reference = GetJsonValue<string>(leg, "reference")
                });
            }
            return results;
        }

        private static T? GetJsonValue<T>(JsonNode node, string path, bool required = false, bool rejectNull = false)
        {
            if (string.IsNullOrWhiteSpace(path)) throw new JsonException("Invalid response mapping.");
            var parts = path.Split('.');
            JsonNode? current = node;
            foreach (var part in parts)
            {
                if (string.IsNullOrWhiteSpace(part) || current is not JsonObject obj)
                    throw new JsonException("Invalid mapped field.");
                if (!obj.TryGetPropertyValue(part, out current) || current == null)
                {
                    if (required || (current == null && obj.ContainsKey(part) && (rejectNull || typeof(T) == typeof(bool))))
                        throw new JsonException("Missing required field.");
                    return default;
                }
            }

            var type = Nullable.GetUnderlyingType(typeof(T)) ?? typeof(T);
            using var document = JsonDocument.Parse(current!.ToJsonString());
            var value = document.RootElement;
            if ((type == typeof(bool) && value.ValueKind is not (JsonValueKind.True or JsonValueKind.False)) ||
                (type == typeof(string) && (value.ValueKind != JsonValueKind.String || (required && string.IsNullOrWhiteSpace(value.GetString())))))
                throw new JsonException("Invalid mapped field type.");
            if (type == typeof(DateTime))
            {
                if (value.ValueKind != JsonValueKind.String)
                    throw new JsonException("Invalid timestamp.");
                var timestamp = value.GetString()!;
                var offsetLength = timestamp.EndsWith('Z') ? 1 :
                    timestamp.Length >= 6 && timestamp[^6] is '+' or '-' && timestamp[^3] == ':' ? 6 : 0;
                var timeLength = timestamp.Length - offsetLength;
                if (offsetLength == 0 || timestamp.EndsWith("-00:00", StringComparison.Ordinal) ||
                    (timeLength != 19 && (timeLength < 21 || timeLength > 27 || timestamp[19] != '.')) ||
                    !value.TryGetDateTimeOffset(out var instant))
                    throw new JsonException("Timestamp must have an explicit offset and exact tick precision.");
                return (T)(object)instant.UtcDateTime;
            }
            if (type == typeof(decimal))
            {
                if (value.ValueKind != JsonValueKind.Number || !value.TryGetDecimal(out var amount) ||
                    NormalizeNumber(value.GetRawText()) != NormalizeNumber(amount.ToString(CultureInfo.InvariantCulture)))
                    throw new JsonException("Amount is not an exact decimal.");
            }
            return JsonSerializer.Deserialize<T>(value.GetRawText());
        }

        private static (string Digits, long Exponent) NormalizeNumber(string number)
        {
            var exponentIndex = number.IndexOfAny(new[] { 'e', 'E' });
            long exponent = 0;
            if (exponentIndex >= 0)
            {
                if (!long.TryParse(number.AsSpan(exponentIndex + 1), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out exponent))
                    throw new JsonException("Amount exponent is out of range.");
                number = number[..exponentIndex];
            }
            var negative = number.StartsWith('-');
            if (negative) number = number[1..];
            var decimalIndex = number.IndexOf('.');
            if (decimalIndex >= 0)
            {
                exponent = checked(exponent - (number.Length - decimalIndex - 1));
                number = number.Remove(decimalIndex, 1);
            }
            number = number.TrimStart('0');
            if (number.Length == 0) return ("0", 0);
            var digits = number.TrimEnd('0');
            exponent = checked(exponent + number.Length - digits.Length);
            return (negative ? "-" + digits : digits, exponent);
        }

        private static Dictionary<string, string> ExtractAllFields(JsonNode? node)
        {
            var fields = new Dictionary<string, string>();
            if (node == null) return fields;

            ExtractFieldsRecursive(node, string.Empty, fields);
            return fields;
        }

        private static void ExtractFieldsRecursive(JsonNode node, string prefix, Dictionary<string, string> fields)
        {
            if (node is JsonObject obj)
            {
                foreach (var prop in obj)
                {
                    var key = string.IsNullOrEmpty(prefix) ? prop.Key : $"{prefix}.{prop.Key}";
                    if (prop.Value is JsonValue)
                    {
                        fields[key] = prop.Value?.ToString() ?? string.Empty;
                    }
                    else if (prop.Value != null)
                    {
                        ExtractFieldsRecursive(prop.Value, key, fields);
                    }
                }
            }
            else if (node is JsonArray arr)
            {
                for (int i = 0; i < arr.Count; i++)
                {
                    var item = arr[i];
                    if (item != null)
                    {
                        ExtractFieldsRecursive(item, $"{prefix}[{i}]", fields);
                    }
                }
            }
            else if (node is JsonValue)
            {
                fields[prefix] = node.ToString();
            }
        }
    }
}
