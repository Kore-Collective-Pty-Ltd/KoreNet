using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for escalation pack service.
/// Generates and manages bank technician evidence packs.
/// </summary>
public interface IEscalationPackService
{
    /// <summary>
    /// Generates an escalation pack for a case.
    /// </summary>
    Task<TeamsEscalationPackDto> GeneratePackAsync(
        Guid caseId,
        Guid? koreId,
        Guid? uetr,
        string? trn,
        string bank,
        string generatedByAadId,
        string generatedByDisplayName,
        Guid correlationId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets an escalation pack by ID.
    /// </summary>
    Task<TeamsEscalationPackDto?> GetPackAsync(
        Guid packId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets the latest escalation pack for a case.
    /// </summary>
    Task<TeamsEscalationPackDto?> GetPackByCaseAsync(
        Guid caseId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets all escalation packs for a case.
    /// </summary>
    Task<IReadOnlyList<TeamsEscalationPackDto>> GetPacksByCaseAsync(
        Guid caseId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets the pack URL for a case.
    /// </summary>
    string GetPackUrl(Guid packId);

    /// <summary>
    /// Gets a pre-signed URL for downloading the pack.
    /// </summary>
    Task<string> GetPackDownloadUrlAsync(
        Guid packId,
        int expirationMinutes = 60,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets the pack content as a byte array.
    /// </summary>
    Task<byte[]> GetPackContentAsync(
        Guid packId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Records a pack download.
    /// </summary>
    Task<TeamsEscalationPackDto> RecordDownloadAsync(
        Guid packId,
        string downloadedByAadId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Validates pack integrity using SHA256 hash.
    /// </summary>
    Task<bool> ValidatePackHashAsync(
        Guid packId,
        string providedHash,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets packs by bank.
    /// </summary>
    Task<IReadOnlyList<TeamsEscalationPackDto>> GetPacksByBankAsync(
        string bank,
        DateTime? from = null,
        DateTime? to = null,
        CancellationToken cancellationToken = default);
}
