namespace KoreSwiftNet.Module.Services;

public interface IKoreSwiftNetService
{
    Task<SendMt103ResultDto> SendMt103Async(SendMt103RequestDto request, CancellationToken ct = default);
    Task<SendMt202ResultDto> SendMt202Async(SendMt202RequestDto request, CancellationToken ct = default);
    Task<SendMt760ResultDto> SendMt760Async(SendMt760RequestDto request, CancellationToken ct = default);
    Task<ParseMt940ResultDto> ParseMt940Async(ParseMt940RequestDto request, CancellationToken ct = default);
    Task<GpiTrackingResultDto> TrackGpiPaymentAsync(string uetr, string correlationId, CancellationToken ct = default);
    Task<GpiConfirmResultDto> ConfirmGpiPaymentAsync(GpiConfirmRequestDto request, CancellationToken ct = default);
    Task<CorrespondentBankResultDto> GetCorrespondentBankAsync(string bic, string currency, string correlationId, CancellationToken ct = default);
    Task<BicValidationResultDto> ValidateBicAsync(string bic, string correlationId, CancellationToken ct = default);
    Task<SwiftMessageStatusDto> GetMessageStatusAsync(string messageId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<SwiftMessageStatusDto>> GetPendingMessagesAsync(string bicCode, string correlationId, CancellationToken ct = default);
    Task<SwiftAckResultDto> AcknowledgeMessageAsync(string messageId, string correlationId, CancellationToken ct = default);
    Task<SwiftNakResultDto> NegativeAcknowledgeMessageAsync(string messageId, string reason, string correlationId, CancellationToken ct = default);
    Task<SwiftNetworkStatusDto> GetNetworkStatusAsync(string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<SwiftCorridorDto>> GetSupportedCorridorsAsync(string correlationId, CancellationToken ct = default);
}

public record SendMt103RequestDto(string SenderBic, string ReceiverBic, string Uetr, decimal Amount, string Currency, string OrderingCustomerAccount, string BeneficiaryAccount, string BeneficiaryName, string? RemittanceInfo, string CorrelationId);
public record SendMt103ResultDto(bool Success, string MessageId, string Uetr, string Status, DateTime SentAt, string? ErrorMessage);
public record SendMt202RequestDto(string SenderBic, string ReceiverBic, string RelatedRef, decimal Amount, string Currency, string OrderingInstitutionBic, string BeneficiaryInstitutionBic, string CorrelationId);
public record SendMt202ResultDto(bool Success, string MessageId, string Status, DateTime SentAt, string? ErrorMessage);
public record SendMt760RequestDto(string IssuingBankBic, string ReceivingBankBic, string UnderlyingTransactionRef, decimal Amount, string Currency, DateTime ExpiryDate, string TermsAndConditions, string CorrelationId);
public record SendMt760ResultDto(bool Success, string MessageId, string GuaranteeRef, string Status, DateTime SentAt, string? ErrorMessage);
public record ParseMt940RequestDto(string RawMt940, string CorrelationId);
public record ParseMt940ResultDto(bool Success, string AccountId, string StatementDate, decimal OpeningBalance, decimal ClosingBalance, IReadOnlyList<Mt940TransactionDto> Transactions, string? ErrorMessage);
public record Mt940TransactionDto(DateTime ValueDate, DateTime EntryDate, string DebitCredit, decimal Amount, string Currency, string Reference, string? Details);
public record GpiTrackingResultDto(bool Success, string Uetr, string Status, IReadOnlyList<GpiTrackerDto> Trackers, DateTime? CompletedAt, string? ErrorMessage);
public record GpiTrackerDto(string BicCode, string Status, DateTime UpdatedAt, string? ReasonCode);
public record GpiConfirmRequestDto(string Uetr, string BicCode, decimal SettledAmount, string SettledCurrency, string CorrelationId);
public record GpiConfirmResultDto(bool Success, string Uetr, string ConfirmationStatus, DateTime ConfirmedAt);
public record CorrespondentBankResultDto(bool Found, string Bic, string BankName, string Country, string Currency, bool IsActive, string? NostroBankBic);
public record BicValidationResultDto(bool IsValid, string Bic, string? BankName, string? Country, string? Branch, string? ValidationError);
public record SwiftMessageStatusDto(string MessageId, string MessageType, string Status, string SenderBic, string ReceiverBic, decimal Amount, string Currency, DateTime CreatedAt, DateTime? UpdatedAt);
public record SwiftAckResultDto(bool Success, string MessageId, DateTime AcknowledgedAt);
public record SwiftNakResultDto(bool Success, string MessageId, string Reason, DateTime NakSentAt);
public record SwiftNetworkStatusDto(string Status, bool GpiEnabled, bool Mt103Enabled, bool Mt202Enabled, int PendingMessages, DateTime LastHeartbeat);
public record SwiftCorridorDto(string SourceCountry, string DestinationCountry, IReadOnlyList<string> SupportedCurrencies, decimal MaxTransactionAmount, bool IsActive);
