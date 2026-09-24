using KoreNet.AccountsOrchestrator.Module.Models;

namespace KoreNet.AccountsOrchestrator.Module.Interfaces;

public interface IEvidenceIngestionService
{
    Task<ParsedEvidence> IngestEvidenceAsync(byte[] rawEvidence, EvidenceSourceType sourceType, string provenance, CancellationToken cancellationToken = default);
    Task<ParsedEvidence> ParseMT940Async(string rawMessage, CancellationToken cancellationToken = default);
    Task<ParsedEvidence> ParseMT950Async(string rawMessage, CancellationToken cancellationToken = default);
    Task<ParsedEvidence> ParseCamt053Async(string rawXml, CancellationToken cancellationToken = default);
    Task<ParsedEvidence> ParseCamt054Async(string rawXml, CancellationToken cancellationToken = default);
    Task<ParsedEvidence> ParseBankPortalExportAsync(byte[] exportData, string format, CancellationToken cancellationToken = default);
    Task<ParsedEvidence> ParseOpenApiResponseAsync(string jsonResponse, CancellationToken cancellationToken = default);
    Task<bool> ValidateEvidenceAsync(ParsedEvidence evidence, CancellationToken cancellationToken = default);
    Task<string> ComputeEvidenceHashAsync(byte[] rawEvidence, CancellationToken cancellationToken = default);
    Task<BankConfirmation> ExtractBankConfirmationAsync(ParsedEvidence evidence, CancellationToken cancellationToken = default);
}

public interface IMT940Parser
{
    MT940Statement Parse(string rawMessage);
    bool TryParse(string rawMessage, out MT940Statement? statement, out string? error);
}

public interface IMT950Parser
{
    MT950Statement Parse(string rawMessage);
    bool TryParse(string rawMessage, out MT950Statement? statement, out string? error);
}

public interface ICamt053Parser
{
    Camt053Document Parse(string rawXml);
    bool TryParse(string rawXml, out Camt053Document? document, out string? error);
}

public interface ICamt054Parser
{
    Camt054Document Parse(string rawXml);
    bool TryParse(string rawXml, out Camt054Document? document, out string? error);
}
