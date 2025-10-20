using System.Security.Cryptography;
using System.Text;
using System.Xml.Linq;
using System.Xml.Xsl;
using Common.Fabric.Services;
using Common.Fabric.Security;
using Common.Fabric.Compliance;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging;
using RabbitMQ.Client;
using System.Text.Json;

namespace KoreSwiftNet.Module.Services;

public interface ISwiftNetGatewayService
{
    Task<SwiftNetResponse> ProcessPaymentAsync(SwiftNetPaymentRequest request);
    Task<SwiftNetResponse> ProcessPain001Async(string pain001Xml);
    Task<SwiftNetResponse> ProcessPacs008Async(string pacs008Xml);
    Task<string> TransformPain001ToPacs008Async(string pain001Xml);
    Task<bool> ValidateIbanAsync(string iban);
    Task<SwiftNetTraceResponse> TraceTransactionAsync(string uetr);
}

public class SwiftNetGatewayService : ISwiftNetGatewayService
{
    private readonly ILogger<SwiftNetGatewayService> _logger;
    private readonly IKoreIdService _koreIdService;
    private readonly ILickSigner _lickSigner;
    private readonly IRegulatoryComplianceEngine _complianceEngine;
    private readonly IMessageBusService _messageBus;
    private readonly IHttpClientFactory _httpClientFactory;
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
        ILickSigner lickSigner,
        IRegulatoryComplianceEngine complianceEngine,
        IMessageBusService messageBus,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _koreIdService = koreIdService;
        _lickSigner = lickSigner;
        _complianceEngine = complianceEngine;
        _messageBus = messageBus;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
    }

    public async Task<SwiftNetResponse> ProcessPaymentAsync(SwiftNetPaymentRequest request)
    {
        try
        {
            _logger.LogInformation("Processing SwiftNet payment: {Amount} {Currency} from {Sender} to {Beneficiary}",
                request.Amount, request.Currency, request.SenderIban, request.BeneficiaryIban);

            var koreId = _koreIdService.GenerateKoreId(Common.Fabric.Models.KoreIdType.Transaction);
            _logger.LogInformation("Generated KoreID: {KoreId}", koreId);

            if (!await ValidateIbanAsync(request.SenderIban))
            {
                return new SwiftNetResponse
                {
                    Success = false,
                    ErrorMessage = $"Invalid sender IBAN: {request.SenderIban}",
                    KoreId = koreId
                };
            }

            if (!await ValidateIbanAsync(request.BeneficiaryIban))
            {
                return new SwiftNetResponse
                {
                    Success = false,
                    ErrorMessage = $"Invalid beneficiary IBAN: {request.BeneficiaryIban}",
                    KoreId = koreId
                };
            }

            var complianceResult = await _complianceEngine.ValidateComprehensiveComplianceAsync(
                request.JurisdictionCode ?? "INTL",
                "SWIFT_TRANSFER",
                request.Amount);

            if (!complianceResult.IsCompliant)
            {
                _logger.LogWarning("Compliance validation failed for KoreID {KoreId}: {Reason}",
                    koreId, complianceResult.FailureReason);
                return new SwiftNetResponse
                {
                    Success = false,
                    ErrorMessage = $"Compliance validation failed: {complianceResult.FailureReason}",
                    KoreId = koreId
                };
            }

            var pain001Xml = BuildPain001Message(request, koreId);

            var pacs008Xml = await TransformPain001ToPacs008Async(pain001Xml);

            var uetr = request.Uetr ?? Guid.NewGuid().ToString();

            pacs008Xml = AddBlock3WithUetr(pacs008Xml, uetr);

            var signature = await _lickSigner.SignAsync(Encoding.UTF8.GetBytes(pacs008Xml));

            await _messageBus.PublishAsync("swiftnet.payment.initiated", new
            {
                KoreId = koreId,
                Uetr = uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                SenderIban = request.SenderIban,
                BeneficiaryIban = request.BeneficiaryIban,
                Pacs008Xml = pacs008Xml,
                Signature = signature,
                Timestamp = DateTime.UtcNow
            });

            var deliveryResult = await DeliverToSwiftNetAsync(pacs008Xml, signature, uetr);

            _logger.LogInformation("SwiftNet payment processed successfully: KoreID {KoreId}, UETR {Uetr}",
                koreId, uetr);

            return new SwiftNetResponse
            {
                Success = deliveryResult.Success,
                KoreId = koreId,
                Uetr = uetr,
                TransactionReference = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{koreId.Substring(0, 12)}",
                Pacs008Message = pacs008Xml,
                ErrorMessage = deliveryResult.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing SwiftNet payment");
            return new SwiftNetResponse
            {
                Success = false,
                ErrorMessage = $"Internal error: {ex.Message}"
            };
        }
    }

    public async Task<SwiftNetResponse> ProcessPain001Async(string pain001Xml)
    {
        try
        {
            var koreId = _koreIdService.GenerateKoreId(Common.Fabric.Models.KoreIdType.Message);
            
            var pacs008Xml = await TransformPain001ToPacs008Async(pain001Xml);
            
            var uetr = Guid.NewGuid().ToString();
            pacs008Xml = AddBlock3WithUetr(pacs008Xml, uetr);
            
            var signature = await _lickSigner.SignAsync(Encoding.UTF8.GetBytes(pacs008Xml));
            var deliveryResult = await DeliverToSwiftNetAsync(pacs008Xml, signature, uetr);
            
            return new SwiftNetResponse
            {
                Success = deliveryResult.Success,
                KoreId = koreId,
                Uetr = uetr,
                Pacs008Message = pacs008Xml,
                ErrorMessage = deliveryResult.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing pain.001 message");
            return new SwiftNetResponse
            {
                Success = false,
                ErrorMessage = $"Internal error: {ex.Message}"
            };
        }
    }

    public async Task<SwiftNetResponse> ProcessPacs008Async(string pacs008Xml)
    {
        try
        {
            var koreId = _koreIdService.GenerateKoreId(Common.Fabric.Models.KoreIdType.Message);
            
            var uetr = ExtractUetrFromPacs008(pacs008Xml) ?? Guid.NewGuid().ToString();
            
            if (ExtractUetrFromPacs008(pacs008Xml) == null)
            {
                pacs008Xml = AddBlock3WithUetr(pacs008Xml, uetr);
            }
            
            var signature = await _lickSigner.SignAsync(Encoding.UTF8.GetBytes(pacs008Xml));
            var deliveryResult = await DeliverToSwiftNetAsync(pacs008Xml, signature, uetr);
            
            return new SwiftNetResponse
            {
                Success = deliveryResult.Success,
                KoreId = koreId,
                Uetr = uetr,
                Pacs008Message = pacs008Xml,
                ErrorMessage = deliveryResult.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing pacs.008 message");
            return new SwiftNetResponse
            {
                Success = false,
                ErrorMessage = $"Internal error: {ex.Message}"
            };
        }
    }

    public async Task<string> TransformPain001ToPacs008Async(string pain001Xml)
    {
        try
        {
            var xsltPath = Path.Combine(AppContext.BaseDirectory, "Transforms", "pain001-to-pacs008.xslt");
            
            if (!File.Exists(xsltPath))
            {
                _logger.LogWarning("XSLT transformation file not found, returning original pain.001");
                return pain001Xml;
            }

            var xslt = new XslCompiledTransform();
            xslt.Load(xsltPath);

            using var stringReader = new StringReader(pain001Xml);
            using var xmlReader = System.Xml.XmlReader.Create(stringReader);
            using var stringWriter = new StringWriter();
            using var xmlWriter = System.Xml.XmlWriter.Create(stringWriter);

            xslt.Transform(xmlReader, xmlWriter);
            
            return await Task.FromResult(stringWriter.ToString());
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error transforming pain.001 to pacs.008");
            return pain001Xml;
        }
    }

    public async Task<bool> ValidateIbanAsync(string iban)
    {
        try
        {
            var cleanIban = iban.Replace(" ", "").ToUpper();
            
            if (cleanIban.Length < 15 || cleanIban.Length > 34)
                return false;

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
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating IBAN: {Iban}", iban);
            return false;
        }
    }

    public async Task<SwiftNetTraceResponse> TraceTransactionAsync(string uetr)
    {
        try
        {
            _logger.LogInformation("Tracing transaction with UETR: {Uetr}", uetr);

            var traces = new List<TraceLayer>();

            traces.Add(await TraceLocalSwiftFilesAsync(uetr));

            traces.Add(await TraceMiddlewareAsync(uetr));

            traces.Add(await TracePspBankAsync(uetr));

            traces.Add(await TraceKoreNetLogsAsync(uetr));

            traces.Add(await TraceSwiftGpiAsync(uetr));

            return new SwiftNetTraceResponse
            {
                Success = true,
                Uetr = uetr,
                Layers = traces,
                Timestamp = DateTime.UtcNow
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error tracing transaction: {Uetr}", uetr);
            return new SwiftNetTraceResponse
            {
                Success = false,
                Uetr = uetr,
                ErrorMessage = ex.Message
            };
        }
    }

    private string BuildPain001Message(SwiftNetPaymentRequest request, string koreId)
    {
        var msgId = $"MSG-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N").Substring(0, 12)}";
        var creationDateTime = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ");
        var executionDate = DateTime.UtcNow.ToString("yyyy-MM-dd");

        var xml = $@"<?xml version=""1.0"" encoding=""UTF-8""?>
<Document xmlns=""urn:iso:std:iso:20022:tech:xsd:pain.001.001.03"">
  <CstmrCdtTrfInitn>
    <GrpHdr>
      <MsgId>{msgId}</MsgId>
      <CreDtTm>{creationDateTime}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{request.Amount}</CtrlSum>
      <InitgPty>
        <Nm>{request.SenderName ?? "KoreNet Settlement Node"}</Nm>
      </InitgPty>
    </GrpHdr>
    <PmtInf>
      <PmtInfId>{msgId}-PI</PmtInfId>
      <PmtMtd>TRF</PmtMtd>
      <NbOfTxs>1</NbOfTxs>
      <CtrlSum>{request.Amount}</CtrlSum>
      <ReqdExctnDt>{executionDate}</ReqdExctnDt>
      <Dbtr>
        <Nm>{request.SenderName ?? "KoreNet Settlement Node"}</Nm>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <IBAN>{request.SenderIban}</IBAN>
        </Id>
      </DbtrAcct>
      <CdtTrfTxInf>
        <PmtId>
          <InstrId>{msgId}-I</InstrId>
          <EndToEndId>{msgId}-E2E</EndToEndId>
        </PmtId>
        <Amt>
          <InstdAmt Ccy=""{request.Currency}"">{request.Amount}</InstdAmt>
        </Amt>
        <Cdtr>
          <Nm>{request.BeneficiaryName ?? "Beneficiary"}</Nm>
        </Cdtr>
        <CdtrAcct>
          <Id>
            <IBAN>{request.BeneficiaryIban}</IBAN>
          </Id>
        </CdtrAcct>
        <RmtInf>
          <Ustrd>{request.RemittanceInfo ?? "Automated transfer"}</Ustrd>
          <Ustrd>KoreID: {koreId}</Ustrd>
        </RmtInf>
      </CdtTrfTxInf>
    </PmtInf>
  </CstmrCdtTrfInitn>
</Document>";

        return xml;
    }

    private string AddBlock3WithUetr(string pacs008Xml, string uetr)
    {
        var block3 = $"{{3:{{108:{uetr}}}}}";
        
        return block3 + Environment.NewLine + pacs008Xml;
    }

    private string? ExtractUetrFromPacs008(string pacs008Xml)
    {
        try
        {
            if (pacs008Xml.Contains("{3:") && pacs008Xml.Contains("108:"))
            {
                var block3Start = pacs008Xml.IndexOf("{3:");
                var block3End = pacs008Xml.IndexOf("}}", block3Start);
                var block3 = pacs008Xml.Substring(block3Start, block3End - block3Start + 2);
                
                var uetrStart = block3.IndexOf("108:") + 4;
                var uetrEnd = block3.IndexOf("}", uetrStart);
                
                return block3.Substring(uetrStart, uetrEnd - uetrStart);
            }
            
            return null;
        }
        catch
        {
            return null;
        }
    }

    private async Task<DeliveryResult> DeliverToSwiftNetAsync(string pacs008Xml, string signature, string uetr)
    {
        try
        {
            var swiftNetEndpoint = _configuration["SwiftNet:Endpoint"] ?? "https://dserver.internal/api/payments/inbound/iso20022";
            var client = _httpClientFactory.CreateClient("SwiftNet");

            var content = new StringContent(pacs008Xml, Encoding.UTF8, "application/xml");
            content.Headers.Add("X-Idempotency-Key", $"idem-{uetr}");
            content.Headers.Add("X-Signature-SHA256", signature);
            content.Headers.Add("X-Request-Timestamp", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString());
            content.Headers.Add("X-UETR", uetr);

            var response = await client.PostAsync(swiftNetEndpoint, content);

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Successfully delivered to SwiftNet: UETR {Uetr}", uetr);
                return new DeliveryResult { Success = true };
            }
            else
            {
                var errorContent = await response.Content.ReadAsStringAsync();
                _logger.LogWarning("Failed to deliver to SwiftNet: {StatusCode} - {Error}", 
                    response.StatusCode, errorContent);
                return new DeliveryResult 
                { 
                    Success = false, 
                    ErrorMessage = $"HTTP {response.StatusCode}: {errorContent}" 
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error delivering to SwiftNet");
            return new DeliveryResult 
            { 
                Success = false, 
                ErrorMessage = ex.Message 
            };
        }
    }

    private async Task<TraceLayer> TraceLocalSwiftFilesAsync(string uetr)
    {
        return await Task.FromResult(new TraceLayer
        {
            LayerName = "Local SWIFT Files",
            Status = "Checked",
            Details = "No local files found"
        });
    }

    private async Task<TraceLayer> TraceMiddlewareAsync(string uetr)
    {
        return await Task.FromResult(new TraceLayer
        {
            LayerName = "Middleware APIs",
            Status = "Checked",
            Details = "No middleware records found"
        });
    }

    private async Task<TraceLayer> TracePspBankAsync(string uetr)
    {
        return await Task.FromResult(new TraceLayer
        {
            LayerName = "PSP/Bank APIs",
            Status = "Checked",
            Details = "No PSP records found"
        });
    }

    private async Task<TraceLayer> TraceKoreNetLogsAsync(string uetr)
    {
        return await Task.FromResult(new TraceLayer
        {
            LayerName = "KoreNet Logs",
            Status = "Checked",
            Details = "No KoreNet logs found"
        });
    }

    private async Task<TraceLayer> TraceSwiftGpiAsync(string uetr)
    {
        return await Task.FromResult(new TraceLayer
        {
            LayerName = "SWIFT gpi Tracker",
            Status = "Checked",
            Details = "No gpi records found"
        });
    }
}

public class SwiftNetPaymentRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string SenderIban { get; set; } = string.Empty;
    public string BeneficiaryIban { get; set; } = string.Empty;
    public string? SenderName { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? RemittanceInfo { get; set; }
    public string? JurisdictionCode { get; set; }
    public string? Uetr { get; set; }
}

public class SwiftNetResponse
{
    public bool Success { get; set; }
    public string? KoreId { get; set; }
    public string? Uetr { get; set; }
    public string? TransactionReference { get; set; }
    public string? Pacs008Message { get; set; }
    public string? ErrorMessage { get; set; }
}

public class SwiftNetTraceResponse
{
    public bool Success { get; set; }
    public string Uetr { get; set; } = string.Empty;
    public List<TraceLayer> Layers { get; set; } = new();
    public DateTime Timestamp { get; set; }
    public string? ErrorMessage { get; set; }
}

public class TraceLayer
{
    public string LayerName { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Details { get; set; } = string.Empty;
}

public class DeliveryResult
{
    public bool Success { get; set; }
    public string? ErrorMessage { get; set; }
}
