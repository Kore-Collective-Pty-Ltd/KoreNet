using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for Teams case service.
/// Manages case lifecycle and Teams thread mapping.
/// </summary>
public interface ICaseService
{
    /// <summary>
    /// Creates a new case from a KoreNet event.
    /// </summary>
    Task<TeamsCaseDto> CreateCaseAsync(
        KoreNetEventDto eventDto,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets a case by ID.
    /// </summary>
    Task<TeamsCaseDto?> GetCaseAsync(
        Guid caseId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Finds an existing case by KoreId.
    /// </summary>
    Task<TeamsCaseDto?> FindCaseByKoreIdAsync(
        Guid koreId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Finds an existing case by UETR.
    /// </summary>
    Task<TeamsCaseDto?> FindCaseByUetrAsync(
        Guid uetr,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Finds an existing case by TRN.
    /// </summary>
    Task<TeamsCaseDto?> FindCaseByTrnAsync(
        string trn,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Finds or creates a case for an event.
    /// </summary>
    Task<TeamsCaseDto> FindOrCreateCaseAsync(
        KoreNetEventDto eventDto,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Updates the case state.
    /// </summary>
    Task<TeamsCaseDto> UpdateCaseStateAsync(
        Guid caseId,
        int newState,
        string updateSummary,
        string nextAction,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Updates the Teams thread mapping for a case.
    /// </summary>
    Task<TeamsCaseDto> UpdateTeamsThreadAsync(
        Guid caseId,
        string teamId,
        string channelId,
        string messageId,
        string? webUrl = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Updates the case with current milestone and summary.
    /// </summary>
    Task<TeamsCaseDto> UpdateCaseDetailsAsync(
        Guid caseId,
        string? humanSummary = null,
        string? nextAction = null,
        string? currentMilestone = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Resolves a case.
    /// </summary>
    Task<TeamsCaseDto> ResolveCaseAsync(
        Guid caseId,
        string finalMilestone,
        string proofRef,
        string resolvedBy,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets cases by bank and state.
    /// </summary>
    Task<IReadOnlyList<TeamsCaseDto>> GetCasesByBankAsync(
        string bank,
        int? state = null,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets open cases.
    /// </summary>
    Task<IReadOnlyList<TeamsCaseDto>> GetOpenCasesAsync(
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Gets the case URL for deep linking.
    /// </summary>
    string GetCaseUrl(Guid caseId);

    /// <summary>
    /// Sets the escalation pack URL for a case.
    /// </summary>
    Task SetPackUrlAsync(
        Guid caseId,
        string packUrl,
        CancellationToken cancellationToken = default);
}
