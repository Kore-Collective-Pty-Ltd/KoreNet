using KoreReconcile.Core.Domain;

namespace KoreReconcile.Services.Connectors
{
    /// <summary>
    /// Base interface for all bank connectors.
    /// </summary>
    public interface IBankConnector
    {
        string ConnectorName { get; }
        string BankCode { get; }
        bool IsEnabled { get; }
        Task<bool> TestConnectionAsync(CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Interface for message acknowledgment providers.
    /// Ingests ACK evidence from bank systems.
    /// </summary>
    public interface IMessageAckProvider : IBankConnector
    {
        Task<MessageAckResult> GetAckStatusAsync(string uetr, CancellationToken cancellationToken = default);
        Task<IEnumerable<MessageAckResult>> GetAckStatusBatchAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Interface for nostro/debit confirmation providers.
    /// Queries debit confirmation and nostro references.
    /// </summary>
    public interface INostroProvider : IBankConnector
    {
        Task<NostroStatusResult> GetNostroStatusAsync(string uetr, decimal amount, string currency, CancellationToken cancellationToken = default);
        Task<NostroStatusResult> GetNostroStatusByReferenceAsync(string nostroRef, CancellationToken cancellationToken = default);
        Task<IEnumerable<NostroStatusResult>> GetNostroStatusBatchAsync(IEnumerable<NostroQuery> queries, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Interface for gpi status providers.
    /// Queries SWIFT gpi tracker status by UETR.
    /// </summary>
    public interface IGpiProvider : IBankConnector
    {
        Task<GpiStatusResult> GetGpiStatusAsync(string uetr, CancellationToken cancellationToken = default);
        Task<IEnumerable<GpiStatusResult>> GetGpiStatusBatchAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Interface for inbound visibility providers.
    /// Queries beneficiary inbound visibility by UETR and amount.
    /// </summary>
    public interface IInboundVisibilityProvider : IBankConnector
    {
        Task<InboundVisibilityResult> GetInboundVisibilityAsync(string uetr, decimal amount, string currency, CancellationToken cancellationToken = default);
        Task<IEnumerable<InboundVisibilityResult>> GetInboundVisibilityBatchAsync(IEnumerable<InboundVisibilityQuery> queries, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Result of message acknowledgment query.
    /// </summary>
    public class MessageAckResult
    {
        public string Uetr { get; set; } = string.Empty;
        public bool Success { get; set; }
        public bool AckReceived { get; set; }
        public DateTime? AckTimestamp { get; set; }
        public string? AckReference { get; set; }
        public string? AckType { get; set; }
        public string? AckStatus { get; set; }
        public string? ObservedUetr { get; set; }
        public string? RawPayload { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, string>? ParsedFields { get; set; }
    }

    /// <summary>
    /// Result of nostro/debit status query.
    /// </summary>
    public class NostroStatusResult
    {
        public string Uetr { get; set; } = string.Empty;
        public bool Success { get; set; }
        public bool DebitConfirmed { get; set; }
        public DateTime? DebitTimestamp { get; set; }
        public string? NostroReference { get; set; }
        public string? Mt900Reference { get; set; }
        public decimal? DebitAmount { get; set; }
        public string? DebitCurrency { get; set; }
        public string? NostroAccountNumber { get; set; }
        public string? ObservedUetr { get; set; }
        public bool UetrMismatch { get; set; }
        public bool UetrTruncated { get; set; }
        public string? RawPayload { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, string>? ParsedFields { get; set; }
    }

    /// <summary>
    /// Query parameters for nostro status.
    /// </summary>
    public class NostroQuery
    {
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? ValueDate { get; set; }
    }

    /// <summary>
    /// Result of gpi status query.
    /// </summary>
    public class GpiStatusResult
    {
        public string Uetr { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? GpiStatus { get; set; }
        public string? GpiStatusCode { get; set; }
        public DateTime? LastUpdateTimestamp { get; set; }
        public string? ObservedUetr { get; set; }
        public bool UetrMismatch { get; set; }
        public bool UetrTruncated { get; set; }
        public string? CorrespondentBankCode { get; set; }
        public string? CorrespondentBankName { get; set; }
        public bool CorrespondentHold { get; set; }
        public string? HoldReason { get; set; }
        public DateTime? HoldStartedAt { get; set; }
        public decimal? SettledAmount { get; set; }
        public string? SettledCurrency { get; set; }
        public DateTime? SettledTimestamp { get; set; }
        public string? RawPayload { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public List<GpiLegStatus>? Legs { get; set; }
        public Dictionary<string, string>? ParsedFields { get; set; }
    }

    /// <summary>
    /// Status of a single gpi leg.
    /// </summary>
    public class GpiLegStatus
    {
        public int LegNumber { get; set; }
        public string? BankCode { get; set; }
        public string? BankName { get; set; }
        public string? Status { get; set; }
        public DateTime? Timestamp { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? Reference { get; set; }
    }

    /// <summary>
    /// Result of inbound visibility query.
    /// </summary>
    public class InboundVisibilityResult
    {
        public string Uetr { get; set; } = string.Empty;
        public bool Success { get; set; }
        public bool InboundVisible { get; set; }
        public DateTime? InboundTimestamp { get; set; }
        public string? InboundReference { get; set; }
        public bool CreditPosted { get; set; }
        public DateTime? CreditTimestamp { get; set; }
        public string? CreditReference { get; set; }
        public decimal? CreditAmount { get; set; }
        public string? CreditCurrency { get; set; }
        public string? BeneficiaryAccountNumber { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? ObservedUetr { get; set; }
        public bool UetrMismatch { get; set; }
        public bool UetrTruncated { get; set; }
        public string? RawPayload { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, string>? ParsedFields { get; set; }
    }

    /// <summary>
    /// Query parameters for inbound visibility.
    /// </summary>
    public class InboundVisibilityQuery
    {
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? BeneficiaryAccountNumber { get; set; }
        public DateTime? ValueDate { get; set; }
    }

    /// <summary>
    /// Configuration for bank connectors.
    /// </summary>
    public class BankConnectorConfiguration
    {
        public string ConnectorName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public bool Enabled { get; set; } = true;
        public string BaseUrl { get; set; } = string.Empty;
        public string AuthType { get; set; } = "Bearer";
        public string? ApiKeyHeader { get; set; }
        public string? ApiKeySecretName { get; set; }
        public string? BearerTokenSecretName { get; set; }
        public string? ClientIdSecretName { get; set; }
        public string? ClientSecretSecretName { get; set; }
        public string? CertificateSecretName { get; set; }
        public Dictionary<string, string>? CustomHeaders { get; set; }
        public int TimeoutSeconds { get; set; } = 30;
        public int RetryCount { get; set; } = 3;
        public int RetryDelayMs { get; set; } = 1000;
        public int CircuitBreakerThreshold { get; set; } = 5;
        public int CircuitBreakerDurationSeconds { get; set; } = 30;
        public MessageAckEndpointConfig? MessageAckEndpoint { get; set; }
        public NostroEndpointConfig? NostroEndpoint { get; set; }
        public GpiEndpointConfig? GpiEndpoint { get; set; }
        public InboundVisibilityEndpointConfig? InboundVisibilityEndpoint { get; set; }
    }

    public class MessageAckEndpointConfig
    {
        public string Path { get; set; } = "/api/ack/{uetr}";
        public string Method { get; set; } = "GET";
        public string? RequestBodyTemplate { get; set; }
        public Dictionary<string, string>? ResponseMapping { get; set; }
    }

    public class NostroEndpointConfig
    {
        public string Path { get; set; } = "/api/nostro/{uetr}";
        public string Method { get; set; } = "GET";
        public string? RequestBodyTemplate { get; set; }
        public Dictionary<string, string>? ResponseMapping { get; set; }
    }

    public class GpiEndpointConfig
    {
        public string Path { get; set; } = "/api/gpi/{uetr}";
        public string Method { get; set; } = "GET";
        public string? RequestBodyTemplate { get; set; }
        public Dictionary<string, string>? ResponseMapping { get; set; }
    }

    public class InboundVisibilityEndpointConfig
    {
        public string Path { get; set; } = "/api/inbound/{uetr}";
        public string Method { get; set; } = "GET";
        public string? RequestBodyTemplate { get; set; }
        public Dictionary<string, string>? ResponseMapping { get; set; }
    }
}
