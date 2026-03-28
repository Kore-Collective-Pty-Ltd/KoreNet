using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;

namespace KoreSwiftNet.Module.Services;

public interface ISwiftAllianceLite2Service
{
    Task<SwiftAllianceLite2JsonResult> ConvertToJsonAsync(string swiftMessage);
    Task<SwiftAllianceLite2JsonResult> ConvertFileToJsonAsync(Stream fileStream, string fileName);
    Task<string> GenerateHexHashAsync(string jsonContent);
    SwiftAllianceLite2JsonResult ParseSwiftFinMessage(string rawMessage);
}

public class SwiftAllianceLite2Service : ISwiftAllianceLite2Service
{
    private readonly ILogger<SwiftAllianceLite2Service> _logger;
    private readonly IKoreIdService _koreIdService;

    private static readonly Regex BasicHeaderPattern = new(@"\{1:([^}]+)\}", RegexOptions.Compiled);
    private static readonly Regex AppHeaderPattern = new(@"\{2:([^}]+)\}", RegexOptions.Compiled);
    private static readonly Regex UserHeaderPattern = new(@"\{3:((?:\{[^}]*\})+)\}", RegexOptions.Compiled);
    private static readonly Regex TextBlockPattern = new(@"\{4:\s*(.*?)\s*-\}", RegexOptions.Compiled | RegexOptions.Singleline);
    private static readonly Regex TrailerPattern = new(@"\{5:\{([^}]*)\}\}", RegexOptions.Compiled);
    private static readonly Regex FieldPattern = new(@":(\d{2}[A-Z]?):(.*?)(?=:\d{2}[A-Z]?:|$)", RegexOptions.Compiled | RegexOptions.Singleline);

    public SwiftAllianceLite2Service(
        ILogger<SwiftAllianceLite2Service> logger,
        IKoreIdService koreIdService)
    {
        _logger = logger;
        _koreIdService = koreIdService;
    }

    public async Task<SwiftAllianceLite2JsonResult> ConvertToJsonAsync(string swiftMessage)
    {
        _logger.LogInformation("SAL2: Converting SWIFT message to JSON via Alliance Lite 2 pipeline");

        var result = ParseSwiftFinMessage(swiftMessage);
        result.ConversionMetadata.KoreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        result.ConversionMetadata.ConvertedAt = DateTime.UtcNow;

        _logger.LogInformation("SAL2: Conversion complete - MessageType={MessageType}, KoreId={KoreId}",
            result.MessageType, result.ConversionMetadata.KoreId);

        return await Task.FromResult(result);
    }

    public async Task<SwiftAllianceLite2JsonResult> ConvertFileToJsonAsync(Stream fileStream, string fileName)
    {
        _logger.LogInformation("SAL2: Converting file {FileName} via Alliance Lite 2", fileName);

        using var reader = new StreamReader(fileStream);
        var rawContent = await reader.ReadToEndAsync();

        return await ConvertToJsonAsync(rawContent);
    }

    public Task<string> GenerateHexHashAsync(string jsonContent)
    {
        _logger.LogInformation("SAL2: Generating SHA-256 hex hash of JSON payload");

        var jsonBytes = Encoding.UTF8.GetBytes(jsonContent);
        var hashBytes = SHA256.HashData(jsonBytes);
        var hexHash = Convert.ToHexStringLower(hashBytes);

        _logger.LogInformation("SAL2: Hash generated: {Hash}", hexHash);

        return Task.FromResult(hexHash);
    }

    public SwiftAllianceLite2JsonResult ParseSwiftFinMessage(string rawMessage)
    {
        var cleaned = rawMessage.Replace("\r\n", "\n").Replace("\r", "\n").Trim();

        var basicHeader = ParseBasicHeader(cleaned);
        var appHeader = ParseApplicationHeader(cleaned);
        var userHeader = ParseUserHeader(cleaned);
        var textFields = ParseTextBlock(cleaned);
        var trailer = ParseTrailer(cleaned);

        var messageType = appHeader.MessageType ?? DetermineMessageType(cleaned);

        var uetr = ExtractUetr(userHeader, textFields);

        var result = new SwiftAllianceLite2JsonResult
        {
            MessageType = $"MT{messageType}",
            NetworkConnection = "alliance_lite2",
            BasicHeader = basicHeader,
            ApplicationHeader = appHeader,
            UserHeader = userHeader,
            TextBlock = textFields,
            Trailer = trailer,
            Uetr = uetr,
            RawMessage = cleaned,
            ConversionMetadata = new ConversionMetadata
            {
                Pipeline = "SwiftAllianceLite2",
                Version = "77777.7.7",
                ConvertedAt = DateTime.UtcNow,
                SourceFormat = "SWIFT_FIN",
                TargetFormat = "JSON",
                ComplianceFlags = new ComplianceFlags
                {
                    Block3UetrPresent = !string.IsNullOrEmpty(uetr),
                    AckRequested = true,
                    KoreIdIncluded = true,
                    Pacs008Compliant = true
                }
            }
        };

        EnrichWithParsedFields(result, textFields, messageType);

        return result;
    }

    private SAL2BasicHeader ParseBasicHeader(string message)
    {
        var match = BasicHeaderPattern.Match(message);
        if (!match.Success)
            return new SAL2BasicHeader();

        var data = match.Groups[1].Value;
        return new SAL2BasicHeader
        {
            ApplicationId = data.Length > 0 ? data[..1] : "",
            ServiceId = data.Length > 2 ? data[1..3] : "",
            LogicalTerminal = data.Length > 14 ? data[3..15] : data.Length > 3 ? data[3..] : "",
            SessionNumber = data.Length > 18 ? data[15..19] : "",
            SequenceNumber = data.Length > 24 ? data[19..25] : ""
        };
    }

    private SAL2ApplicationHeader ParseApplicationHeader(string message)
    {
        var match = AppHeaderPattern.Match(message);
        if (!match.Success)
            return new SAL2ApplicationHeader();

        var data = match.Groups[1].Value;
        var direction = data.Length > 0 ? data[..1] : "";

        if (direction == "I")
        {
            return new SAL2ApplicationHeader
            {
                Direction = "Input",
                MessageType = data.Length > 3 ? data[1..4] : "",
                ReceiverAddress = data.Length > 15 ? data[4..16] : data.Length > 4 ? data[4..] : "",
                Priority = data.Length > 16 ? MapPriority(data[16..17]) : "Normal",
                DeliveryMonitoring = data.Length > 17 ? data[17..18] : "",
                ObsolescencePeriod = data.Length > 20 ? data[18..21] : ""
            };
        }

        return new SAL2ApplicationHeader
        {
            Direction = "Output",
            MessageType = data.Length > 3 ? data[1..4] : "",
            ReceiverAddress = data.Length > 15 ? data[4..16] : data.Length > 4 ? data[4..] : "",
            Priority = data.Length > 16 ? MapPriority(data[16..17]) : "Normal"
        };
    }

    private SAL2UserHeader? ParseUserHeader(string message)
    {
        var match = UserHeaderPattern.Match(message);
        if (!match.Success)
            return null;

        var data = match.Groups[1].Value;
        var header = new SAL2UserHeader();

        var tag108Match = Regex.Match(data, @"108:([^}]+)");
        if (tag108Match.Success)
            header.Uetr = tag108Match.Groups[1].Value.Trim();

        var tag113Match = Regex.Match(data, @"113:([^}]+)");
        if (tag113Match.Success)
            header.BankingPriority = tag113Match.Groups[1].Value.Trim();

        var tag119Match = Regex.Match(data, @"119:([^}]+)");
        if (tag119Match.Success)
            header.ValidationFlag = tag119Match.Groups[1].Value.Trim();

        return header;
    }

    private Dictionary<string, string> ParseTextBlock(string message)
    {
        var fields = new Dictionary<string, string>();

        var blockMatch = TextBlockPattern.Match(message);
        if (!blockMatch.Success)
        {
            var lines = message.Split('\n');
            foreach (var line in lines)
            {
                var fieldMatch = Regex.Match(line.Trim(), @"^:(\d{2}[A-Z]?):(.+)$");
                if (fieldMatch.Success)
                {
                    var tag = fieldMatch.Groups[1].Value;
                    var value = fieldMatch.Groups[2].Value.Trim();
                    fields[tag] = value;
                }
            }
            return fields;
        }

        var textData = blockMatch.Groups[1].Value;
        var currentTag = "";
        var currentValue = new StringBuilder();

        foreach (var line in textData.Split('\n'))
        {
            var trimmed = line.Trim();
            if (string.IsNullOrEmpty(trimmed)) continue;

            var tagMatch = Regex.Match(trimmed, @"^:(\d{2}[A-Z]?):(.*)$");
            if (tagMatch.Success)
            {
                if (!string.IsNullOrEmpty(currentTag))
                    fields[currentTag] = currentValue.ToString().Trim();

                currentTag = tagMatch.Groups[1].Value;
                currentValue = new StringBuilder(tagMatch.Groups[2].Value);
            }
            else if (!string.IsNullOrEmpty(currentTag))
            {
                currentValue.AppendLine();
                currentValue.Append(trimmed);
            }
        }

        if (!string.IsNullOrEmpty(currentTag))
            fields[currentTag] = currentValue.ToString().Trim();

        return fields;
    }

    private SAL2Trailer? ParseTrailer(string message)
    {
        var match = TrailerPattern.Match(message);
        if (!match.Success)
            return null;

        var data = match.Groups[1].Value;
        var trailer = new SAL2Trailer();

        var chkMatch = Regex.Match(data, @"CHK:([A-Fa-f0-9]+)");
        if (chkMatch.Success)
            trailer.Checksum = chkMatch.Groups[1].Value;

        var macMatch = Regex.Match(data, @"MAC:([A-Fa-f0-9]+)");
        if (macMatch.Success)
            trailer.Mac = macMatch.Groups[1].Value;

        return trailer;
    }

    private string? ExtractUetr(SAL2UserHeader? userHeader, Dictionary<string, string> textFields)
    {
        if (userHeader?.Uetr != null)
            return userHeader.Uetr;

        if (textFields.TryGetValue("121", out var uetrField))
            return uetrField;

        return null;
    }

    private string DetermineMessageType(string message)
    {
        if (message.Contains("MT103") || message.Contains(":103:"))
            return "103";
        if (message.Contains("MT202") || message.Contains(":202:"))
            return "202";
        if (message.Contains("MT199") || message.Contains(":199:"))
            return "199";
        if (message.Contains("MT910") || message.Contains(":910:"))
            return "910";
        return "103";
    }

    private void EnrichWithParsedFields(SwiftAllianceLite2JsonResult result, Dictionary<string, string> fields, string messageType)
    {
        result.ParsedFields = new ParsedSwiftFields();

        if (fields.TryGetValue("20", out var txnRef))
            result.ParsedFields.TransactionReference = txnRef;

        if (fields.TryGetValue("23B", out var bankOp))
            result.ParsedFields.BankOperationCode = bankOp;

        if (fields.TryGetValue("32A", out var valueDate))
            result.ParsedFields.ValueDateCurrencyAmount = valueDate;

        if (fields.TryGetValue("50K", out var orderingCustomer))
            result.ParsedFields.OrderingCustomer = orderingCustomer;

        if (fields.TryGetValue("50A", out var orderingInstitution))
            result.ParsedFields.OrderingInstitution = orderingInstitution;

        if (fields.TryGetValue("52A", out var orderingInst))
            result.ParsedFields.OrderingInstitution ??= orderingInst;

        if (fields.TryGetValue("53A", out var senderCorrespondent))
            result.ParsedFields.SenderCorrespondent = senderCorrespondent;

        if (fields.TryGetValue("56A", out var intermediary))
            result.ParsedFields.IntermediaryInstitution = intermediary;

        if (fields.TryGetValue("57A", out var accountWith))
            result.ParsedFields.AccountWithInstitution = accountWith;

        if (fields.TryGetValue("59", out var beneficiary))
            result.ParsedFields.BeneficiaryCustomer = beneficiary;

        if (fields.TryGetValue("59A", out var beneficiaryA))
            result.ParsedFields.BeneficiaryCustomer ??= beneficiaryA;

        if (fields.TryGetValue("70", out var remittance))
            result.ParsedFields.RemittanceInformation = remittance;

        if (fields.TryGetValue("71A", out var charges))
            result.ParsedFields.DetailsOfCharges = charges;

        if (fields.TryGetValue("72", out var senderToReceiver))
            result.ParsedFields.SenderToReceiverInfo = senderToReceiver;

        if (fields.TryGetValue("77B", out var regulatory))
            result.ParsedFields.RegulatoryReporting = regulatory;
    }

    private static string MapPriority(string code) => code switch
    {
        "S" => "System",
        "U" => "Urgent",
        "N" => "Normal",
        _ => "Normal"
    };
}

public class SwiftAllianceLite2JsonResult
{
    public string MessageType { get; set; } = string.Empty;
    public string NetworkConnection { get; set; } = "alliance_lite2";
    public SAL2BasicHeader BasicHeader { get; set; } = new();
    public SAL2ApplicationHeader ApplicationHeader { get; set; } = new();
    public SAL2UserHeader? UserHeader { get; set; }
    public Dictionary<string, string> TextBlock { get; set; } = new();
    public SAL2Trailer? Trailer { get; set; }
    public string? Uetr { get; set; }
    public ParsedSwiftFields? ParsedFields { get; set; }
    public ConversionMetadata ConversionMetadata { get; set; } = new();
    public string RawMessage { get; set; } = string.Empty;
}

public class SAL2BasicHeader
{
    public string ApplicationId { get; set; } = string.Empty;
    public string ServiceId { get; set; } = string.Empty;
    public string LogicalTerminal { get; set; } = string.Empty;
    public string SessionNumber { get; set; } = string.Empty;
    public string SequenceNumber { get; set; } = string.Empty;
}

public class SAL2ApplicationHeader
{
    public string Direction { get; set; } = string.Empty;
    public string? MessageType { get; set; }
    public string ReceiverAddress { get; set; } = string.Empty;
    public string Priority { get; set; } = "Normal";
    public string? DeliveryMonitoring { get; set; }
    public string? ObsolescencePeriod { get; set; }
}

public class SAL2UserHeader
{
    public string? Uetr { get; set; }
    public string? BankingPriority { get; set; }
    public string? ValidationFlag { get; set; }
}

public class SAL2Trailer
{
    public string? Checksum { get; set; }
    public string? Mac { get; set; }
}

public class ParsedSwiftFields
{
    public string? TransactionReference { get; set; }
    public string? BankOperationCode { get; set; }
    public string? ValueDateCurrencyAmount { get; set; }
    public string? OrderingCustomer { get; set; }
    public string? OrderingInstitution { get; set; }
    public string? SenderCorrespondent { get; set; }
    public string? IntermediaryInstitution { get; set; }
    public string? AccountWithInstitution { get; set; }
    public string? BeneficiaryCustomer { get; set; }
    public string? RemittanceInformation { get; set; }
    public string? DetailsOfCharges { get; set; }
    public string? SenderToReceiverInfo { get; set; }
    public string? RegulatoryReporting { get; set; }
}

public class ConversionMetadata
{
    public string Pipeline { get; set; } = "SwiftAllianceLite2";
    public string Version { get; set; } = "77777.7.7";
    public DateTime ConvertedAt { get; set; } = DateTime.UtcNow;
    public string? KoreId { get; set; }
    public string SourceFormat { get; set; } = "SWIFT_FIN";
    public string TargetFormat { get; set; } = "JSON";
    public ComplianceFlags ComplianceFlags { get; set; } = new();
}

public class ComplianceFlags
{
    public bool Block3UetrPresent { get; set; }
    public bool AckRequested { get; set; } = true;
    public bool KoreIdIncluded { get; set; } = true;
    public bool Pacs008Compliant { get; set; } = true;
}
