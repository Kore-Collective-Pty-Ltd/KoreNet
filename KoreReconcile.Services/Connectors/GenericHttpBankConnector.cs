using System.Net.Http.Headers;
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
        private readonly JsonSerializerOptions _jsonOptions;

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

            _jsonOptions = new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                PropertyNameCaseInsensitive = true
            };

            _retryPolicy = Policy<HttpResponseMessage>
                .Handle<HttpRequestException>()
                .OrResult(r => (int)r.StatusCode >= 500)
                .WaitAndRetryAsync(
                    _config.RetryCount,
                    retryAttempt => TimeSpan.FromMilliseconds(_config.RetryDelayMs * Math.Pow(2, retryAttempt - 1)),
                    (outcome, timespan, retryCount, context) =>
                    {
                        _logger.LogWarning("Retry {RetryCount} for {ConnectorName} after {Delay}ms. Status: {StatusCode}",
                            retryCount, _config.ConnectorName, timespan.TotalMilliseconds,
                            outcome.Result?.StatusCode.ToString() ?? outcome.Exception?.Message);
                    });

            _circuitBreakerPolicy = Policy<HttpResponseMessage>
                .Handle<HttpRequestException>()
                .OrResult(r => (int)r.StatusCode >= 500)
                .CircuitBreakerAsync(
                    _config.CircuitBreakerThreshold,
                    TimeSpan.FromSeconds(_config.CircuitBreakerDurationSeconds),
                    (outcome, duration) =>
                    {
                        _logger.LogError("Circuit breaker opened for {ConnectorName} for {Duration}s",
                            _config.ConnectorName, duration.TotalSeconds);
                    },
                    () =>
                    {
                        _logger.LogInformation("Circuit breaker reset for {ConnectorName}", _config.ConnectorName);
                    });

            ConfigureHttpClient();
        }

        private void ConfigureHttpClient()
        {
            _httpClient.BaseAddress = new Uri(_config.BaseUrl);
            _httpClient.Timeout = TimeSpan.FromSeconds(_config.TimeoutSeconds);

            if (_config.CustomHeaders != null)
            {
                foreach (var header in _config.CustomHeaders)
                {
                    _httpClient.DefaultRequestHeaders.TryAddWithoutValidation(header.Key, header.Value);
                }
            }
        }

        public async Task<bool> TestConnectionAsync(CancellationToken cancellationToken = default)
        {
            try
            {
                var response = await _httpClient.GetAsync("/health", cancellationToken);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Connection test failed for {ConnectorName}", _config.ConnectorName);
                return false;
            }
        }

        public async Task<MessageAckResult> GetAckStatusAsync(string uetr, CancellationToken cancellationToken = default)
        {
            var result = new MessageAckResult { Uetr = uetr };

            if (_config.MessageAckEndpoint == null)
            {
                result.ErrorCode = "NOT_CONFIGURED";
                result.ErrorMessage = "Message ACK endpoint not configured";
                return result;
            }

            try
            {
                var path = _config.MessageAckEndpoint.Path.Replace("{uetr}", uetr);
                var response = await ExecuteRequestAsync(path, _config.MessageAckEndpoint.Method, null, cancellationToken);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(cancellationToken);
                    result = ParseMessageAckResponse(content, uetr, _config.MessageAckEndpoint.ResponseMapping);
                    result.Success = true;
                    result.RawPayload = content;
                }
                else
                {
                    result.ErrorCode = response.StatusCode.ToString();
                    result.ErrorMessage = await response.Content.ReadAsStringAsync(cancellationToken);
                }
            }
            catch (BrokenCircuitException)
            {
                result.ErrorCode = "CIRCUIT_OPEN";
                result.ErrorMessage = "Circuit breaker is open";
                _logger.LogWarning("Circuit breaker open for {ConnectorName} when getting ACK status for {Uetr}", _config.ConnectorName, uetr);
            }
            catch (Exception ex)
            {
                result.ErrorCode = "EXCEPTION";
                result.ErrorMessage = ex.Message;
                _logger.LogError(ex, "Error getting ACK status for {Uetr} from {ConnectorName}", uetr, _config.ConnectorName);
            }

            return result;
        }

        public async Task<IEnumerable<MessageAckResult>> GetAckStatusBatchAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default)
        {
            var tasks = uetrs.Select(uetr => GetAckStatusAsync(uetr, cancellationToken));
            return await Task.WhenAll(tasks);
        }

        public async Task<NostroStatusResult> GetNostroStatusAsync(string uetr, decimal amount, string currency, CancellationToken cancellationToken = default)
        {
            var result = new NostroStatusResult { Uetr = uetr };

            if (_config.NostroEndpoint == null)
            {
                result.ErrorCode = "NOT_CONFIGURED";
                result.ErrorMessage = "Nostro endpoint not configured";
                return result;
            }

            try
            {
                var path = _config.NostroEndpoint.Path
                    .Replace("{uetr}", uetr)
                    .Replace("{amount}", amount.ToString("F2"))
                    .Replace("{currency}", currency);

                var response = await ExecuteRequestAsync(path, _config.NostroEndpoint.Method, null, cancellationToken);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(cancellationToken);
                    result = ParseNostroResponse(content, uetr, _config.NostroEndpoint.ResponseMapping);
                    result.Success = true;
                    result.RawPayload = content;
                }
                else
                {
                    result.ErrorCode = response.StatusCode.ToString();
                    result.ErrorMessage = await response.Content.ReadAsStringAsync(cancellationToken);
                }
            }
            catch (BrokenCircuitException)
            {
                result.ErrorCode = "CIRCUIT_OPEN";
                result.ErrorMessage = "Circuit breaker is open";
                _logger.LogWarning("Circuit breaker open for {ConnectorName} when getting nostro status for {Uetr}", _config.ConnectorName, uetr);
            }
            catch (Exception ex)
            {
                result.ErrorCode = "EXCEPTION";
                result.ErrorMessage = ex.Message;
                _logger.LogError(ex, "Error getting nostro status for {Uetr} from {ConnectorName}", uetr, _config.ConnectorName);
            }

            return result;
        }

        public async Task<NostroStatusResult> GetNostroStatusByReferenceAsync(string nostroRef, CancellationToken cancellationToken = default)
        {
            var result = new NostroStatusResult { NostroReference = nostroRef };

            if (_config.NostroEndpoint == null)
            {
                result.ErrorCode = "NOT_CONFIGURED";
                result.ErrorMessage = "Nostro endpoint not configured";
                return result;
            }

            try
            {
                var path = _config.NostroEndpoint.Path.Replace("{nostroRef}", nostroRef);
                var response = await ExecuteRequestAsync(path, _config.NostroEndpoint.Method, null, cancellationToken);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(cancellationToken);
                    result = ParseNostroResponse(content, string.Empty, _config.NostroEndpoint.ResponseMapping);
                    result.Success = true;
                    result.RawPayload = content;
                }
                else
                {
                    result.ErrorCode = response.StatusCode.ToString();
                    result.ErrorMessage = await response.Content.ReadAsStringAsync(cancellationToken);
                }
            }
            catch (Exception ex)
            {
                result.ErrorCode = "EXCEPTION";
                result.ErrorMessage = ex.Message;
                _logger.LogError(ex, "Error getting nostro status by reference {NostroRef} from {ConnectorName}", nostroRef, _config.ConnectorName);
            }

            return result;
        }

        public async Task<IEnumerable<NostroStatusResult>> GetNostroStatusBatchAsync(IEnumerable<NostroQuery> queries, CancellationToken cancellationToken = default)
        {
            var tasks = queries.Select(q => GetNostroStatusAsync(q.Uetr, q.Amount, q.Currency, cancellationToken));
            return await Task.WhenAll(tasks);
        }

        public async Task<GpiStatusResult> GetGpiStatusAsync(string uetr, CancellationToken cancellationToken = default)
        {
            var result = new GpiStatusResult { Uetr = uetr };

            if (_config.GpiEndpoint == null)
            {
                result.ErrorCode = "NOT_CONFIGURED";
                result.ErrorMessage = "GPI endpoint not configured";
                return result;
            }

            try
            {
                var path = _config.GpiEndpoint.Path.Replace("{uetr}", uetr);
                var response = await ExecuteRequestAsync(path, _config.GpiEndpoint.Method, null, cancellationToken);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(cancellationToken);
                    result = ParseGpiResponse(content, uetr, _config.GpiEndpoint.ResponseMapping);
                    result.Success = true;
                    result.RawPayload = content;
                }
                else
                {
                    result.ErrorCode = response.StatusCode.ToString();
                    result.ErrorMessage = await response.Content.ReadAsStringAsync(cancellationToken);
                }
            }
            catch (BrokenCircuitException)
            {
                result.ErrorCode = "CIRCUIT_OPEN";
                result.ErrorMessage = "Circuit breaker is open";
                _logger.LogWarning("Circuit breaker open for {ConnectorName} when getting GPI status for {Uetr}", _config.ConnectorName, uetr);
            }
            catch (Exception ex)
            {
                result.ErrorCode = "EXCEPTION";
                result.ErrorMessage = ex.Message;
                _logger.LogError(ex, "Error getting GPI status for {Uetr} from {ConnectorName}", uetr, _config.ConnectorName);
            }

            return result;
        }

        public async Task<IEnumerable<GpiStatusResult>> GetGpiStatusBatchAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default)
        {
            var tasks = uetrs.Select(uetr => GetGpiStatusAsync(uetr, cancellationToken));
            return await Task.WhenAll(tasks);
        }

        public async Task<InboundVisibilityResult> GetInboundVisibilityAsync(string uetr, decimal amount, string currency, CancellationToken cancellationToken = default)
        {
            var result = new InboundVisibilityResult { Uetr = uetr };

            if (_config.InboundVisibilityEndpoint == null)
            {
                result.ErrorCode = "NOT_CONFIGURED";
                result.ErrorMessage = "Inbound visibility endpoint not configured";
                return result;
            }

            try
            {
                var path = _config.InboundVisibilityEndpoint.Path
                    .Replace("{uetr}", uetr)
                    .Replace("{amount}", amount.ToString("F2"))
                    .Replace("{currency}", currency);

                var response = await ExecuteRequestAsync(path, _config.InboundVisibilityEndpoint.Method, null, cancellationToken);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(cancellationToken);
                    result = ParseInboundVisibilityResponse(content, uetr, _config.InboundVisibilityEndpoint.ResponseMapping);
                    result.Success = true;
                    result.RawPayload = content;
                }
                else
                {
                    result.ErrorCode = response.StatusCode.ToString();
                    result.ErrorMessage = await response.Content.ReadAsStringAsync(cancellationToken);
                }
            }
            catch (BrokenCircuitException)
            {
                result.ErrorCode = "CIRCUIT_OPEN";
                result.ErrorMessage = "Circuit breaker is open";
                _logger.LogWarning("Circuit breaker open for {ConnectorName} when getting inbound visibility for {Uetr}", _config.ConnectorName, uetr);
            }
            catch (Exception ex)
            {
                result.ErrorCode = "EXCEPTION";
                result.ErrorMessage = ex.Message;
                _logger.LogError(ex, "Error getting inbound visibility for {Uetr} from {ConnectorName}", uetr, _config.ConnectorName);
            }

            return result;
        }

        public async Task<IEnumerable<InboundVisibilityResult>> GetInboundVisibilityBatchAsync(IEnumerable<InboundVisibilityQuery> queries, CancellationToken cancellationToken = default)
        {
            var tasks = queries.Select(q => GetInboundVisibilityAsync(q.Uetr, q.Amount, q.Currency, cancellationToken));
            return await Task.WhenAll(tasks);
        }

        private async Task<HttpResponseMessage> ExecuteRequestAsync(string path, string method, string? body, CancellationToken cancellationToken)
        {
            var combinedPolicy = Policy.WrapAsync(_retryPolicy, _circuitBreakerPolicy);

            return await combinedPolicy.ExecuteAsync(async () =>
            {
                var request = new HttpRequestMessage(new HttpMethod(method), path);

                if (!string.IsNullOrEmpty(body))
                {
                    request.Content = new StringContent(body, Encoding.UTF8, "application/json");
                }

                _logger.LogDebug("Executing {Method} request to {Path} for {ConnectorName}", method, path, _config.ConnectorName);
                return await _httpClient.SendAsync(request, cancellationToken);
            });
        }

        private MessageAckResult ParseMessageAckResponse(string content, string uetr, Dictionary<string, string>? mapping)
        {
            var result = new MessageAckResult { Uetr = uetr };

            try
            {
                var json = JsonNode.Parse(content);
                if (json == null) return result;

                result.AckReceived = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("ackReceived") ?? "ackReceived");
                result.AckTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("ackTimestamp") ?? "ackTimestamp");
                result.AckReference = GetJsonValue<string>(json, mapping?.GetValueOrDefault("ackReference") ?? "ackReference");
                result.AckType = GetJsonValue<string>(json, mapping?.GetValueOrDefault("ackType") ?? "ackType");
                result.AckStatus = GetJsonValue<string>(json, mapping?.GetValueOrDefault("ackStatus") ?? "status");
                result.ParsedFields = ExtractAllFields(json);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Error parsing message ACK response for {Uetr}", uetr);
            }

            return result;
        }

        private NostroStatusResult ParseNostroResponse(string content, string uetr, Dictionary<string, string>? mapping)
        {
            var result = new NostroStatusResult { Uetr = uetr };

            try
            {
                var json = JsonNode.Parse(content);
                if (json == null) return result;

                result.DebitConfirmed = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("debitConfirmed") ?? "debitConfirmed");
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
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Error parsing nostro response for {Uetr}", uetr);
            }

            return result;
        }

        private GpiStatusResult ParseGpiResponse(string content, string uetr, Dictionary<string, string>? mapping)
        {
            var result = new GpiStatusResult { Uetr = uetr };

            try
            {
                var json = JsonNode.Parse(content);
                if (json == null) return result;

                result.GpiStatus = GetJsonValue<string>(json, mapping?.GetValueOrDefault("gpiStatus") ?? "status");
                result.GpiStatusCode = GetJsonValue<string>(json, mapping?.GetValueOrDefault("gpiStatusCode") ?? "statusCode");
                result.LastUpdateTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("lastUpdateTimestamp") ?? "lastUpdate");
                result.ObservedUetr = GetJsonValue<string>(json, mapping?.GetValueOrDefault("observedUetr") ?? "uetr");
                result.CorrespondentBankCode = GetJsonValue<string>(json, mapping?.GetValueOrDefault("correspondentBankCode") ?? "correspondentBic");
                result.CorrespondentBankName = GetJsonValue<string>(json, mapping?.GetValueOrDefault("correspondentBankName") ?? "correspondentName");
                result.CorrespondentHold = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("correspondentHold") ?? "onHold");
                result.HoldReason = GetJsonValue<string>(json, mapping?.GetValueOrDefault("holdReason") ?? "holdReason");
                result.SettledAmount = GetJsonValue<decimal?>(json, mapping?.GetValueOrDefault("settledAmount") ?? "settledAmount");
                result.SettledCurrency = GetJsonValue<string>(json, mapping?.GetValueOrDefault("settledCurrency") ?? "settledCurrency");
                result.SettledTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("settledTimestamp") ?? "settledAt");

                if (!string.IsNullOrEmpty(result.ObservedUetr) && !string.IsNullOrEmpty(uetr))
                {
                    result.UetrMismatch = !result.ObservedUetr.Equals(uetr, StringComparison.OrdinalIgnoreCase);
                    result.UetrTruncated = result.ObservedUetr.Length == 35;
                }

                var legsNode = json["legs"] ?? json["paymentLegs"];
                if (legsNode is JsonArray legsArray)
                {
                    result.Legs = new List<GpiLegStatus>();
                    int legNum = 1;
                    foreach (var leg in legsArray)
                    {
                        if (leg != null)
                        {
                            result.Legs.Add(new GpiLegStatus
                            {
                                LegNumber = legNum++,
                                BankCode = GetJsonValue<string>(leg, "bankCode") ?? GetJsonValue<string>(leg, "bic"),
                                BankName = GetJsonValue<string>(leg, "bankName"),
                                Status = GetJsonValue<string>(leg, "status"),
                                Timestamp = GetJsonValue<DateTime?>(leg, "timestamp"),
                                Amount = GetJsonValue<decimal?>(leg, "amount"),
                                Currency = GetJsonValue<string>(leg, "currency"),
                                Reference = GetJsonValue<string>(leg, "reference")
                            });
                        }
                    }
                }

                result.ParsedFields = ExtractAllFields(json);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Error parsing GPI response for {Uetr}", uetr);
            }

            return result;
        }

        private InboundVisibilityResult ParseInboundVisibilityResponse(string content, string uetr, Dictionary<string, string>? mapping)
        {
            var result = new InboundVisibilityResult { Uetr = uetr };

            try
            {
                var json = JsonNode.Parse(content);
                if (json == null) return result;

                result.InboundVisible = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("inboundVisible") ?? "visible");
                result.InboundTimestamp = GetJsonValue<DateTime?>(json, mapping?.GetValueOrDefault("inboundTimestamp") ?? "visibleAt");
                result.InboundReference = GetJsonValue<string>(json, mapping?.GetValueOrDefault("inboundReference") ?? "inboundRef");
                result.CreditPosted = GetJsonValue<bool>(json, mapping?.GetValueOrDefault("creditPosted") ?? "credited");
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
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Error parsing inbound visibility response for {Uetr}", uetr);
            }

            return result;
        }

        private static T? GetJsonValue<T>(JsonNode? node, string path)
        {
            if (node == null || string.IsNullOrEmpty(path)) return default;

            var parts = path.Split('.');
            JsonNode? current = node;

            foreach (var part in parts)
            {
                if (current == null) return default;
                current = current[part];
            }

            if (current == null) return default;

            try
            {
                return current.GetValue<T>();
            }
            catch
            {
                return default;
            }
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
