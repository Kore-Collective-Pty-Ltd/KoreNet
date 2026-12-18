using System;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using System.Xml;
using System.Xml.Serialization;
using KoreISO20022.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreISO20022.Module.Services;

public interface IISO20022MappingService
{
    Task<string> MapJsonToISO20022Async(string jsonPayload, string messageType);
    Task<BitcoinSwiftBridgeRequest> MapISO20022ToJsonAsync(string isoXml);
    Task<bool> ValidateISO20022MessageAsync(string isoXml, string messageType);
    Task<string> GeneratePACS008FromBitcoinTxAsync(string txid, string uetr, decimal amount, string currency, string senderAccount, string receiverAccount);
    Task<string> GeneratePACS002AckAsync(string originalUetr, string originalInstrId, string status);
}

public class ISO20022MappingService : IISO20022MappingService
{
    private readonly ILogger<ISO20022MappingService> _logger;
    private readonly IKoreIdService _koreIdService;
    private readonly IAuditTrail _auditTrail;
    private readonly IConfiguration _configuration;

    public ISO20022MappingService(
        ILogger<ISO20022MappingService> logger,
        IKoreIdService koreIdService,
        IAuditTrail auditTrail,
        IConfiguration configuration)
    {
        _logger = logger;
        _koreIdService = koreIdService;
        _auditTrail = auditTrail;
        _configuration = configuration;
    }

    public async Task<string> MapJsonToISO20022Async(string jsonPayload, string messageType)
    {
        try
        {
            _logger.LogInformation("Mapping JSON to ISO 20022 message type: {MessageType}", messageType);

            var bridgeRequest = JsonSerializer.Deserialize<BitcoinSwiftBridgeRequest>(jsonPayload);
            if (bridgeRequest == null)
            {
                throw new ArgumentException("Invalid JSON payload");
            }

            await _auditTrail.LogAsync("ISO20022JsonMapping", new
            {
                MessageType = messageType,
                Txid = bridgeRequest.Txid,
                Uetr = bridgeRequest.Uetr,
                Amount = bridgeRequest.Amount,
                Currency = bridgeRequest.Currency
            });

            return messageType.ToLower() switch
            {
                "pacs.008" => await GeneratePACS008FromBitcoinTxAsync(
                    bridgeRequest.Txid,
                    bridgeRequest.Uetr,
                    bridgeRequest.Amount,
                    bridgeRequest.Currency,
                    bridgeRequest.SenderAccount,
                    bridgeRequest.ReceiverAccount),
                "pacs.002" => await GeneratePACS002AckAsync(
                    bridgeRequest.Uetr,
                    bridgeRequest.Txid,
                    "ACCP"),
                _ => throw new ArgumentException($"Unsupported message type: {messageType}")
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error mapping JSON to ISO 20022");
            throw;
        }
    }

    public async Task<BitcoinSwiftBridgeRequest> MapISO20022ToJsonAsync(string isoXml)
    {
        try
        {
            _logger.LogInformation("Mapping ISO 20022 XML to JSON");

            var xmlDoc = new XmlDocument();
            xmlDoc.LoadXml(isoXml);

            var endToEndId = ExtractXmlValue(xmlDoc, "//EndToEndId");
            var uetr = ExtractXmlValue(xmlDoc, "//UETR");
            var amount = decimal.Parse(ExtractXmlValue(xmlDoc, "//IntrBkSttlmAmt") ?? "0");
            var currency = ExtractXmlAttribute(xmlDoc, "//IntrBkSttlmAmt", "Ccy") ?? "USD";
            var senderAccount = ExtractXmlValue(xmlDoc, "//DbtrAcct/Id/Othr/Id");
            var receiverAccount = ExtractXmlValue(xmlDoc, "//CdtrAcct/Id/Othr/Id");

            var txid = endToEndId?.StartsWith("BTC-TXID-") == true 
                ? endToEndId.Substring(9) 
                : string.Empty;

            var bridgeRequest = new BitcoinSwiftBridgeRequest
            {
                Txid = txid,
                Uetr = uetr ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                SenderAccount = senderAccount ?? string.Empty,
                ReceiverAccount = receiverAccount ?? string.Empty,
                Amount = amount,
                Currency = currency,
                Bridge = "BTC-FIAT"
            };

            await _auditTrail.LogAsync("ISO20022XmlMapping", new
            {
                Txid = bridgeRequest.Txid,
                Uetr = bridgeRequest.Uetr,
                Amount = bridgeRequest.Amount,
                Currency = bridgeRequest.Currency
            });

            return bridgeRequest;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error mapping ISO 20022 to JSON");
            throw;
        }
    }

    public async Task<bool> ValidateISO20022MessageAsync(string isoXml, string messageType)
    {
        try
        {
            _logger.LogInformation("Validating ISO 20022 message: {MessageType}", messageType);

            if (string.IsNullOrEmpty(isoXml))
            {
                return false;
            }

            var xmlDoc = new XmlDocument();
            xmlDoc.LoadXml(isoXml);

            var isValid = messageType.ToLower() switch
            {
                "pacs.008" => ValidatePACS008(xmlDoc),
                "pacs.002" => ValidatePACS002(xmlDoc),
                _ => false
            };

            await _auditTrail.LogAsync("ISO20022Validation", new
            {
                MessageType = messageType,
                IsValid = isValid
            });

            return isValid;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating ISO 20022 message");
            return false;
        }
    }

    public async Task<string> GeneratePACS008FromBitcoinTxAsync(
        string txid, 
        string uetr, 
        decimal amount, 
        string currency,
        string senderAccount,
        string receiverAccount)
    {
        try
        {
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var msgId = $"PACS008-{DateTime.UtcNow:yyyyMMddHHmmss}-{koreId.Substring(0, 8)}";
            var instrId = $"UETR-{uetr}";
            var endToEndId = $"BTC-TXID-{txid}";

            var pacs008 = new PACS008Message
            {
                GrpHdr = new GroupHeader
                {
                    MsgId = msgId,
                    CreDtTm = DateTime.UtcNow,
                    NbOfTxs = "1",
                    SttlmInf = new SettlementInformation
                    {
                        SttlmMtd = "CLRG"
                    }
                },
                CdtTrfTxInf = new CreditTransferTransactionInformation
                {
                    PmtId = new PaymentIdentification
                    {
                        InstrId = instrId,
                        EndToEndId = endToEndId,
                        TxId = koreId,
                        UETR = uetr
                    },
                    IntrBkSttlmAmt = new ActiveCurrencyAndAmount
                    {
                        Ccy = currency,
                        Value = amount
                    },
                    InstgAgt = new BranchAndFinancialInstitutionIdentification
                    {
                        FinInstnId = new FinancialInstitutionIdentification
                        {
                            BICFI = "BTCNODE",
                            Nm = "Bitcoin Network Bridge"
                        }
                    },
                    InstdAgt = new BranchAndFinancialInstitutionIdentification
                    {
                        FinInstnId = new FinancialInstitutionIdentification
                        {
                            BICFI = "FIATBANK",
                            Nm = "SWIFT Settlement Bank"
                        }
                    },
                    Dbtr = new PartyIdentification
                    {
                        Nm = "Bitcoin Sender",
                        PstlAdr = new PostalAddress
                        {
                            Ctry = "XX",
                            AdrLine = new List<string> { senderAccount }
                        }
                    },
                    DbtrAcct = new CashAccount
                    {
                        Id = new AccountIdentification2
                        {
                            Othr = new OtherIdentification
                            {
                                Id = senderAccount,
                                SchmeNm = new SchemeName { Cd = "BBAN" }
                            }
                        }
                    },
                    Cdtr = new PartyIdentification
                    {
                        Nm = "SWIFT Receiver",
                        PstlAdr = new PostalAddress
                        {
                            Ctry = "XX",
                            AdrLine = new List<string> { receiverAccount }
                        }
                    },
                    CdtrAcct = new CashAccount
                    {
                        Id = new AccountIdentification2
                        {
                            Othr = new OtherIdentification
                            {
                                Id = receiverAccount,
                                SchmeNm = new SchemeName { Cd = "IBAN" }
                            }
                        }
                    },
                    RmtInf = new RemittanceInformation
                    {
                        Ustrd = new List<string>
                        {
                            $"Bitcoin to SWIFT Bridge Transfer",
                            $"BTC TXID: {txid}",
                            $"UETR: {uetr}",
                            $"KoreID: {koreId}"
                        }
                    }
                }
            };

            var xml = SerializeToXml(pacs008);

            await _auditTrail.LogAsync("PACS008Generated", new
            {
                MsgId = msgId,
                Txid = txid,
                Uetr = uetr,
                KoreId = koreId,
                Amount = amount,
                Currency = currency
            });

            return xml;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating PACS.008 message");
            throw;
        }
    }

    public async Task<string> GeneratePACS002AckAsync(string originalUetr, string originalInstrId, string status)
    {
        try
        {
            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Message);
            var msgId = $"PACS002-{DateTime.UtcNow:yyyyMMddHHmmss}-{koreId.Substring(0, 8)}";

            var pacs002 = new PACS002Message
            {
                GrpHdr = new GroupHeader
                {
                    MsgId = msgId,
                    CreDtTm = DateTime.UtcNow,
                    NbOfTxs = "1"
                },
                TxInfAndSts = new TransactionInformationAndStatus
                {
                    StsId = koreId,
                    OrgnlInstrId = originalInstrId,
                    OrgnlEndToEndId = originalUetr,
                    TxSts = status,
                    StsRsnInf = new StatusReasonInformation
                    {
                        Rsn = new Reason
                        {
                            Cd = status == "ACCP" ? "AC01" : "RJCT"
                        }
                    }
                }
            };

            var xml = SerializeToXml(pacs002);

            await _auditTrail.LogAsync("PACS002Generated", new
            {
                MsgId = msgId,
                OriginalUetr = originalUetr,
                OriginalInstrId = originalInstrId,
                Status = status,
                KoreId = koreId
            });

            return xml;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating PACS.002 message");
            throw;
        }
    }

    private string SerializeToXml<T>(T obj)
    {
        var serializer = new XmlSerializer(typeof(T));
        var settings = new XmlWriterSettings
        {
            Indent = true,
            OmitXmlDeclaration = false,
            Encoding = Encoding.UTF8
        };

        using var stringWriter = new StringWriter();
        using var xmlWriter = XmlWriter.Create(stringWriter, settings);
        serializer.Serialize(xmlWriter, obj);
        return stringWriter.ToString();
    }

    private string? ExtractXmlValue(XmlDocument doc, string xpath)
    {
        var node = doc.SelectSingleNode(xpath);
        return node?.InnerText;
    }

    private string? ExtractXmlAttribute(XmlDocument doc, string xpath, string attributeName)
    {
        var node = doc.SelectSingleNode(xpath);
        return node?.Attributes?[attributeName]?.Value;
    }

    private bool ValidatePACS008(XmlDocument doc)
    {
        var requiredFields = new[]
        {
            "//MsgId",
            "//CreDtTm",
            "//EndToEndId",
            "//IntrBkSttlmAmt",
            "//InstgAgt",
            "//InstdAgt"
        };

        foreach (var field in requiredFields)
        {
            if (doc.SelectSingleNode(field) == null)
            {
                _logger.LogWarning("Missing required field in PACS.008: {Field}", field);
                return false;
            }
        }

        return true;
    }

    private bool ValidatePACS002(XmlDocument doc)
    {
        var requiredFields = new[]
        {
            "//MsgId",
            "//CreDtTm",
            "//OrgnlInstrId",
            "//TxSts"
        };

        foreach (var field in requiredFields)
        {
            if (doc.SelectSingleNode(field) == null)
            {
                _logger.LogWarning("Missing required field in PACS.002: {Field}", field);
                return false;
            }
        }

        return true;
    }
}
