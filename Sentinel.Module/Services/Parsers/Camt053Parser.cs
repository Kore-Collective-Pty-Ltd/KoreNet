using System.Xml.Linq;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services.Parsers;

/// <summary>
/// Parser for camt.053 (Bank to Customer Statement) messages.
/// Extracts basic fields only - NON-BINDING, never drives state alone.
/// </summary>
public class Camt053Parser : BaseMessageParser
{
    private readonly ILogger<Camt053Parser> _logger;
    private static readonly XNamespace Ns = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.02";

    public Camt053Parser(ILogger<Camt053Parser> logger)
    {
        _logger = logger;
    }

    public override IReadOnlyList<EvidenceType> SupportedTypes => new[] { EvidenceType.CAMT053 };

    public override ParsedEvidenceData Parse(byte[] payload, string? contentType)
    {
        var result = new ParsedEvidenceData
        {
            Parser = "CAMT053",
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

            // Extract Statement
            var stmt = doc.Descendants(ns + "Stmt").FirstOrDefault();
            if (stmt != null)
            {
                result.Fields["StatementId"] = stmt.Element(ns + "Id")?.Value ?? "";
                result.Fields["ElectronicSequenceNumber"] = stmt.Element(ns + "ElctrncSeqNb")?.Value ?? "";
                result.Fields["CreationDateTime"] = stmt.Element(ns + "CreDtTm")?.Value ?? "";

                // Account
                var acct = stmt.Element(ns + "Acct");
                if (acct != null)
                {
                    var iban = acct.Element(ns + "Id")?.Element(ns + "IBAN")?.Value;
                    var othr = acct.Element(ns + "Id")?.Element(ns + "Othr")?.Element(ns + "Id")?.Value;
                    result.Fields["AccountId"] = iban ?? othr ?? "";
                    result.Fields["Currency"] = acct.Element(ns + "Ccy")?.Value ?? "";
                }

                // Balances
                var balances = stmt.Elements(ns + "Bal").ToList();
                var balanceList = new List<object>();
                foreach (var bal in balances)
                {
                    var tp = bal.Element(ns + "Tp")?.Element(ns + "CdOrPrtry")?.Element(ns + "Cd")?.Value;
                    var amt = bal.Element(ns + "Amt");
                    var dt = bal.Element(ns + "Dt")?.Element(ns + "Dt")?.Value;

                    balanceList.Add(new
                    {
                        Type = tp,
                        Amount = amt?.Value,
                        Currency = amt?.Attribute("Ccy")?.Value,
                        Date = dt
                    });
                }
                if (balanceList.Count > 0)
                {
                    result.Fields["Balances"] = balanceList;
                }

                // Entries
                var entries = stmt.Elements(ns + "Ntry").ToList();
                var entryList = new List<object>();
                foreach (var ntry in entries)
                {
                    var amt = ntry.Element(ns + "Amt");
                    var cdtDbtInd = ntry.Element(ns + "CdtDbtInd")?.Value;
                    var sts = ntry.Element(ns + "Sts")?.Value;
                    var bookgDt = ntry.Element(ns + "BookgDt")?.Element(ns + "Dt")?.Value;
                    var valDt = ntry.Element(ns + "ValDt")?.Element(ns + "Dt")?.Value;
                    var acctSvcrRef = ntry.Element(ns + "AcctSvcrRef")?.Value;

                    entryList.Add(new
                    {
                        Amount = amt?.Value,
                        Currency = amt?.Attribute("Ccy")?.Value,
                        CreditDebit = cdtDbtInd,
                        Status = sts,
                        BookingDate = bookgDt,
                        ValueDate = valDt,
                        AccountServicerReference = acctSvcrRef
                    });
                }
                if (entryList.Count > 0)
                {
                    result.Fields["Entries"] = entryList;
                    result.Fields["EntryCount"] = entryList.Count;
                }
            }

            result.Success = true;
            _logger.LogDebug("Successfully parsed camt.053 message with {FieldCount} fields", result.Fields.Count);
        }
        catch (Exception ex)
        {
            result.Success = false;
            result.Error = ex.Message;
            _logger.LogWarning(ex, "Failed to parse camt.053 message");
        }

        return result;
    }
}
