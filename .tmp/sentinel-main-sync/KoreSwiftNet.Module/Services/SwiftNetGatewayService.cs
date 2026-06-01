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
}
