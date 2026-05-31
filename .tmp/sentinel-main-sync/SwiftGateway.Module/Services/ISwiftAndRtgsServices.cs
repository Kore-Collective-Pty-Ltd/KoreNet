namespace SwiftGateway.Module.Services;

/// <summary>
/// SWIFT MX19 and ISO 20022 validation gateway.
/// Validates SWIFT messages, enriches with KoreNet routing metadata,
/// and ensures compliance with SWIFT gpi, MX, and MT standards.
/// </summary>
public interface ISwiftMX19ValidationService
{
    // MX19 / ISO 20022 Validation
    Task<SwiftValidationResultDto> ValidatePacs008Async(string rawMessage, string uetr, CancellationToken cancellationToken = default);
    Task<SwiftValidationResultDto> ValidatePacs002Async(string rawMessage, string uetr, CancellationToken cancellationToken = default);
    Task<SwiftValidationResultDto> ValidatePain001Async(string rawMessage, string creditorId, CancellationToken cancellationToken = default);
    Task<SwiftValidationResultDto> ValidateCamt053Async(string rawMessage, string accountId, CancellationToken cancellationToken = default);
    Task<SwiftValidationResultDto> ValidateCamt054Async(string rawMessage, string accountId, CancellationToken cancellationToken = default);

    // GPI Tracking
    Task<GpiStatusDto> GetGpiStatusAsync(string uetr, CancellationToken cancellationToken = default);
    Task<GpiStatusDto> UpdateGpiStatusAsync(string uetr, string status, string agentBic, string? reasonCode, CancellationToken cancellationToken = default);
    Task<GpiConfirmationDto> ConfirmCreditAsync(string uetr, string creditConfirmation, decimal creditedAmount, string currency, CancellationToken cancellationToken = default);

    // SWIFT gpi Translation
    Task<SwiftTranslationResultDto> TranslateMtToPacsAsync(string mtMessage, string mtType, string uetr, CancellationToken cancellationToken = default);
    Task<SwiftTranslationResultDto> TranslatePacsToMtAsync(string pacsXml, string targetMtType, CancellationToken cancellationToken = default);

    // Routing
    Task<SwiftRoutingDto> ResolveRoutingAsync(string creditorBic, string currencyCode, string destinationCountry, CancellationToken cancellationToken = default);
    Task<BicValidationDto> ValidateBicAsync(string bic, CancellationToken cancellationToken = default);
}

/// <summary>
/// KoreSwiftNet — KoreNet's private SWIFT-compatible interbank messaging network.
/// Routes ISO 20022 messages between KoreNet member institutions.
/// </summary>
public interface IKoreSwiftNetService
{
    Task<SwiftNetSendResultDto> SendMessageAsync(SwiftNetSendRequestDto request, CancellationToken cancellationToken = default);
    Task<SwiftNetReceiveDto[]> ReceivePendingMessagesAsync(string receiverBic, CancellationToken cancellationToken = default);
    Task<SwiftNetAckDto> AcknowledgeMessageAsync(string messageId, string receiverBic, CancellationToken cancellationToken = default);
    Task<SwiftNetStatusDto> GetNetworkStatusAsync(CancellationToken cancellationToken = default);
    Task<MemberRegistrationDto> RegisterMemberAsync(RegisterSwiftNetMemberRequestDto request, CancellationToken cancellationToken = default);
}

/// <summary>
/// RTGSConnector — bridges KoreNet settlements to national RTGS systems
/// (SAMOS, CHAPS, TARGET2, Fedwire, etc.)
/// </summary>
public interface IRtgsConnectorService
{
    Task<RtgsSubmissionResultDto> SubmitToRtgsAsync(RtgsSubmissionRequestDto request, CancellationToken cancellationToken = default);
    Task<RtgsStatusDto> GetRtgsStatusAsync(string rtgsReference, string rtgsSystem, CancellationToken cancellationToken = default);
    Task<RtgsSettlementConfirmationDto> GetSettlementConfirmationAsync(string rtgsReference, CancellationToken cancellationToken = default);
    Task<RtgsSystemStatusDto> GetRtgsSystemStatusAsync(string rtgsSystem, CancellationToken cancellationToken = default);
    Task<RtgsFundingResultDto> FundRtgsAccountAsync(string rtgsSystem, string accountId, decimal amount, string currency, string authorizedBy, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record SwiftValidationResultDto(bool IsValid, string MessageType, string? Uetr, string[] Errors, string[] Warnings, Dictionary<string, object> ParsedFields, DateTime ValidatedAt);
public record GpiStatusDto(string Uetr, string Status, string CurrentAgentBic, string? ReasonCode, decimal OriginalAmount, string Currency, DateTime LastUpdated);
public record GpiConfirmationDto(bool Success, string Uetr, decimal CreditedAmount, string Currency, string ConfirmationId, DateTime ConfirmedAt);
public record SwiftTranslationResultDto(bool Success, string SourceType, string TargetType, string TranslatedMessage, string[] TranslationWarnings, DateTime TranslatedAt);
public record SwiftRoutingDto(string CreditorBic, string CurrencyCode, string DestinationCountry, string[] CorrespondentBics, string PreferredRail, string SettlementAccount);
public record BicValidationDto(bool IsValid, string Bic, string? InstitutionName, string? CountryCode, string? City, bool IsConnectedToSwift);

public record SwiftNetSendRequestDto(string SenderBic, string ReceiverBic, string MessageType, string CorrelationId, string Payload, string LickSignature, bool IsUrgent);
public record SwiftNetSendResultDto(bool Success, string MessageId, string Status, string? RejectReason, DateTime SentAt);
public record SwiftNetReceiveDto(string MessageId, string SenderBic, string MessageType, string Payload, DateTime ReceivedAt);
public record SwiftNetAckDto(bool Success, string MessageId, string AckStatus, DateTime AckedAt);
public record SwiftNetStatusDto(string NetworkStatus, int ConnectedMembers, decimal MessageThroughputPerSecond, DateTime StatusAt);
public record RegisterSwiftNetMemberRequestDto(string InstitutionKoreId, string Bic, string LegalName, string CountryCode, string[] Currencies, string RegistrationAuthorityId);
public record MemberRegistrationDto(bool Success, string RegistrationId, string Bic, string Status, DateTime RegisteredAt);

public record RtgsSubmissionRequestDto(string CorrelationId, string Uetr, string RtgsSystem, string DebtorAccount, string CreditorAccount, decimal Amount, string Currency, string Purpose, string? SwiftMessageXml);
public record RtgsSubmissionResultDto(bool Success, string RtgsReference, string RtgsSystem, string Status, string? RejectReason, DateTime SubmittedAt);
public record RtgsStatusDto(string RtgsReference, string RtgsSystem, string Status, string? FinalityCode, DateTime LastUpdated);
public record RtgsSettlementConfirmationDto(bool IsSettled, string RtgsReference, decimal SettledAmount, string Currency, DateTime SettledAt);
public record RtgsSystemStatusDto(string RtgsSystem, bool IsOpen, string SessionStatus, DateTime NextSettlementCut, DateTime StatusAt);
public record RtgsFundingResultDto(bool Success, string FundingId, string RtgsSystem, decimal Amount, string Currency, DateTime FundedAt);
