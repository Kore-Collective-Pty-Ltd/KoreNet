using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for creating Adaptive Cards for Teams.
/// </summary>
public interface IAdaptiveCardFactory
{
    /// <summary>
    /// Creates a Trace Card for operators.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="cardToken">Signed card token</param>
    /// <param name="correlationId">Correlation ID</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateTraceCard(TeamsCaseDto caseDto, string cardToken, Guid correlationId);

    /// <summary>
    /// Creates an Escalate Card for operators.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="cardToken">Signed card token</param>
    /// <param name="correlationId">Correlation ID</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateEscalateCard(TeamsCaseDto caseDto, string cardToken, Guid correlationId);

    /// <summary>
    /// Creates an Approval Card for Treasury/Compliance approvers.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="approvalDto">Approval data</param>
    /// <param name="cardToken">Signed card token</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateApprovalCard(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        string cardToken);

    /// <summary>
    /// Creates an Approval Card for Treasury/Compliance approvers with correlation ID.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="approvalDto">Approval data</param>
    /// <param name="cardToken">Signed card token</param>
    /// <param name="correlationId">Correlation ID</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateApprovalCard(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        string cardToken,
        Guid correlationId);

    /// <summary>
    /// Creates an Execute Card for Sentinel executors.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <param name="approvalDto">Approval data (must be approved)</param>
    /// <param name="cardToken">Signed card token</param>
    /// <param name="correlationId">Correlation ID</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateExecuteCard(
        TeamsCaseDto caseDto,
        TeamsApprovalDto approvalDto,
        string cardToken,
        Guid correlationId);

    /// <summary>
    /// Creates a Case Summary Card.
    /// </summary>
    /// <param name="caseDto">Case data</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateCaseSummaryCard(TeamsCaseDto caseDto);

    /// <summary>
    /// Creates an Error Card.
    /// </summary>
    /// <param name="errorMessage">Error message</param>
    /// <param name="caseId">Case ID (optional)</param>
    /// <param name="correlationId">Correlation ID</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateErrorCard(string errorMessage, Guid? caseId, Guid correlationId);

    /// <summary>
    /// Creates a Success Card.
    /// </summary>
    /// <param name="message">Success message</param>
    /// <param name="caseId">Case ID (optional)</param>
    /// <param name="details">Additional details</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateSuccessCard(string message, Guid? caseId, string? details = null);

    /// <summary>
    /// Creates an actionable Universal M365 approval card for a stage.
    /// </summary>
    /// <param name="request">Approval request data</param>
    /// <param name="stage">Active stage data</param>
    /// <param name="cardToken">Signed card token bound to the request</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateM365ApprovalCard(
        M365ApprovalRequestDto request,
        M365ApprovalStageDto stage,
        string cardToken);

    /// <summary>
    /// Creates a status card reflecting the current workflow state
    /// (used as the invoke refresh card after a decision).
    /// </summary>
    /// <param name="request">Approval request data</param>
    /// <param name="cardToken">Signed card token bound to the request</param>
    /// <returns>Adaptive Card JSON</returns>
    string CreateM365StatusCard(
        M365ApprovalRequestDto request,
        string cardToken);

    /// <summary>
    /// Validates an Adaptive Card JSON.
    /// </summary>
    /// <param name="cardJson">Card JSON to validate</param>
    /// <returns>True if valid</returns>
    bool ValidateCard(string cardJson);

    /// <summary>
    /// Substitutes variables in a card template.
    /// </summary>
    /// <param name="template">Card template with ${variable} placeholders</param>
    /// <param name="variables">Variable values</param>
    /// <returns>Card JSON with substituted values</returns>
    string SubstituteVariables(string template, IDictionary<string, string> variables);
}
