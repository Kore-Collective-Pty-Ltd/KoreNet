using System.Text.RegularExpressions;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services.Parsers;

/// <summary>
/// Parser for MT950 (Statement Message) messages.
/// Extracts basic fields only - NON-BINDING, never drives state alone.
/// </summary>
public class Mt950Parser : BaseMessageParser
{
    private readonly ILogger<Mt950Parser> _logger;

    public Mt950Parser(ILogger<Mt950Parser> logger)
    {
        _logger = logger;
    }

    public override IReadOnlyList<EvidenceType> SupportedTypes => new[] { EvidenceType.MT950 };

    public override ParsedEvidenceData Parse(byte[] payload, string? contentType)
    {
        var result = new ParsedEvidenceData
        {
            Parser = "MT950",
            ParsedAt = DateTime.UtcNow
        };

        try
        {
            var content = GetPayloadAsString(payload);

            // Extract basic fields from MT950
            // Tag 20: Transaction Reference Number
            var trnMatch = Regex.Match(content, @":20:([^\r\n]+)");
            if (trnMatch.Success)
            {
                result.Fields["TransactionReference"] = trnMatch.Groups[1].Value.Trim();
            }

            // Tag 25: Account Identification
            var accountMatch = Regex.Match(content, @":25:([^\r\n]+)");
            if (accountMatch.Success)
            {
                result.Fields["AccountIdentification"] = accountMatch.Groups[1].Value.Trim();
            }

            // Tag 28C: Statement Number/Sequence Number
            var stmtNumMatch = Regex.Match(content, @":28C:([^\r\n]+)");
            if (stmtNumMatch.Success)
            {
                result.Fields["StatementNumber"] = stmtNumMatch.Groups[1].Value.Trim();
            }

            // Tag 60F: Opening Balance (First)
            var openingMatch = Regex.Match(content, @":60F:([CD])(\d{6})([A-Z]{3})([0-9,\.]+)");
            if (openingMatch.Success)
            {
                result.Fields["OpeningBalanceType"] = openingMatch.Groups[1].Value == "C" ? "Credit" : "Debit";
                result.Fields["OpeningBalanceDate"] = openingMatch.Groups[2].Value;
                result.Fields["OpeningBalanceCurrency"] = openingMatch.Groups[3].Value;
                result.Fields["OpeningBalanceAmount"] = openingMatch.Groups[4].Value.Replace(",", ".");
            }

            // Tag 62F: Closing Balance (Booked Funds)
            var closingMatch = Regex.Match(content, @":62F:([CD])(\d{6})([A-Z]{3})([0-9,\.]+)");
            if (closingMatch.Success)
            {
                result.Fields["ClosingBalanceType"] = closingMatch.Groups[1].Value == "C" ? "Credit" : "Debit";
                result.Fields["ClosingBalanceDate"] = closingMatch.Groups[2].Value;
                result.Fields["ClosingBalanceCurrency"] = closingMatch.Groups[3].Value;
                result.Fields["ClosingBalanceAmount"] = closingMatch.Groups[4].Value.Replace(",", ".");
            }

            // Tag 61: Statement Line (extract all)
            var statementLines = Regex.Matches(content, @":61:(\d{6})(\d{4})?([CD])([A-Z]?)([0-9,\.]+)([A-Z]{4})([^\r\n]+)");
            var lines = new List<object>();
            foreach (Match match in statementLines)
            {
                lines.Add(new
                {
                    ValueDate = match.Groups[1].Value,
                    EntryDate = match.Groups[2].Value,
                    DebitCredit = match.Groups[3].Value == "C" ? "Credit" : "Debit",
                    FundsCode = match.Groups[4].Value,
                    Amount = match.Groups[5].Value.Replace(",", "."),
                    TransactionType = match.Groups[6].Value,
                    Reference = match.Groups[7].Value.Trim()
                });
            }
            if (lines.Count > 0)
            {
                result.Fields["StatementLines"] = lines;
                result.Fields["StatementLineCount"] = lines.Count;
            }

            result.Success = true;
            _logger.LogDebug("Successfully parsed MT950 message with {FieldCount} fields", result.Fields.Count);
        }
        catch (Exception ex)
        {
            result.Success = false;
            result.Error = ex.Message;
            _logger.LogWarning(ex, "Failed to parse MT950 message");
        }

        return result;
    }
}
