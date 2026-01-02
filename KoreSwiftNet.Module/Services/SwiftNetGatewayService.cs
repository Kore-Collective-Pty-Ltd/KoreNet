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
}

public class SwiftNetGatewayService : ISwiftNetGatewayService
{
    private readonly ILogger<SwiftNetGatewayService> _logger;
    private readonly IKoreIdService _koreIdService;
    private readonly IRegulatoryComplianceEngine _complianceEngine;
    private readonly IMessageBus _messageBus;
    private readonly IConfiguration _configuration;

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
        IConfiguration configuration)
    {
        _logger = logger;
        _koreIdService = koreIdService;
        _complianceEngine = complianceEngine;
        _messageBus = messageBus;
        _configuration = configuration;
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
                return new SwiftNetResponse { Success = false, ErrorMessage = "UETR must be provided - no Guid.NewGuid() UETR generation allowed in production", KoreId = koreId };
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
            return new SwiftNetResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public async Task<SwiftNetResponse> ProcessPain001Async(string pain001Xml)
    {
        try
        {
            _logger.LogInformation("Processing pain.001 message");

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
            
            // PRODUCTION: UETR generation requires real SWIFT gpi integration
            _logger.LogError("PRODUCTION: ProcessPain001Async requires real SWIFT gpi integration for UETR generation");
            return new SwiftNetResponse { Success = false, ErrorMessage = "UETR generation requires real SWIFT gpi integration. No Guid.NewGuid() UETR generation allowed in production.", KoreId = koreId };

            await _messageBus.PublishAsync("swiftnet.pain001.received", new
            {
                KoreId = koreId,
                Uetr = uetr,
                MessageType = "pain.001",
                Timestamp = DateTime.UtcNow
            });

            return new SwiftNetResponse
            {
                Success = true,
                KoreId = koreId,
                Uetr = uetr,
                TransactionReference = $"PAIN001-{DateTime.UtcNow:yyyyMMdd}-{koreId.Substring(0, 12)}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing pain.001 message");
            return new SwiftNetResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public async Task<SwiftNetResponse> ProcessPacs008Async(string pacs008Xml)
    {
        try
        {
            _logger.LogInformation("Processing pacs.008 message");

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
            
            // PRODUCTION: UETR generation requires real SWIFT gpi integration
            _logger.LogError("PRODUCTION: ProcessPacs008Async requires real SWIFT gpi integration for UETR generation");
            return new SwiftNetResponse { Success = false, ErrorMessage = "UETR generation requires real SWIFT gpi integration. No Guid.NewGuid() UETR generation allowed in production.", KoreId = koreId };

            await _messageBus.PublishAsync("swiftnet.pacs008.received", new
            {
                KoreId = koreId,
                Uetr = uetr,
                MessageType = "pacs.008",
                Timestamp = DateTime.UtcNow
            });

            return new SwiftNetResponse
            {
                Success = true,
                KoreId = koreId,
                Uetr = uetr,
                TransactionReference = $"PACS008-{DateTime.UtcNow:yyyyMMdd}-{koreId.Substring(0, 12)}"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing pacs.008 message");
            return new SwiftNetResponse { Success = false, ErrorMessage = ex.Message };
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
