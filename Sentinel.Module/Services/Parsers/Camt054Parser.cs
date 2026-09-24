using System.Xml.Linq;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services.Parsers;

/// <summary>
/// Parser for camt.054 (Bank to Customer Debit Credit Notification) messages.
/// Extracts basic fields only - NON-BINDING, never drives state alone.
/// </summary>
public class Camt054Parser : BaseMessageParser
{
    private readonly ILogger<Camt054Parser> _logger;
    private static readonly XNamespace Ns = "urn:iso:std:iso:20022:tech:xsd:camt.054.001.02";

    public Camt054Parser(ILogger<Camt054Parser> logger)
    {
        _logger = logger;
    }

    public override IReadOnlyList<EvidenceType> SupportedTypes => new[] { EvidenceType.CAMT054 };

    public override ParsedEvidenceData Parse(byte[] payload, string? contentType)
    {
        var result = new ParsedEvidenceData
        {
            Parser = "CAMT054",
            ParsedAt = DateTime.UtcNow
        };

        try
        {
            var content = GetPayloadAsString(payload);
            var doc = XDocument.Parse(content);

            // Try to find the namespace from the document
            var root = doc.Root;
            XNamespace ns = Ns;
            if (root != null && root.Name.Namespace != XNamespace.None)
            {
                ns = root.Name.Namespace;
            }

            // Extract Group Header
            var grpHdr = doc.Descendants(ns + "GrpHdr").FirstOrDefault();
            if (grpHdr != null)
            {
                result.Fields["MessageId"] = grpHdr.Element(ns + "MsgId")?.Value ?? "";
                result.Fields["CreationDateTime"] = grpHdr.Element(ns + "CreDtTm")?.Value ?? "";
            }

            // Extract Notification
            var ntfctn = doc.Descendants(ns + "Ntfctn").FirstOrDefault();
            if (ntfctn != null)
            {
                result.Fields["NotificationId"] = ntfctn.Element(ns + "Id")?.Value ?? "";
                result.Fields["CreationDateTime"] = ntfctn.Element(ns + "CreDtTm")?.Value ?? "";

                // Account
                var acct = ntfctn.Element(ns + "Acct");
                if (acct != null)
                {
                    var iban = acct.Element(ns + "Id")?.Element(ns + "IBAN")?.Value;
                    var othr = acct.Element(ns + "Id")?.Element(ns + "Othr")?.Element(ns + "Id")?.Value;
                    result.Fields["AccountId"] = iban ?? othr ?? "";
                    result.Fields["Currency"] = acct.Element(ns + "Ccy")?.Value ?? "";
                }

                // Entries
                var entries = ntfctn.Elements(ns + "Ntry").ToList();
                var entryList = new List<object>();
                foreach (var ntry in entries)
                {
                    var amt = ntry.Element(ns + "Amt");
                    var cdtDbtInd = ntry.Element(ns + "CdtDbtInd")?.Value;
                    var sts = ntry.Element(ns + "Sts")?.Value;
                    var bookgDt = ntry.Element(ns + "BookgDt")?.Element(ns + "Dt")?.Value;
                    var valDt = ntry.Element(ns + "ValDt")?.Element(ns + "Dt")?.Value;
                    var acctSvcrRef = ntry.Element(ns + "AcctSvcrRef")?.Value;

                    // Transaction details
                    var ntryDtls = ntry.Element(ns + "NtryDtls");
                    var txDtls = ntryDtls?.Element(ns + "TxDtls");
                    string? endToEndId = null;
                    string? txId = null;
                    string? rmtInf = null;

                    if (txDtls != null)
                    {
                        var refs = txDtls.Element(ns + "Refs");
                        endToEndId = refs?.Element(ns + "EndToEndId")?.Value;
                        txId = refs?.Element(ns + "TxId")?.Value;
                        rmtInf = txDtls.Element(ns + "RmtInf")?.Element(ns + "Ustrd")?.Value;
                    }

                    entryList.Add(new
                    {
                        Amount = amt?.Value,
                        Currency = amt?.Attribute("Ccy")?.Value,
                        CreditDebit = cdtDbtInd,
                        Status = sts,
                        BookingDate = bookgDt,
                        ValueDate = valDt,
                        AccountServicerReference = acctSvcrRef,
                        EndToEndId = endToEndId,
                        TransactionId = txId,
                        RemittanceInformation = rmtInf
                    });
                }
                if (entryList.Count > 0)
                {
                    result.Fields["Entries"] = entryList;
                    result.Fields["EntryCount"] = entryList.Count;
                }
            }

            result.Success = true;
            _logger.LogDebug("Successfully parsed camt.054 message with {FieldCount} fields", result.Fields.Count);
        }
        catch (Exception ex)
        {
            result.Success = false;
            result.Error = ex.Message;
            _logger.LogWarning(ex, "Failed to parse camt.054 message");
        }

        return result;
    }
}
