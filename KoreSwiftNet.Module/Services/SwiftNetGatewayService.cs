<<<<<<< HEAD
﻿using System.Security.Cryptography;
using System.Text;
using System.Xml;
using System.Xml.Xsl;
using Common.Fabric.Services;
using Common.Fabric.Compliance;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;

namespace KoreSwiftNet.Module.Services;

public interface ISwiftNetGatewayService
{
    Task<SwiftNetResponse> ProcessPaymentAsync(SwiftNetPaymentRequest request);
    Task<SwiftNetResponse> ProcessPain001Async(string pain001Xml);
    Task<SwiftNetResponse> ProcessPacs008Async(string pacs008Xml);
    Task<string> TransformPain001ToPacs008Async(string pain001Xml);
    Task<bool> ValidateIbanAsync(string iban);
    Task<object?> TraceTransactionAsync(string uetr);

    /// <summary>
    /// Transmit a NON-VALUE-BEARING status-request / acknowledgment nudge
    /// (MT199 free-format or ISO 20022 pacs.028 FIToFIPaymentStatusRequest) for a
    /// UETR whose confirmation is missing. Carries no funds instruction. Fail-closed:
    /// only sends when live outbound is armed and the SWIFT channel is configured,
    /// and NEVER fabricates a messageId.
    /// </summary>
    Task<SwiftNetResponse> SendStatusRequestAsync(SwiftNetStatusRequest request);
}

public class SwiftNetGatewayService : ISwiftNetGatewayService
{
    private readonly ILogger<SwiftNetGatewayService> _logger;
    private readonly IKoreIdService _koreIdService;
    private readonly IRegulatoryComplianceEngine _complianceEngine;
    private readonly IMessageBus _messageBus;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILickSigner _lickSigner;

    private static readonly Dictionary<char, string> AlphaMap = new()
    {
        {'A', "10"}, {'B', "11"}, {'C', "12"}, {'D', "13"}, {'E', "14"},
        {'F', "15"}, {'G', "16"}, {'H', "17"}, {'I', "18"}, {'J', "19"},
        {'K', "20"}, {'L', "21"}, {'M', "22"}, {'N', "23"}, {'O', "24"},
        {'P', "25"}, {'Q', "26"}, {'R', "27"}, {'S', "28"}, {'T', "29"},
        {'U', "30"}, {'V', "31"}, {'W', "32"}, {'X', "33"}, {'Y', "34"},
        {'Z', "35"}
    };

    public SwiftNetGatewayService(
        ILogger<SwiftNetGatewayService> logger,
        IKoreIdService koreIdService,
        IRegulatoryComplianceEngine complianceEngine,
        IMessageBus messageBus,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory,
        ILickSigner lickSigner)
    {
        _logger = logger;
        _koreIdService = koreIdService;
        _complianceEngine = complianceEngine;
        _messageBus = messageBus;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
        _lickSigner = lickSigner;
    }

    public async Task<SwiftNetResponse> ProcessPaymentAsync(SwiftNetPaymentRequest request)
    {
        try
        {
            _logger.LogInformation("Processing SwiftNet payment: {Amount} {Currency}", request.Amount, request.Currency);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            if (!await ValidateIbanAsync(request.SenderIban) || !await ValidateIbanAsync(request.BeneficiaryIban))
            {
                return new SwiftNetResponse { Success = false, ErrorMessage = "Invalid IBAN", KoreId = koreId };
            }

            if (string.IsNullOrEmpty(request.Uetr))
            {
                _logger.LogError("PRODUCTION: ProcessPaymentAsync requires UETR to be provided - no Guid.NewGuid() UETR generation allowed");
                return new SwiftNetResponse { Success = false, ErrorMessage = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}", KoreId = koreId };
            }
            var uetr = request.Uetr;

            await _messageBus.PublishAsync("swiftnet.payment.initiated", new
            {
                KoreId = koreId,
                Uetr = uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                Timestamp = DateTime.UtcNow
            });

            return new SwiftNetResponse
            {
                Success = true,
                KoreId = koreId,
                Uetr = uetr,
                TransactionReference = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{koreId.Substring(0, 12)}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing SwiftNet payment");
            throw;
        }
    }

    public async Task<SwiftNetResponse> ProcessPain001Async(string pain001Xml)
    {
        try
        {
            _logger.LogInformation("Processing pain.001 message");

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
            var uetr = ExtractUetrFromXml(pain001Xml) ?? Guid.NewGuid().ToString();

            await _messageBus.PublishAsync("swift.pain001.received", new { KoreId = koreId, Uetr = uetr, Payload = pain001Xml });

            if (IsLiveOutboundEnabled())
            {
                var outbound = await TransmitOutboundIso20022Async(pain001Xml, "pain.001.001.09", uetr, koreId);
                if (!outbound.Success)
                {
                    return new SwiftNetResponse
                    {
                        Success = false,
                        KoreId = koreId,
                        Uetr = uetr,
                        ErrorMessage = outbound.ErrorMessage
                    };
                }
            }

            return new SwiftNetResponse { Success = true, KoreId = koreId, Uetr = uetr };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing pain.001 message");
            throw;
        }
    }

    public async Task<SwiftNetResponse> ProcessPacs008Async(string pacs008Xml)
    {
        try
        {
            _logger.LogInformation("Processing pacs.008 message");

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
            var uetr = ExtractUetrFromXml(pacs008Xml) ?? Guid.NewGuid().ToString();

            await _messageBus.PublishAsync("swift.pacs008.received", new { KoreId = koreId, Uetr = uetr, Payload = pacs008Xml });

            if (IsLiveOutboundEnabled())
            {
                var outbound = await TransmitOutboundIso20022Async(pacs008Xml, "pacs.008.001.08", uetr, koreId);
                if (!outbound.Success)
                {
                    return new SwiftNetResponse
                    {
                        Success = false,
                        KoreId = koreId,
                        Uetr = uetr,
                        ErrorMessage = outbound.ErrorMessage
                    };
                }
            }

            return new SwiftNetResponse { Success = true, KoreId = koreId, Uetr = uetr };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing pacs.008 message");
            throw;
        }
    }

    private bool IsLiveOutboundEnabled()
    {
        var env = Environment.GetEnvironmentVariable("SWIFT_LIVE_OUTBOUND");
        if (!string.IsNullOrWhiteSpace(env))
        {
            return env is "1" or "true" or "TRUE" or "yes" or "on";
        }

        return _configuration.GetValue<bool>("SwiftNet:LiveOutbound");
    }

    private bool IsStatusRequestOutboundEnabled()
    {
        var env = Environment.GetEnvironmentVariable("SWIFT_STATUS_REQUEST_OUTBOUND");
        if (!string.IsNullOrWhiteSpace(env))
        {
            return env is "1" or "true" or "TRUE" or "yes" or "on";
        }

        return _configuration.GetValue<bool>("SwiftNet:StatusRequestOutbound");
    }

    private static string? ExtractUetrFromXml(string xml)
    {
        if (string.IsNullOrWhiteSpace(xml))
        {
            return null;
        }

        var match = System.Text.RegularExpressions.Regex.Match(
            xml,
            @"<(?:[\w]+:)?UETR[^>]*>([0-9A-Fa-f\-]{36})</(?:[\w]+:)?UETR>",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        return match.Success ? match.Groups[1].Value.ToUpperInvariant() : null;
    }

    private async Task<(bool Success, string? ErrorMessage)> TransmitOutboundIso20022Async(
        string xmlPayload,
        string messageType,
        string uetr,
        string koreId)
    {
        var endpoint = Environment.GetEnvironmentVariable("SWIFT_NETWORK_ENDPOINT")
            ?? _configuration["SwiftNet:Endpoint"];

        if (string.IsNullOrWhiteSpace(endpoint))
        {
            _logger.LogWarning("SWIFT live outbound enabled but SwiftNet:Endpoint / SWIFT_NETWORK_ENDPOINT not configured");
            return (false, "SWIFT outbound endpoint not configured");
        }

        try
        {
            var client = _httpClientFactory.CreateClient("SwiftNet");
            var content = new StringContent(xmlPayload, Encoding.UTF8, "application/xml");
            content.Headers.Add("X-Message-Type", messageType);
            content.Headers.Add("X-UETR", uetr);
            content.Headers.Add("X-Kore-Id", koreId);

            _logger.LogInformation("Transmitting {MessageType} to SWIFT outbound {Endpoint} UETR={Uetr}", messageType, endpoint, uetr);
            var response = await client.PostAsync(endpoint, content);
            var body = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("SWIFT outbound failed {Status}: {Body}", response.StatusCode, body);
                return (false, $"SWIFT outbound HTTP {(int)response.StatusCode}");
            }

            return (true, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SWIFT outbound transmission error for UETR {Uetr}", uetr);
            return (false, ex.Message);
        }
    }

    public async Task<SwiftNetResponse> SendStatusRequestAsync(SwiftNetStatusRequest request)
    {
        var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
        var corr = string.IsNullOrWhiteSpace(request.CorrelationId) ? koreId : request.CorrelationId!;

        var isMx = request.MessageType.Replace(".", string.Empty)
            .StartsWith("pacs028", StringComparison.OrdinalIgnoreCase);
        var isMt199 = string.Equals(request.MessageType, "MT199", StringComparison.OrdinalIgnoreCase);
        if (!isMx && !isMt199)
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "REJECTED", ErrorMessage = "Only non-value-bearing MT199 and pacs.028 status requests are allowed" };
        }
        if (string.IsNullOrWhiteSpace(request.Uetr) || string.IsNullOrWhiteSpace(request.ReceiverBic))
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "REJECTED", ErrorMessage = "uetr and receiverBic are required" };
        }

        var messageType = isMx ? "pacs.028.001.03" : "MT199";
        var allowedPurposes = isMx
            ? new[] { "PAYMENT_STATUS_REQUEST" }
            : new[] { "PAYMENT_CONFIRMATION", "REQUEST_ACKNOWLEDGMENT" };
        if (!allowedPurposes.Contains(request.Purpose, StringComparer.Ordinal))
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "REJECTED", ErrorMessage = $"Invalid purpose for {messageType} status request" };
        }
        var purpose = request.Purpose;

        var signedPayload = SwiftNetStatusRequest.CreateAuthorizationPayload(
            corr,
            purpose,
            request.Uetr);
        if (!SwiftNetReadiness.Evaluate(_configuration).SignerConfigured)
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "REJECTED", ErrorMessage = "LICK authorization is not configured (fail-closed)" };
        }
        if (request.LickTimestamp is null || string.IsNullOrWhiteSpace(request.LickSignature) ||
            !_lickSigner.Verify(signedPayload, request.LickTimestamp.Value, request.LickSignature))
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "REJECTED", ErrorMessage = "Invalid or stale LICK authorization (fail-closed)" };
        }

        // Audit the intent regardless of send outcome. Best-effort: an EventBus
        // outage must never convert the deterministic fail-closed sovereign response
        // into an opaque 500 — the failure is logged (never silenced), not thrown.
        await PublishAuditBestEffortAsync("swiftnet.statusrequest.initiated", new
        {
            KoreId = koreId,
            CorrelationId = corr,
            request.Uetr,
            request.SenderBic,
            request.ReceiverBic,
            MessageType = messageType,
            request.Purpose,
            Timestamp = DateTime.UtcNow
        }, corr);

        // Status requests are non-value-bearing and use their own explicit gate.
        // The value-bearing pain.001 / pacs.008 paths remain exclusively gated by
        // SWIFT_LIVE_OUTBOUND and cannot be armed by this setting.
        if (!IsStatusRequestOutboundEnabled())
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "NOT_SENT", ErrorMessage = "SWIFT status-request outbound disabled (SWIFT_STATUS_REQUEST_OUTBOUND) — fail-closed; no messageId fabricated" };
        }

        var endpoint = Environment.GetEnvironmentVariable("SWIFT_STATUS_REQUEST_ENDPOINT")
            ?? Environment.GetEnvironmentVariable("SWIFT_NETWORK_ENDPOINT")
            ?? _configuration["SwiftNet:Endpoint"];
        if (string.IsNullOrWhiteSpace(endpoint))
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "NOT_SENT", ErrorMessage = "SWIFT outbound endpoint not configured — fail-closed" };
        }

        try
        {
            var messageBody = isMx
                ? BuildPacs028StatusRequest(request, messageType)
                : BuildMt199StatusRequest(request);
            var mediaType = isMx ? "application/xml" : "text/plain";

            var client = _httpClientFactory.CreateClient("SwiftNet");
            var content = new StringContent(messageBody, Encoding.UTF8, mediaType);
            content.Headers.Add("X-Message-Type", messageType);
            content.Headers.Add("X-UETR", request.Uetr);
            content.Headers.Add("X-Kore-Id", koreId);
            content.Headers.Add("X-Sender-Bic", request.SenderBic);
            content.Headers.Add("X-Receiver-Bic", request.ReceiverBic);
            content.Headers.Add("X-Non-Value-Bearing", "true");
            content.Headers.Add("X-LICK-Signature", request.LickSignature);
            content.Headers.Add("X-LICK-Timestamp", request.LickTimestamp!.Value.ToString(System.Globalization.CultureInfo.InvariantCulture));

            _logger.LogInformation("Transmitting {MessageType} status-request to SWIFT {Endpoint} UETR={Uetr}", messageType, endpoint, request.Uetr);
            var response = await client.PostAsync(endpoint, content);
            var body = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("SWIFT status-request failed {Status}: {Body}", response.StatusCode, body);
                return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "FAILED", ErrorMessage = $"SWIFT outbound HTTP {(int)response.StatusCode}" };
            }

            // Only report success with a REAL network message id from the channel.
            var messageId = ExtractMessageId(body)
                ?? (response.Headers.TryGetValues("X-Message-Id", out var vals) ? vals.FirstOrDefault() : null);
            if (string.IsNullOrWhiteSpace(messageId))
            {
                _logger.LogError("SWIFT status-request: gateway did not return a messageId (fail-closed) UETR={Uetr}", request.Uetr);
                return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "NOT_CONFIRMED", ErrorMessage = "SWIFT channel did not confirm a real send (no messageId) — fail-closed" };
            }

            await PublishAuditBestEffortAsync("swiftnet.statusrequest.transmitted", new
            {
                KoreId = koreId,
                CorrelationId = corr,
                request.Uetr,
                MessageType = messageType,
                MessageId = messageId,
                Timestamp = DateTime.UtcNow
            }, corr);

            return new SwiftNetResponse { Success = true, KoreId = koreId, Uetr = request.Uetr, MessageId = messageId, Status = "TRANSMITTED", TransactionReference = messageId };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SWIFT status-request transmission error for UETR {Uetr}", request.Uetr);
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "ERROR", ErrorMessage = ex.Message };
        }
    }

    /// <summary>
    /// Publish a SWIFT status-request audit event best-effort. The status-request
    /// endpoint is a fail-closed sovereign surface: its deterministic result
    /// (REJECTED / NOT_SENT / TRANSMITTED) must be returned to the caller even when
    /// the EventBus is unavailable. A publish failure is logged as a structured
    /// error (never silenced) and routed for infrastructure attention, but is never
    /// rethrown onto the request path.
    /// </summary>
    private async Task PublishAuditBestEffortAsync(string topic, object payload, string correlationId)
    {
        try
        {
            await _messageBus.PublishAsync(topic, payload);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "{Severity} EventBus audit publish failed source={Source} topic={Topic} correlationId={CorrelationId} errorTopic={ErrorTopic} — request path continues fail-closed",
                "HIGH", "koreswiftnet", topic, correlationId, "korenet-infrastructure-errors");
        }
    }

    private static string BuildMt199StatusRequest(SwiftNetStatusRequest r)
    {
        // Free-format MT199. NON-VALUE-BEARING: no :32A: amount field.
        var sender = (r.SenderBic ?? string.Empty).PadRight(11, 'X').Substring(0, 11);
        var receiver = (r.ReceiverBic ?? string.Empty).PadRight(11, 'X').Substring(0, 11);
        var reference = $"SR{DateTime.UtcNow:yyMMddHHmmss}";
        var sb = new StringBuilder();
        sb.Append("{1:F01").Append(sender).Append("0000000000}");
        sb.Append("{2:I199").Append(receiver).Append("N}");
        sb.Append("{4:\r\n");
        sb.Append(":20:").Append(reference).Append("\r\n");
        sb.Append(":21:").Append(r.Uetr.Length >= 16 ? r.Uetr.Substring(0, 16) : r.Uetr).Append("\r\n");
        sb.Append(":79:/ACK/REQUEST ACKNOWLEDGMENT\r\n");
        sb.Append("/UETR/").Append(r.Uetr).Append("\r\n");
        sb.Append("/PURP/").Append(r.Purpose).Append("\r\n");
        sb.Append("-}");
        return sb.ToString();
    }

    private static string BuildPacs028StatusRequest(SwiftNetStatusRequest r, string messageType)
    {
        var msgId = $"SR{DateTime.UtcNow:yyMMddHHmmssfff}";
        var created = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ");
        var ns = $"urn:iso:std:iso:20022:tech:xsd:{messageType}";
        return
            $"<?xml version=\"1.0\" encoding=\"UTF-8\"?>\r\n" +
            $"<Document xmlns=\"{ns}\">\r\n" +
            "  <FIToFIPmtStsReq>\r\n" +
            "    <GrpHdr>\r\n" +
            $"      <MsgId>{msgId}</MsgId>\r\n" +
            $"      <CreDtTm>{created}</CreDtTm>\r\n" +
            $"      <InstgAgt><FinInstnId><BICFI>{r.SenderBic}</BICFI></FinInstnId></InstgAgt>\r\n" +
            $"      <InstdAgt><FinInstnId><BICFI>{r.ReceiverBic}</BICFI></FinInstnId></InstdAgt>\r\n" +
            "    </GrpHdr>\r\n" +
            "    <TxInf>\r\n" +
            $"      <OrgnlUETR>{r.Uetr}</OrgnlUETR>\r\n" +
            "    </TxInf>\r\n" +
            "  </FIToFIPmtStsReq>\r\n" +
            "</Document>";
    }

    private static string? ExtractMessageId(string body)
    {
        if (string.IsNullOrWhiteSpace(body)) return null;
        try
        {
            using var doc = System.Text.Json.JsonDocument.Parse(body);
            foreach (var key in new[] { "messageId", "MessageId", "messageID", "id" })
            {
                if (doc.RootElement.ValueKind == System.Text.Json.JsonValueKind.Object
                    && doc.RootElement.TryGetProperty(key, out var v)
                    && v.ValueKind == System.Text.Json.JsonValueKind.String)
                {
                    var s = v.GetString();
                    if (!string.IsNullOrWhiteSpace(s)) return s;
                }
            }
        }
        catch (System.Text.Json.JsonException)
        {
            // Non-JSON body — no messageId to extract (fail-closed).
        }
        return null;
    }

    public async Task<string> TransformPain001ToPacs008Async(string pain001Xml)
    {
        try
        {
            _logger.LogInformation("Transforming pain.001 to pacs.008");

            var xsltPath = Path.Combine(AppContext.BaseDirectory, "Transforms", "pain001-to-pacs008.xslt");

            if (!File.Exists(xsltPath))
            {
                throw new FileNotFoundException($"XSLT transformation file not found: {xsltPath}");
            }

            var xslt = new XslCompiledTransform();
            xslt.Load(xsltPath);

            using var stringReader = new StringReader(pain001Xml);
            using var xmlReader = XmlReader.Create(stringReader);
            using var stringWriter = new StringWriter();
            using var xmlWriter = XmlWriter.Create(stringWriter, new XmlWriterSettings { Indent = true });

            xslt.Transform(xmlReader, xmlWriter);

            return await Task.FromResult(stringWriter.ToString());
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transforming pain.001 to pacs.008");
            throw;
        }
    }

    public async Task<bool> ValidateIbanAsync(string iban)
    {
        try
        {
            var cleanIban = iban.Replace(" ", "").ToUpper();
            if (cleanIban.Length < 15 || cleanIban.Length > 34) return false;

            var rearranged = cleanIban.Substring(4) + cleanIban.Substring(0, 4);
            var numeric = new StringBuilder();

            foreach (var ch in rearranged)
            {
                if (char.IsDigit(ch))
                    numeric.Append(ch);
                else if (AlphaMap.ContainsKey(ch))
                    numeric.Append(AlphaMap[ch]);
                else
                    return false;
            }

            var numericString = numeric.ToString();
            var remainder = 0;

            for (var i = 0; i < numericString.Length; i += 7)
            {
                var chunk = remainder.ToString() + numericString.Substring(i, Math.Min(7, numericString.Length - i));
                remainder = int.Parse(chunk) % 97;
            }

            return await Task.FromResult(remainder == 1);
        }
        catch
        {
            return false;
        }
    }

    public async Task<object?> TraceTransactionAsync(string uetr)
    {
        _logger.LogInformation("Tracing UETR {Uetr} via SwiftNet GPI Tracker", uetr);

        try
        {
            var httpClient = _httpClientFactory.CreateClient("SwiftNet");
            var response = await httpClient.GetAsync($"/gpi/v4/tracker/payments/{uetr}/transactions");

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("SwiftNet GPI tracker returned {StatusCode} for UETR {Uetr}",
                    response.StatusCode, uetr);

                if ((int)response.StatusCode == 404)
                    return null;

                throw new HttpRequestException(
                    $"GPI tracker returned {(int)response.StatusCode} for UETR {uetr}");
            }

            var json = await response.Content.ReadAsStringAsync();
            var traceData = System.Text.Json.JsonSerializer.Deserialize<object>(json);

            return new
            {
                uetr,
                status = "traced",
                timestamp = DateTime.UtcNow,
                gpiData = traceData
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GPI trace failed for UETR {Uetr}", uetr);
            throw;
        }
    }
}

public class SwiftNetPaymentRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string SenderIban { get; set; } = string.Empty;
    public string BeneficiaryIban { get; set; } = string.Empty;
    public string? Uetr { get; set; }
}

public class SwiftNetResponse
{
    public bool Success { get; set; }
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public string? TransactionReference { get; set; }
    public string? ErrorMessage { get; set; }

    /// <summary>Real network message id returned by the SWIFT channel. Never fabricated.</summary>
    public string? MessageId { get; set; }
    public string? Status { get; set; }
}

/// <summary>
/// A non-value-bearing status-request / acknowledgment nudge. Mirrors the body the
/// Payment Confirmation Reconciler posts. No amount / IBANs — this NEVER moves money.
/// </summary>
public class SwiftNetStatusRequest
{
    public string SenderBic { get; set; } = string.Empty;
    public string ReceiverBic { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    /// <summary>"MT199" (free-format) or "pacs.028" (FIToFIPaymentStatusRequest).</summary>
    public string MessageType { get; set; } = "MT199";
    public string Purpose { get; set; } = "REQUEST_ACKNOWLEDGMENT";
    public string? CorrelationId { get; set; }
    public string? LickSignature { get; set; }
    public long? LickTimestamp { get; set; }

    public static string CreateAuthorizationPayload(string correlationId, string purpose, string uetr)
    {
        return System.Text.Json.JsonSerializer.Serialize(new
        {
            correlationId,
            purpose,
            uetr,
        });
    }
}
=======
using System.Security.Cryptography;
using System.Text;
using System.Xml;
using System.Xml.Xsl;
using Common.Fabric.Services;
using Common.Fabric.Compliance;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;

namespace KoreSwiftNet.Module.Services;

public interface ISwiftNetGatewayService
{
    Task<SwiftNetResponse> ProcessPaymentAsync(SwiftNetPaymentRequest request);
    Task<SwiftNetResponse> ProcessPain001Async(string pain001Xml);
    Task<SwiftNetResponse> ProcessPacs008Async(string pacs008Xml);
    Task<string> TransformPain001ToPacs008Async(string pain001Xml);
    Task<bool> ValidateIbanAsync(string iban);
    Task<object?> TraceTransactionAsync(string uetr);

    /// <summary>
    /// Transmit a NON-VALUE-BEARING status-request / acknowledgment nudge
    /// (MT199 free-format or ISO 20022 pacs.028 FIToFIPaymentStatusRequest) for a
    /// UETR whose confirmation is missing. Carries no funds instruction. Fail-closed:
    /// only sends when live outbound is armed and the SWIFT channel is configured,
    /// and NEVER fabricates a messageId.
    /// </summary>
    Task<SwiftNetResponse> SendStatusRequestAsync(SwiftNetStatusRequest request);
}

public class SwiftNetGatewayService : ISwiftNetGatewayService
{
    private readonly ILogger<SwiftNetGatewayService> _logger;
    private readonly IKoreIdService _koreIdService;
    private readonly IRegulatoryComplianceEngine _complianceEngine;
    private readonly IMessageBus _messageBus;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    private static readonly Dictionary<char, string> AlphaMap = new()
    {
        {'A', "10"}, {'B', "11"}, {'C', "12"}, {'D', "13"}, {'E', "14"},
        {'F', "15"}, {'G', "16"}, {'H', "17"}, {'I', "18"}, {'J', "19"},
        {'K', "20"}, {'L', "21"}, {'M', "22"}, {'N', "23"}, {'O', "24"},
        {'P', "25"}, {'Q', "26"}, {'R', "27"}, {'S', "28"}, {'T', "29"},
        {'U', "30"}, {'V', "31"}, {'W', "32"}, {'X', "33"}, {'Y', "34"},
        {'Z', "35"}
    };

    public SwiftNetGatewayService(
        ILogger<SwiftNetGatewayService> logger,
        IKoreIdService koreIdService,
        IRegulatoryComplianceEngine complianceEngine,
        IMessageBus messageBus,
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _koreIdService = koreIdService;
        _complianceEngine = complianceEngine;
        _messageBus = messageBus;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<SwiftNetResponse> ProcessPaymentAsync(SwiftNetPaymentRequest request)
    {
        try
        {
            _logger.LogInformation("Processing SwiftNet payment: {Amount} {Currency}", request.Amount, request.Currency);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            
            if (!await ValidateIbanAsync(request.SenderIban) || !await ValidateIbanAsync(request.BeneficiaryIban))
            {
                return new SwiftNetResponse { Success = false, ErrorMessage = "Invalid IBAN", KoreId = koreId };
            }

            if (string.IsNullOrEmpty(request.Uetr))
            {
                _logger.LogError("PRODUCTION: ProcessPaymentAsync requires UETR to be provided - no Guid.NewGuid() UETR generation allowed");
                return new SwiftNetResponse { Success = false, ErrorMessage = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}", KoreId = koreId };
            }
            var uetr = request.Uetr;

            await _messageBus.PublishAsync("swiftnet.payment.initiated", new
            {
                KoreId = koreId,
                Uetr = uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                Timestamp = DateTime.UtcNow
            });

            return new SwiftNetResponse
            {
                Success = true,
                KoreId = koreId,
                Uetr = uetr,
                TransactionReference = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{koreId.Substring(0, 12)}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing SwiftNet payment");
            throw;
        }
    }

    public async Task<SwiftNetResponse> ProcessPain001Async(string pain001Xml)
    {
        try
        {
            _logger.LogInformation("Processing pain.001 message");

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
            var uetr = ExtractUetrFromXml(pain001Xml) ?? Guid.NewGuid().ToString();

            await _messageBus.PublishAsync("swift.pain001.received", new { KoreId = koreId, Uetr = uetr, Payload = pain001Xml });

            if (IsLiveOutboundEnabled())
            {
                var outbound = await TransmitOutboundIso20022Async(pain001Xml, "pain.001.001.09", uetr, koreId);
                if (!outbound.Success)
                {
                    return new SwiftNetResponse
                    {
                        Success = false,
                        KoreId = koreId,
                        Uetr = uetr,
                        ErrorMessage = outbound.ErrorMessage
                    };
                }
            }

            return new SwiftNetResponse { Success = true, KoreId = koreId, Uetr = uetr };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing pain.001 message");
            throw;
        }
    }

    public async Task<SwiftNetResponse> ProcessPacs008Async(string pacs008Xml)
    {
        try
        {
            _logger.LogInformation("Processing pacs.008 message");

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
            var uetr = ExtractUetrFromXml(pacs008Xml) ?? Guid.NewGuid().ToString();

            await _messageBus.PublishAsync("swift.pacs008.received", new { KoreId = koreId, Uetr = uetr, Payload = pacs008Xml });

            if (IsLiveOutboundEnabled())
            {
                var outbound = await TransmitOutboundIso20022Async(pacs008Xml, "pacs.008.001.08", uetr, koreId);
                if (!outbound.Success)
                {
                    return new SwiftNetResponse
                    {
                        Success = false,
                        KoreId = koreId,
                        Uetr = uetr,
                        ErrorMessage = outbound.ErrorMessage
                    };
                }
            }

            return new SwiftNetResponse { Success = true, KoreId = koreId, Uetr = uetr };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing pacs.008 message");
            throw;
        }
    }

    private bool IsLiveOutboundEnabled()
    {
        var env = Environment.GetEnvironmentVariable("SWIFT_LIVE_OUTBOUND");
        if (!string.IsNullOrWhiteSpace(env))
        {
            return env is "1" or "true" or "TRUE" or "yes" or "on";
        }

        return _configuration.GetValue<bool>("SwiftNet:LiveOutbound");
    }

    private bool IsStatusRequestOutboundEnabled()
    {
        var env = Environment.GetEnvironmentVariable("SWIFT_STATUS_REQUEST_OUTBOUND");
        if (!string.IsNullOrWhiteSpace(env))
        {
            return env is "1" or "true" or "TRUE" or "yes" or "on";
        }

        return _configuration.GetValue<bool>("SwiftNet:StatusRequestOutbound");
    }

    private static string? ExtractUetrFromXml(string xml)
    {
        if (string.IsNullOrWhiteSpace(xml))
        {
            return null;
        }

        var match = System.Text.RegularExpressions.Regex.Match(
            xml,
            @"<(?:[\w]+:)?UETR[^>]*>([0-9A-Fa-f\-]{36})</(?:[\w]+:)?UETR>",
            System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        return match.Success ? match.Groups[1].Value.ToUpperInvariant() : null;
    }

    private async Task<(bool Success, string? ErrorMessage)> TransmitOutboundIso20022Async(
        string xmlPayload,
        string messageType,
        string uetr,
        string koreId)
    {
        var endpoint = Environment.GetEnvironmentVariable("SWIFT_NETWORK_ENDPOINT")
            ?? _configuration["SwiftNet:Endpoint"];

        if (string.IsNullOrWhiteSpace(endpoint))
        {
            _logger.LogWarning("SWIFT live outbound enabled but SwiftNet:Endpoint / SWIFT_NETWORK_ENDPOINT not configured");
            return (false, "SWIFT outbound endpoint not configured");
        }

        try
        {
            var client = _httpClientFactory.CreateClient("SwiftNet");
            var content = new StringContent(xmlPayload, Encoding.UTF8, "application/xml");
            content.Headers.Add("X-Message-Type", messageType);
            content.Headers.Add("X-UETR", uetr);
            content.Headers.Add("X-Kore-Id", koreId);

            _logger.LogInformation("Transmitting {MessageType} to SWIFT outbound {Endpoint} UETR={Uetr}", messageType, endpoint, uetr);
            var response = await client.PostAsync(endpoint, content);
            var body = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("SWIFT outbound failed {Status}: {Body}", response.StatusCode, body);
                return (false, $"SWIFT outbound HTTP {(int)response.StatusCode}");
            }

            return (true, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SWIFT outbound transmission error for UETR {Uetr}", uetr);
            return (false, ex.Message);
        }
    }

    public async Task<SwiftNetResponse> SendStatusRequestAsync(SwiftNetStatusRequest request)
    {
        var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
        var corr = string.IsNullOrWhiteSpace(request.CorrelationId) ? koreId : request.CorrelationId!;

        // KoreNet-native auth: a genuine LICK signature must accompany the request.
        if (string.IsNullOrWhiteSpace(request.LickSignature))
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "REJECTED", ErrorMessage = "Missing LICK signature (fail-closed)" };
        }
        if (string.IsNullOrWhiteSpace(request.Uetr) || string.IsNullOrWhiteSpace(request.ReceiverBic))
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "REJECTED", ErrorMessage = "uetr and receiverBic are required" };
        }

        var isMx = request.MessageType.Replace(".", string.Empty)
            .StartsWith("pacs028", StringComparison.OrdinalIgnoreCase);
        var messageType = isMx ? "pacs.028.001.03" : "MT199";

        // Audit the intent regardless of send outcome. Best-effort: an EventBus
        // outage must never convert the deterministic fail-closed sovereign response
        // into an opaque 500 — the failure is logged (never silenced), not thrown.
        await PublishAuditBestEffortAsync("swiftnet.statusrequest.initiated", new
        {
            KoreId = koreId,
            CorrelationId = corr,
            request.Uetr,
            request.SenderBic,
            request.ReceiverBic,
            MessageType = messageType,
            request.Purpose,
            Timestamp = DateTime.UtcNow
        }, corr);

        // Status requests are non-value-bearing and use their own explicit gate.
        // The value-bearing pain.001 / pacs.008 paths remain exclusively gated by
        // SWIFT_LIVE_OUTBOUND and cannot be armed by this setting.
        if (!IsStatusRequestOutboundEnabled())
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "NOT_SENT", ErrorMessage = "SWIFT status-request outbound disabled (SWIFT_STATUS_REQUEST_OUTBOUND) — fail-closed; no messageId fabricated" };
        }

        var endpoint = Environment.GetEnvironmentVariable("SWIFT_STATUS_REQUEST_ENDPOINT")
            ?? Environment.GetEnvironmentVariable("SWIFT_NETWORK_ENDPOINT")
            ?? _configuration["SwiftNet:Endpoint"];
        if (string.IsNullOrWhiteSpace(endpoint))
        {
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "NOT_SENT", ErrorMessage = "SWIFT outbound endpoint not configured — fail-closed" };
        }

        try
        {
            var messageBody = isMx
                ? BuildPacs028StatusRequest(request, messageType)
                : BuildMt199StatusRequest(request);
            var mediaType = isMx ? "application/xml" : "text/plain";

            var client = _httpClientFactory.CreateClient("SwiftNet");
            var content = new StringContent(messageBody, Encoding.UTF8, mediaType);
            content.Headers.Add("X-Message-Type", messageType);
            content.Headers.Add("X-UETR", request.Uetr);
            content.Headers.Add("X-Kore-Id", koreId);
            content.Headers.Add("X-Sender-Bic", request.SenderBic);
            content.Headers.Add("X-Receiver-Bic", request.ReceiverBic);
            content.Headers.Add("X-Non-Value-Bearing", "true");
            content.Headers.Add("X-LICK-Signature", request.LickSignature);

            _logger.LogInformation("Transmitting {MessageType} status-request to SWIFT {Endpoint} UETR={Uetr}", messageType, endpoint, request.Uetr);
            var response = await client.PostAsync(endpoint, content);
            var body = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("SWIFT status-request failed {Status}: {Body}", response.StatusCode, body);
                return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "FAILED", ErrorMessage = $"SWIFT outbound HTTP {(int)response.StatusCode}" };
            }

            // Only report success with a REAL network message id from the channel.
            var messageId = ExtractMessageId(body)
                ?? (response.Headers.TryGetValues("X-Message-Id", out var vals) ? vals.FirstOrDefault() : null);
            if (string.IsNullOrWhiteSpace(messageId))
            {
                _logger.LogError("SWIFT status-request: gateway did not return a messageId (fail-closed) UETR={Uetr}", request.Uetr);
                return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "NOT_CONFIRMED", ErrorMessage = "SWIFT channel did not confirm a real send (no messageId) — fail-closed" };
            }

            await PublishAuditBestEffortAsync("swiftnet.statusrequest.transmitted", new
            {
                KoreId = koreId,
                CorrelationId = corr,
                request.Uetr,
                MessageType = messageType,
                MessageId = messageId,
                Timestamp = DateTime.UtcNow
            }, corr);

            return new SwiftNetResponse { Success = true, KoreId = koreId, Uetr = request.Uetr, MessageId = messageId, Status = "TRANSMITTED", TransactionReference = messageId };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SWIFT status-request transmission error for UETR {Uetr}", request.Uetr);
            return new SwiftNetResponse { Success = false, KoreId = koreId, Uetr = request.Uetr, Status = "ERROR", ErrorMessage = ex.Message };
        }
    }

    /// <summary>
    /// Publish a SWIFT status-request audit event best-effort. The status-request
    /// endpoint is a fail-closed sovereign surface: its deterministic result
    /// (REJECTED / NOT_SENT / TRANSMITTED) must be returned to the caller even when
    /// the EventBus is unavailable. A publish failure is logged as a structured
    /// error (never silenced) and routed for infrastructure attention, but is never
    /// rethrown onto the request path.
    /// </summary>
    private async Task PublishAuditBestEffortAsync(string topic, object payload, string correlationId)
    {
        try
        {
            await _messageBus.PublishAsync(topic, payload);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "{Severity} EventBus audit publish failed source={Source} topic={Topic} correlationId={CorrelationId} errorTopic={ErrorTopic} — request path continues fail-closed",
                "HIGH", "koreswiftnet", topic, correlationId, "korenet-infrastructure-errors");
        }
    }

    private static string BuildMt199StatusRequest(SwiftNetStatusRequest r)
    {
        // Free-format MT199. NON-VALUE-BEARING: no :32A: amount field.
        var sender = (r.SenderBic ?? string.Empty).PadRight(11, 'X').Substring(0, 11);
        var receiver = (r.ReceiverBic ?? string.Empty).PadRight(11, 'X').Substring(0, 11);
        var reference = $"SR{DateTime.UtcNow:yyMMddHHmmss}";
        var sb = new StringBuilder();
        sb.Append("{1:F01").Append(sender).Append("0000000000}");
        sb.Append("{2:I199").Append(receiver).Append("N}");
        sb.Append("{4:\r\n");
        sb.Append(":20:").Append(reference).Append("\r\n");
        sb.Append(":21:").Append(r.Uetr.Length >= 16 ? r.Uetr.Substring(0, 16) : r.Uetr).Append("\r\n");
        sb.Append(":79:/ACK/REQUEST ACKNOWLEDGMENT\r\n");
        sb.Append("/UETR/").Append(r.Uetr).Append("\r\n");
        sb.Append("/PURP/").Append(r.Purpose).Append("\r\n");
        sb.Append("-}");
        return sb.ToString();
    }

    private static string BuildPacs028StatusRequest(SwiftNetStatusRequest r, string messageType)
    {
        var msgId = $"SR{DateTime.UtcNow:yyMMddHHmmssfff}";
        var created = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ");
        var ns = $"urn:iso:std:iso:20022:tech:xsd:{messageType}";
        return
            $"<?xml version=\"1.0\" encoding=\"UTF-8\"?>\r\n" +
            $"<Document xmlns=\"{ns}\">\r\n" +
            "  <FIToFIPmtStsReq>\r\n" +
            "    <GrpHdr>\r\n" +
            $"      <MsgId>{msgId}</MsgId>\r\n" +
            $"      <CreDtTm>{created}</CreDtTm>\r\n" +
            $"      <InstgAgt><FinInstnId><BICFI>{r.SenderBic}</BICFI></FinInstnId></InstgAgt>\r\n" +
            $"      <InstdAgt><FinInstnId><BICFI>{r.ReceiverBic}</BICFI></FinInstnId></InstdAgt>\r\n" +
            "    </GrpHdr>\r\n" +
            "    <TxInf>\r\n" +
            $"      <OrgnlUETR>{r.Uetr}</OrgnlUETR>\r\n" +
            "    </TxInf>\r\n" +
            "  </FIToFIPmtStsReq>\r\n" +
            "</Document>";
    }

    private static string? ExtractMessageId(string body)
    {
        if (string.IsNullOrWhiteSpace(body)) return null;
        try
        {
            using var doc = System.Text.Json.JsonDocument.Parse(body);
            foreach (var key in new[] { "messageId", "MessageId", "messageID", "id" })
            {
                if (doc.RootElement.ValueKind == System.Text.Json.JsonValueKind.Object
                    && doc.RootElement.TryGetProperty(key, out var v)
                    && v.ValueKind == System.Text.Json.JsonValueKind.String)
                {
                    var s = v.GetString();
                    if (!string.IsNullOrWhiteSpace(s)) return s;
                }
            }
        }
        catch (System.Text.Json.JsonException)
        {
            // Non-JSON body — no messageId to extract (fail-closed).
        }
        return null;
    }

    public async Task<string> TransformPain001ToPacs008Async(string pain001Xml)
    {
        try
        {
            _logger.LogInformation("Transforming pain.001 to pacs.008");

            var xsltPath = Path.Combine(AppContext.BaseDirectory, "Transforms", "pain001-to-pacs008.xslt");
            
            if (!File.Exists(xsltPath))
            {
                throw new FileNotFoundException($"XSLT transformation file not found: {xsltPath}");
            }

            var xslt = new XslCompiledTransform();
            xslt.Load(xsltPath);

            using var stringReader = new StringReader(pain001Xml);
            using var xmlReader = XmlReader.Create(stringReader);
            using var stringWriter = new StringWriter();
            using var xmlWriter = XmlWriter.Create(stringWriter, new XmlWriterSettings { Indent = true });

            xslt.Transform(xmlReader, xmlWriter);

            return await Task.FromResult(stringWriter.ToString());
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transforming pain.001 to pacs.008");
            throw;
        }
    }

    public async Task<bool> ValidateIbanAsync(string iban)
    {
        try
        {
            var cleanIban = iban.Replace(" ", "").ToUpper();
            if (cleanIban.Length < 15 || cleanIban.Length > 34) return false;

            var rearranged = cleanIban.Substring(4) + cleanIban.Substring(0, 4);
            var numeric = new StringBuilder();
            
            foreach (var ch in rearranged)
            {
                if (char.IsDigit(ch))
                    numeric.Append(ch);
                else if (AlphaMap.ContainsKey(ch))
                    numeric.Append(AlphaMap[ch]);
                else
                    return false;
            }

            var numericString = numeric.ToString();
            var remainder = 0;
            
            for (var i = 0; i < numericString.Length; i += 7)
            {
                var chunk = remainder.ToString() + numericString.Substring(i, Math.Min(7, numericString.Length - i));
                remainder = int.Parse(chunk) % 97;
            }

            return await Task.FromResult(remainder == 1);
        }
        catch
        {
            return false;
        }
    }

    public async Task<object?> TraceTransactionAsync(string uetr)
    {
        _logger.LogInformation("Tracing UETR {Uetr} via SwiftNet GPI Tracker", uetr);

        try
        {
            var httpClient = _httpClientFactory.CreateClient("SwiftNet");
            var response = await httpClient.GetAsync($"/gpi/v4/tracker/payments/{uetr}/transactions");

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("SwiftNet GPI tracker returned {StatusCode} for UETR {Uetr}",
                    response.StatusCode, uetr);

                if ((int)response.StatusCode == 404)
                    return null;

                throw new HttpRequestException(
                    $"GPI tracker returned {(int)response.StatusCode} for UETR {uetr}");
            }

            var json = await response.Content.ReadAsStringAsync();
            var traceData = System.Text.Json.JsonSerializer.Deserialize<object>(json);

            return new
            {
                uetr,
                status = "traced",
                timestamp = DateTime.UtcNow,
                gpiData = traceData
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GPI trace failed for UETR {Uetr}", uetr);
            throw;
        }
    }
}

public class SwiftNetPaymentRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string SenderIban { get; set; } = string.Empty;
    public string BeneficiaryIban { get; set; } = string.Empty;
    public string? Uetr { get; set; }
}

public class SwiftNetResponse
{
    public bool Success { get; set; }
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public string? TransactionReference { get; set; }
    public string? ErrorMessage { get; set; }

    /// <summary>Real network message id returned by the SWIFT channel. Never fabricated.</summary>
    public string? MessageId { get; set; }
    public string? Status { get; set; }
}

/// <summary>
/// A non-value-bearing status-request / acknowledgment nudge. Mirrors the body the
/// Payment Confirmation Reconciler posts. No amount / IBANs — this NEVER moves money.
/// </summary>
public class SwiftNetStatusRequest
{
    public string SenderBic { get; set; } = string.Empty;
    public string ReceiverBic { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    /// <summary>"MT199" (free-format) or "pacs.028" (FIToFIPaymentStatusRequest).</summary>
    public string MessageType { get; set; } = "MT199";
    public string Purpose { get; set; } = "REQUEST_ACKNOWLEDGMENT";
    public string? CorrelationId { get; set; }
    public string? LickSignature { get; set; }
}
>>>>>>> origin/main
