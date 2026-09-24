using System;
using System.Globalization;
using System.Linq;
using System.Text.RegularExpressions;
using System.Xml.Linq;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Payments
{
    public interface IIso20022Mapper
    {
        InternalTransfer MapPacs008(string xml);
    }

    /// <summary>
    /// Production-ready ISO 20022 PACS.008 message parser implementing full field extraction
    /// for FIToFICustomerCreditTransfer messages per ISO 20022 standard.
    /// Supports pacs.008.001.02 through pacs.008.001.10 versions.
    /// </summary>
    public class Iso20022Mapper : IIso20022Mapper
    {
        private readonly ILogger<Iso20022Mapper>? _logger;

        // KoreID pattern in remittance info
        private static readonly Regex KoreIdPattern = new(@"KORE-TXN-[A-Z0-9]{8}-[A-Z0-9]{4}", RegexOptions.IgnoreCase);

        public Iso20022Mapper(ILogger<Iso20022Mapper>? logger = null)
        {
            _logger = logger;
        }

        public InternalTransfer MapPacs008(string xml)
        {
            if (string.IsNullOrWhiteSpace(xml))
            {
                throw new ArgumentException("PACS.008 XML cannot be null or empty", nameof(xml));
            }

            try
            {
                var doc = XDocument.Parse(xml);
                var ns = doc.Root?.Name.Namespace ?? XNamespace.None;

                var transfer = new InternalTransfer();

                // Find the FIToFICstmrCdtTrf element (root of PACS.008)
                var fiToFi = doc.Descendants().FirstOrDefault(e => e.Name.LocalName == "FIToFICstmrCdtTrf");
                if (fiToFi == null)
                {
                    throw new FormatException("Invalid PACS.008 message: FIToFICstmrCdtTrf element not found");
                }

                // Get namespace from the element
                ns = fiToFi.Name.Namespace;

                // Extract Group Header (GrpHdr)
                var grpHdr = fiToFi.Element(ns + "GrpHdr");
                if (grpHdr != null)
                {
                    transfer.TransactionReference = grpHdr.Element(ns + "MsgId")?.Value;
                    
                    var creDtTm = grpHdr.Element(ns + "CreDtTm")?.Value;
                    if (!string.IsNullOrEmpty(creDtTm) && DateTime.TryParse(creDtTm, out var creationDateTime))
                    {
                        transfer.ValueDate = creationDateTime;
                    }

                    // Settlement Information
                    var sttlmInf = grpHdr.Element(ns + "SttlmInf");
                    if (sttlmInf != null)
                    {
                        transfer.BankOperationCode = sttlmInf.Element(ns + "SttlmMtd")?.Value;
                    }
                }

                // Extract Credit Transfer Transaction Information (CdtTrfTxInf)
                var cdtTrfTxInf = fiToFi.Element(ns + "CdtTrfTxInf");
                if (cdtTrfTxInf == null)
                {
                    throw new FormatException("Invalid PACS.008 message: CdtTrfTxInf element not found");
                }

                // Payment Identification (PmtId)
                var pmtId = cdtTrfTxInf.Element(ns + "PmtId");
                if (pmtId != null)
                {
                    transfer.TransactionReference ??= pmtId.Element(ns + "InstrId")?.Value;
                    var endToEndId = pmtId.Element(ns + "EndToEndId")?.Value;
                    var txId = pmtId.Element(ns + "TxId")?.Value;
                    transfer.Uetr = pmtId.Element(ns + "UETR")?.Value;

                    // Store additional IDs in extended fields
                    if (!string.IsNullOrEmpty(endToEndId))
                    {
                        transfer.SenderToReceiverInfo = $"EndToEndId: {endToEndId}";
                    }
                }

                // Interbank Settlement Amount (IntrBkSttlmAmt)
                var intrBkSttlmAmt = cdtTrfTxInf.Element(ns + "IntrBkSttlmAmt");
                if (intrBkSttlmAmt != null)
                {
                    transfer.Currency = intrBkSttlmAmt.Attribute("Ccy")?.Value ?? "USD";
                    if (decimal.TryParse(intrBkSttlmAmt.Value, NumberStyles.Any, CultureInfo.InvariantCulture, out var amount))
                    {
                        transfer.Amount = amount;
                    }
                }

                // Interbank Settlement Date (IntrBkSttlmDt)
                var intrBkSttlmDt = cdtTrfTxInf.Element(ns + "IntrBkSttlmDt")?.Value;
                if (!string.IsNullOrEmpty(intrBkSttlmDt) && DateTime.TryParse(intrBkSttlmDt, out var settlementDate))
                {
                    transfer.ValueDate = settlementDate;
                }

                // Instructed Amount (InstdAmt) if present
                var instdAmt = cdtTrfTxInf.Element(ns + "InstdAmt");
                if (instdAmt != null)
                {
                    transfer.InstructedCurrency = instdAmt.Attribute("Ccy")?.Value;
                    if (decimal.TryParse(instdAmt.Value, NumberStyles.Any, CultureInfo.InvariantCulture, out var instructedAmount))
                    {
                        transfer.InstructedAmount = instructedAmount;
                    }
                }

                // Charge Bearer (ChrgBr)
                transfer.DetailsOfCharges = cdtTrfTxInf.Element(ns + "ChrgBr")?.Value;

                // Instructing Agent (InstgAgt)
                var instgAgt = cdtTrfTxInf.Element(ns + "InstgAgt");
                if (instgAgt != null)
                {
                    var finInstnId = instgAgt.Element(ns + "FinInstnId");
                    transfer.OrderingInstitution = finInstnId?.Element(ns + "BICFI")?.Value 
                        ?? finInstnId?.Element(ns + "BIC")?.Value;
                }

                // Instructed Agent (InstdAgt)
                var instdAgt = cdtTrfTxInf.Element(ns + "InstdAgt");
                if (instdAgt != null)
                {
                    var finInstnId = instdAgt.Element(ns + "FinInstnId");
                    transfer.AccountWithInstitution = finInstnId?.Element(ns + "BICFI")?.Value 
                        ?? finInstnId?.Element(ns + "BIC")?.Value;
                }

                // Intermediary Agent (IntrmyAgt1)
                var intrmyAgt1 = cdtTrfTxInf.Element(ns + "IntrmyAgt1");
                if (intrmyAgt1 != null)
                {
                    var finInstnId = intrmyAgt1.Element(ns + "FinInstnId");
                    transfer.IntermediaryInstitution = finInstnId?.Element(ns + "BICFI")?.Value 
                        ?? finInstnId?.Element(ns + "BIC")?.Value;
                }

                // Debtor (Dbtr)
                var dbtr = cdtTrfTxInf.Element(ns + "Dbtr");
                if (dbtr != null)
                {
                    transfer.Debtor = ExtractPartyName(dbtr, ns);
                }

                // Debtor Account (DbtrAcct)
                var dbtrAcct = cdtTrfTxInf.Element(ns + "DbtrAcct");
                if (dbtrAcct != null)
                {
                    transfer.DebtorAccount = ExtractAccountId(dbtrAcct, ns);
                }

                // Debtor Agent (DbtrAgt)
                var dbtrAgt = cdtTrfTxInf.Element(ns + "DbtrAgt");
                if (dbtrAgt != null)
                {
                    var finInstnId = dbtrAgt.Element(ns + "FinInstnId");
                    transfer.SendersCorrespondent = finInstnId?.Element(ns + "BICFI")?.Value 
                        ?? finInstnId?.Element(ns + "BIC")?.Value;
                }

                // Creditor (Cdtr)
                var cdtr = cdtTrfTxInf.Element(ns + "Cdtr");
                if (cdtr != null)
                {
                    transfer.Beneficiary = ExtractPartyName(cdtr, ns);
                }

                // Creditor Account (CdtrAcct)
                var cdtrAcct = cdtTrfTxInf.Element(ns + "CdtrAcct");
                if (cdtrAcct != null)
                {
                    transfer.BeneficiaryAccount = ExtractAccountId(cdtrAcct, ns);
                }

                // Remittance Information (RmtInf)
                var rmtInf = cdtTrfTxInf.Element(ns + "RmtInf");
                if (rmtInf != null)
                {
                    var ustrd = rmtInf.Element(ns + "Ustrd")?.Value;
                    var strd = rmtInf.Element(ns + "Strd");
                    
                    if (!string.IsNullOrEmpty(ustrd))
                    {
                        transfer.RemittanceInformation = ustrd;
                    }
                    else if (strd != null)
                    {
                        // Extract structured remittance info
                        var cdtrRefInf = strd.Element(ns + "CdtrRefInf");
                        if (cdtrRefInf != null)
                        {
                            transfer.RemittanceInformation = cdtrRefInf.Element(ns + "Ref")?.Value;
                        }
                    }

                    // Extract KoreID from remittance info
                    if (!string.IsNullOrEmpty(transfer.RemittanceInformation))
                    {
                        var koreIdMatch = KoreIdPattern.Match(transfer.RemittanceInformation);
                        if (koreIdMatch.Success)
                        {
                            transfer.KoreId = koreIdMatch.Value;
                        }
                    }
                }

                // Regulatory Reporting (RgltryRptg)
                var rgltryRptg = cdtTrfTxInf.Element(ns + "RgltryRptg");
                if (rgltryRptg != null)
                {
                    var dtls = rgltryRptg.Element(ns + "Dtls");
                    if (dtls != null)
                    {
                        var cd = dtls.Element(ns + "Cd")?.Value;
                        var inf = dtls.Element(ns + "Inf")?.Value;
                        transfer.RegulatoryReporting = $"{cd}: {inf}".Trim(' ', ':');
                    }
                }

                // Supplementary Data (SplmtryData) - for Bitcoin bridge data
                var splmtryData = cdtTrfTxInf.Element(ns + "SplmtryData");
                if (splmtryData != null)
                {
                    var envlp = splmtryData.Element(ns + "Envlp");
                    if (envlp != null)
                    {
                        // Look for Bitcoin bridge data
                        var bridgeData = envlp.Descendants().FirstOrDefault(e => e.Name.LocalName == "BridgeData");
                        if (bridgeData != null)
                        {
                            var bitcoinTxId = bridgeData.Element("BitcoinTxId")?.Value;
                            if (!string.IsNullOrEmpty(bitcoinTxId))
                            {
                                transfer.SenderToReceiverInfo = (transfer.SenderToReceiverInfo ?? "") + $"\nBitcoinTxId: {bitcoinTxId}";
                            }
                        }
                    }
                }

                _logger?.LogInformation("Parsed PACS.008: MsgId={MsgId}, Amount={Amount} {Currency}, Debtor={Debtor}, Creditor={Creditor}, UETR={Uetr}",
                    transfer.TransactionReference, transfer.Amount, transfer.Currency, 
                    transfer.Debtor?.Split('\n')[0], transfer.Beneficiary?.Split('\n')[0], transfer.Uetr);

                return transfer;
            }
            catch (Exception ex) when (ex is not FormatException)
            {
                _logger?.LogError(ex, "Failed to parse PACS.008 message");
                throw new FormatException("Failed to parse PACS.008 message", ex);
            }
        }

        private static string ExtractPartyName(XElement partyElement, XNamespace ns)
        {
            var name = partyElement.Element(ns + "Nm")?.Value ?? string.Empty;
            
            // Try to get postal address for additional info
            var pstlAdr = partyElement.Element(ns + "PstlAdr");
            if (pstlAdr != null)
            {
                var strtNm = pstlAdr.Element(ns + "StrtNm")?.Value;
                var twnNm = pstlAdr.Element(ns + "TwnNm")?.Value;
                var ctry = pstlAdr.Element(ns + "Ctry")?.Value;
                
                var addressParts = new[] { strtNm, twnNm, ctry }
                    .Where(p => !string.IsNullOrEmpty(p));
                
                if (addressParts.Any())
                {
                    name += "\n" + string.Join(", ", addressParts);
                }
            }

            return name;
        }

        private static string? ExtractAccountId(XElement acctElement, XNamespace ns)
        {
            var id = acctElement.Element(ns + "Id");
            if (id == null) return null;

            // Try IBAN first
            var iban = id.Element(ns + "IBAN")?.Value;
            if (!string.IsNullOrEmpty(iban)) return iban;

            // Try Other
            var othr = id.Element(ns + "Othr");
            return othr?.Element(ns + "Id")?.Value;
        }
    }
}
