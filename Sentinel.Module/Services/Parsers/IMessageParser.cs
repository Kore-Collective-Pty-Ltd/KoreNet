using Sentinel.Module.Enums;
using Sentinel.Module.Models;

namespace Sentinel.Module.Services.Parsers;

/// <summary>
/// Interface for message parsers.
/// Parsers extract metadata from evidence payloads.
/// IMPORTANT: Parsed data is NON-BINDING and NEVER drives state alone.
/// Evidence presence drives state, not parsed content.
/// </summary>
public interface IMessageParser
{
    /// <summary>
    /// Evidence types this parser can handle.
    /// </summary>
    IReadOnlyList<EvidenceType> SupportedTypes { get; }

    /// <summary>
    /// Check if this parser can handle the given evidence type.
    /// </summary>
    bool CanParse(EvidenceType evidenceType);

    /// <summary>
    /// Parse the payload and extract metadata.
    /// </summary>
    /// <param name="payload">Raw payload bytes</param>
    /// <param name="contentType">Content type of the payload</param>
    /// <returns>Parsed evidence data (NON-BINDING)</returns>
    ParsedEvidenceData Parse(byte[] payload, string? contentType);
}

/// <summary>
/// Base class for message parsers with common functionality.
/// </summary>
public abstract class BaseMessageParser : IMessageParser
{
    public abstract IReadOnlyList<EvidenceType> SupportedTypes { get; }

    public bool CanParse(EvidenceType evidenceType)
    {
        return SupportedTypes.Contains(evidenceType);
    }

    public abstract ParsedEvidenceData Parse(byte[] payload, string? contentType);

    protected string GetPayloadAsString(byte[] payload)
    {
        return System.Text.Encoding.UTF8.GetString(payload);
    }
}
