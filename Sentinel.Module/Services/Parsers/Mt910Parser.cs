using System.Text.RegularExpressions;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services.Parsers;

/// <summary>
/// Parser for MT910 (Confirmation of Credit) messages.
/// Extracts basic fields only - NON-BINDING, never drives state alone.
/// </summary>
public class Mt910Parser : BaseMessageParser
{
    private readonly ILogger<Mt910Parser> _logger;

    public Mt910Parser(ILogger<Mt910Parser> logger)
    {
        _logger = logger;
    }

    public override IReadOnlyList<EvidenceType> SupportedTypes => new[] { EvidenceType.MT910 };

    public override ParsedEvidenceData Parse(byte[] payload, string? contentType)
    {
        var result = new ParsedEvidenceData
        {
            Parser = "MT910",
            ParsedAt = DateTime.UtcNow
        };

        try
        {
            var content = GetPayloadAsString(payload);

            // Extract basic fields from MT910
            // Tag 20: Transaction Reference Number
            var trnMatch = Regex.Match(content, @":20:([^\r\n]+)");
            if (trnMatch.Success)
            {
                result.Fields["TransactionReference"] = trnMatch.Groups[1].Value.Trim();
            }

            // Tag 21: Related Reference
            var relRefMatch = Regex.Match(content, @":21:([^\r\n]+)");
            if (relRefMatch.Success)
            {
                result.Fields["RelatedReference"] = relRefMatch.Groups[1].Value.Trim();
            }

            // Tag 25: Account Identification
            var accountMatch = Regex.Match(content, @":25:([^\r\n]+)");
            if (accountMatch.Success)
            {
                result.Fields["AccountIdentification"] = accountMatch.Groups[1].Value.Trim();
            }

            // Tag 32A: Value Date, Currency Code, Amount
            var valueMatch = Regex.Match(content, @":32A:(\d{6})([A-Z]{3})([0-9,\.]+)");
            if (valueMatch.Success)
            {
                result.Fields["ValueDate"] = valueMatch.Groups[1].Value;
                result.Fields["Currency"] = valueMatch.Groups[2].Value;
                result.Fields["Amount"] = valueMatch.Groups[3].Value.Replace(",", ".");
            }

            // Tag 50: Ordering Customer
            var orderingMatch = Regex.Match(content, @":50[AFK]?:([^\r\n]+(?:\r?\n[^\r\n:]+)*)", RegexOptions.Multiline);
            if (orderingMatch.Success)
            {
                result.Fields["OrderingCustomer"] = orderingMatch.Groups[1].Value.Trim();
            }

            // Tag 52: Ordering Institution
            var orderingInstMatch = Regex.Match(content, @":52[AD]?:([^\r\n]+(?:\r?\n[^\r\n:]+)*)", RegexOptions.Multiline);
            if (orderingInstMatch.Success)
            {
                result.Fields["OrderingInstitution"] = orderingInstMatch.Groups[1].Value.Trim();
            }

            // Tag 72: Sender to Receiver Information
            var senderInfoMatch = Regex.Match(content, @":72:([^\r\n]+(?:\r?\n[^\r\n:]+)*)", RegexOptions.Multiline);
            if (senderInfoMatch.Success)
            {
                result.Fields["SenderToReceiverInfo"] = senderInfoMatch.Groups[1].Value.Trim();
            }

            result.Success = true;
            _logger.LogDebug("Successfully parsed MT910 message with {FieldCount} fields", result.Fields.Count);
        }
        catch (Exception ex)
        {
            result.Success = false;
            result.Error = ex.Message;
            _logger.LogWarning(ex, "Failed to parse MT910 message");
        }

        return result;
    }
}
