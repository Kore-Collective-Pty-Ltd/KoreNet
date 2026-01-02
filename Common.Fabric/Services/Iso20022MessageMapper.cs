using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using System.Xml.Linq;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface IIso20022MessageMapper
    {
        Task<Iso20022Message> MapBitcoinToIso20022Async(BitcoinFiatBridgeRequest request);
        Task<string> GeneratePacs008XmlAsync(Iso20022Message message);
        Task<string> GeneratePacs002ConfirmationAsync(string originalMessageId, string uetr, string status);
        Task<BitcoinFiatBridgeRequest> ParseIso20022ToBitcoinAsync(string iso20022Xml);
        string EmbedBitcoinTxidInEndToEndId(string txid);
        string ExtractBitcoinTxidFromEndToEndId(string endToEndId);
    }

    public class Iso20022MessageMapper : IIso20022MessageMapper
    {
        private readonly ILogger<Iso20022MessageMapper> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;

        public Iso20022MessageMapper(
            ILogger<Iso20022MessageMapper> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
        }

        public async Task<Iso20022Message> MapBitcoinToIso20022Async(BitcoinFiatBridgeRequest request)
        {
            await _auditTrail.LogAsync("BitcoinToIso20022Mapping", new
            {
                txid = request.BitcoinTxId,
                amount = request.Amount,
                currency = request.Currency,
                senderAccount = request.SenderAccount,
                receiverAccount = request.ReceiverAccount
            });

            // PRODUCTION: UETR generation requires real SWIFT message service integration
            if (string.IsNullOrEmpty(request.Uetr))
            {
                throw new InvalidOperationException("UETR generation requires real SWIFT message service integration. No Guid.NewGuid() UETR generation allowed in production.");
            }
            var uetr = request.Uetr;

            var endToEndId = EmbedBitcoinTxidInEndToEndId(request.BitcoinTxId);
            // PRODUCTION: Instruction ID generation requires real SWIFT message service integration
            throw new InvalidOperationException("Instruction ID generation requires real SWIFT message service integration. No Random() instruction ID generation allowed in production.");
            var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            var message = new Iso20022Message
            {
                MessageType = "pacs.008.001.08",
                MessageId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 35),
                CreationDateTime = DateTime.UtcNow,
                Uetr = uetr,
                EndToEndId = endToEndId,
                InstructionId = instructionId,
                TransactionId = transactionId,
                Amount = request.Amount,
                Currency = request.Currency,
                BitcoinTxId = request.BitcoinTxId,
                SenderAccount = request.SenderAccount,
                SenderBic = request.SenderBic ?? "BTCNODEXXX",
                ReceiverAccount = request.ReceiverAccount,
                ReceiverBic = request.ReceiverBic ?? "FIATBANKXXX",
                RemittanceInformation = $"Bitcoin Bridge Transfer - TXID: {request.BitcoinTxId}",
                Bridge = "BTC-FIAT",
                SettlementMethod = request.SettlementMethod ?? "CLRG",
                SettlementDate = request.SettlementDate ?? DateTime.UtcNow.AddDays(0) // T+0
            };

            _logger.LogInformation(
                "Mapped Bitcoin transaction {TxId} to ISO 20022 message {MessageId} with UETR {Uetr}",
                request.BitcoinTxId, message.MessageId, message.Uetr);

            return message;
        }

        public async Task<string> GeneratePacs008XmlAsync(Iso20022Message message)
        {
            await _auditTrail.LogAsync("GeneratePacs008Xml", new
            {
                messageId = message.MessageId,
                uetr = message.Uetr,
                amount = message.Amount,
                currency = message.Currency
            });

            var ns = XNamespace.Get("urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08");
            
            var document = new XDocument(
                new XDeclaration("1.0", "UTF-8", null),
                new XElement(ns + "Document",
                    new XElement(ns + "FIToFICstmrCdtTrf",
                        new XElement(ns + "GrpHdr",
                            new XElement(ns + "MsgId", message.MessageId),
                            new XElement(ns + "CreDtTm", message.CreationDateTime.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")),
                            new XElement(ns + "NbOfTxs", "1"),
                            new XElement(ns + "SttlmInf",
                                new XElement(ns + "SttlmMtd", message.SettlementMethod)
                            ),
                            new XElement(ns + "PmtInstrXpryDtTm", message.SettlementDate.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"))
                        ),
                        new XElement(ns + "CdtTrfTxInf",
                            new XElement(ns + "PmtId",
                                new XElement(ns + "InstrId", message.InstructionId),
                                new XElement(ns + "EndToEndId", message.EndToEndId),
                                new XElement(ns + "TxId", message.TransactionId),
                                new XElement(ns + "UETR", message.Uetr)
                            ),
                            new XElement(ns + "IntrBkSttlmAmt",
                                new XAttribute("Ccy", message.Currency),
                                message.Amount.ToString("F2")
                            ),
                            new XElement(ns + "ChrgBr", "SLEV"),
                            new XElement(ns + "InstgAgt",
                                new XElement(ns + "FinInstnId",
                                    new XElement(ns + "BICFI", message.SenderBic),
                                    new XElement(ns + "Nm", "Bitcoin Node Bridge")
                                )
                            ),
                            new XElement(ns + "InstdAgt",
                                new XElement(ns + "FinInstnId",
                                    new XElement(ns + "BICFI", message.ReceiverBic),
                                    new XElement(ns + "Nm", "Fiat Bank")
                                )
                            ),
                            new XElement(ns + "Dbtr",
                                new XElement(ns + "Nm", "Bitcoin Sender"),
                                new XElement(ns + "Id",
                                    new XElement(ns + "OrgId",
                                        new XElement(ns + "Othr",
                                            new XElement(ns + "Id", message.SenderAccount)
                                        )
                                    )
                                )
                            ),
                            new XElement(ns + "DbtrAcct",
                                new XElement(ns + "Id",
                                    new XElement(ns + "Othr",
                                        new XElement(ns + "Id", message.SenderAccount)
                                    )
                                )
                            ),
                            new XElement(ns + "Cdtr",
                                new XElement(ns + "Nm", "Fiat Receiver")
                            ),
                            new XElement(ns + "CdtrAcct",
                                new XElement(ns + "Id",
                                    new XElement(ns + "Othr",
                                        new XElement(ns + "Id", message.ReceiverAccount)
                                    )
                                )
                            ),
                            new XElement(ns + "RmtInf",
                                new XElement(ns + "Ustrd", message.RemittanceInformation)
                            ),
                            new XElement(ns + "SplmtryData",
                                new XElement(ns + "PlcAndNm", "BitcoinBridgeData"),
                                new XElement(ns + "Envlp",
                                    new XElement("BridgeData",
                                        new XElement("BitcoinTxId", message.BitcoinTxId),
                                        new XElement("BridgeType", message.Bridge),
                                        new XElement("BlockchainNetwork", "Bitcoin"),
                                        new XElement("Timestamp", DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"))
                                    )
                                )
                            )
                        )
                    )
                )
            );

            var xml = document.ToString();

            _logger.LogInformation(
                "Generated PACS.008 XML for message {MessageId} with Bitcoin TXID {TxId}",
                message.MessageId, message.BitcoinTxId);

            return xml;
        }

        public async Task<string> GeneratePacs002ConfirmationAsync(string originalMessageId, string uetr, string status)
        {
            await _auditTrail.LogAsync("GeneratePacs002Confirmation", new
            {
                originalMessageId,
                uetr,
                status
            });

            var ns = XNamespace.Get("urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10");
            
            var document = new XDocument(
                new XDeclaration("1.0", "UTF-8", null),
                new XElement(ns + "Document",
                    new XElement(ns + "FIToFIPmtStsRpt",
                        new XElement(ns + "GrpHdr",
                            new XElement(ns + "MsgId", $"CONF-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 35)),
                            new XElement(ns + "CreDtTm", DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"))
                        ),
                        new XElement(ns + "TxInfAndSts",
                            new XElement(ns + "OrgnlInstrId", originalMessageId),
                            new XElement(ns + "OrgnlEndToEndId", uetr),
                            new XElement(ns + "TxSts", status),
                            new XElement(ns + "StsRsnInf",
                                new XElement(ns + "Rsn",
                                    new XElement(ns + "Cd", status == "ACCP" ? "G000" : "R001")
                                )
                            )
                        )
                    )
                )
            );

            return document.ToString();
        }

        public async Task<BitcoinFiatBridgeRequest> ParseIso20022ToBitcoinAsync(string iso20022Xml)
        {
            await _auditTrail.LogAsync("ParseIso20022ToBitcoin", new
            {
                xmlLength = iso20022Xml.Length
            });

            var doc = XDocument.Parse(iso20022Xml);
            var ns = doc.Root?.Name.Namespace ?? XNamespace.None;

            var cdtTrfTxInf = doc.Descendants(ns + "CdtTrfTxInf").FirstOrDefault();
            if (cdtTrfTxInf == null)
            {
                throw new InvalidOperationException("Invalid ISO 20022 message: CdtTrfTxInf not found");
            }

            var endToEndId = cdtTrfTxInf.Element(ns + "PmtId")?.Element(ns + "EndToEndId")?.Value ?? string.Empty;
            var bitcoinTxId = ExtractBitcoinTxidFromEndToEndId(endToEndId);

            var amount = decimal.Parse(cdtTrfTxInf.Element(ns + "IntrBkSttlmAmt")?.Value ?? "0");
            var currency = cdtTrfTxInf.Element(ns + "IntrBkSttlmAmt")?.Attribute("Ccy")?.Value ?? "USD";

            var senderAccount = cdtTrfTxInf.Element(ns + "DbtrAcct")?.Element(ns + "Id")?.Element(ns + "Othr")?.Element(ns + "Id")?.Value ?? string.Empty;
            var receiverAccount = cdtTrfTxInf.Element(ns + "CdtrAcct")?.Element(ns + "Id")?.Element(ns + "Othr")?.Element(ns + "Id")?.Value ?? string.Empty;

            var uetr = cdtTrfTxInf.Element(ns + "PmtId")?.Element(ns + "UETR")?.Value ?? string.Empty;

            var request = new BitcoinFiatBridgeRequest
            {
                BitcoinTxId = bitcoinTxId,
                Amount = (double)amount,
                Currency = currency,
                SenderAccount = senderAccount,
                ReceiverAccount = receiverAccount,
                Uetr = uetr
            };

            _logger.LogInformation(
                "Parsed ISO 20022 message to Bitcoin request with TXID {TxId}",
                bitcoinTxId);

            return request;
        }

        public string EmbedBitcoinTxidInEndToEndId(string txid)
        {
            var shortTxid = txid.Length > 16 ? txid.Substring(0, 16) : txid;
            return $"BTC-TXID-{shortTxid}";
        }

        public string ExtractBitcoinTxidFromEndToEndId(string endToEndId)
        {
            if (endToEndId.StartsWith("BTC-TXID-"))
            {
                return endToEndId.Substring(9); // Remove "BTC-TXID-" prefix
            }
            return endToEndId;
        }
    }

    public class BitcoinFiatBridgeRequest
    {
        public string BitcoinTxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        public string ReceiverAccount { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Bridge { get; set; } = "BTC-FIAT";
        public string SenderBic { get; set; } = string.Empty;
        public string ReceiverBic { get; set; } = string.Empty;
        public string SettlementMethod { get; set; } = "CLRG";
        public DateTime? SettlementDate { get; set; }
    }

    public class Iso20022Message
    {
        public string MessageType { get; set; } = string.Empty;
        public string MessageId { get; set; } = string.Empty;
        public DateTime CreationDateTime { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string EndToEndId { get; set; } = string.Empty;
        public string InstructionId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string BitcoinTxId { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        public string SenderBic { get; set; } = string.Empty;
        public string ReceiverAccount { get; set; } = string.Empty;
        public string ReceiverBic { get; set; } = string.Empty;
        public string RemittanceInformation { get; set; } = string.Empty;
        public string Bridge { get; set; } = "BTC-FIAT";
        public string SettlementMethod { get; set; } = "CLRG";
        public DateTime SettlementDate { get; set; }
    }
}
