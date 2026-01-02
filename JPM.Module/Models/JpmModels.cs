using System;
using System.Collections.Generic;

namespace JPM.Module.Models
{
    #region PACS.008 Models
    
    /// <summary>
    /// ISO 20022 PACS.008 FI to FI Customer Credit Transfer message
    /// </summary>
    public class Pacs008Message
    {
        public string MessageId { get; set; } = string.Empty;
        public DateTime CreationDateTime { get; set; } = DateTime.UtcNow;
        public int NumberOfTransactions { get; set; } = 1;
        public decimal TotalInterbankSettlementAmount { get; set; }
        public string SettlementCurrency { get; set; } = "USD";
        public DateTime InterbankSettlementDate { get; set; } = DateTime.UtcNow;
        public SettlementInformation SettlementInformation { get; set; } = new();
        public PaymentTypeInformation PaymentTypeInformation { get; set; } = new();
        public List<CreditTransferTransaction> CreditTransferTransactions { get; set; } = new();
        public string InstructingAgent { get; set; } = string.Empty;
        public string InstructedAgent { get; set; } = string.Empty;
    }

    public class SettlementInformation
    {
        public string SettlementMethod { get; set; } = "CLRG"; // CLRG, INDA, INGA, COVE
        public string ClearingSystem { get; set; } = "CHIPS";
        public string SettlementAccount { get; set; } = string.Empty;
    }

    public class PaymentTypeInformation
    {
        public string InstructionPriority { get; set; } = "NORM"; // NORM, HIGH
        public string ServiceLevel { get; set; } = "SEPA";
        public string LocalInstrument { get; set; } = string.Empty;
        public string CategoryPurpose { get; set; } = string.Empty;
    }

    public class CreditTransferTransaction
    {
        public PaymentIdentification PaymentId { get; set; } = new();
        public decimal InterbankSettlementAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public decimal? InstructedAmount { get; set; }
        public string InstructedCurrency { get; set; } = string.Empty;
        public decimal? ExchangeRate { get; set; }
        public string ChargeBearer { get; set; } = "SHAR"; // DEBT, CRED, SHAR, SLEV
        public List<ChargesInformation> ChargesInformation { get; set; } = new();
        public PartyIdentification Debtor { get; set; } = new();
        public AccountIdentification DebtorAccount { get; set; } = new();
        public FinancialInstitution DebtorAgent { get; set; } = new();
        public PartyIdentification Creditor { get; set; } = new();
        public AccountIdentification CreditorAccount { get; set; } = new();
        public FinancialInstitution CreditorAgent { get; set; } = new();
        public List<FinancialInstitution> IntermediaryAgents { get; set; } = new();
        public string Purpose { get; set; } = string.Empty;
        public RemittanceInformation RemittanceInformation { get; set; } = new();
    }

    public class PaymentIdentification
    {
        public string InstructionId { get; set; } = string.Empty;
        public string EndToEndId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string ClearingSystemReference { get; set; } = string.Empty;
    }

    public class ChargesInformation
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public FinancialInstitution Agent { get; set; } = new();
    }

    public class PartyIdentification
    {
        public string Name { get; set; } = string.Empty;
        public PostalAddress PostalAddress { get; set; } = new();
        public OrganisationIdentification OrganisationId { get; set; } = new();
        public string CountryOfResidence { get; set; } = string.Empty;
    }

    public class PostalAddress
    {
        public string AddressType { get; set; } = "ADDR";
        public string Department { get; set; } = string.Empty;
        public string SubDepartment { get; set; } = string.Empty;
        public string StreetName { get; set; } = string.Empty;
        public string BuildingNumber { get; set; } = string.Empty;
        public string PostCode { get; set; } = string.Empty;
        public string TownName { get; set; } = string.Empty;
        public string CountrySubDivision { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
        public List<string> AddressLines { get; set; } = new();
    }

    public class OrganisationIdentification
    {
        public string BIC { get; set; } = string.Empty;
        public string LEI { get; set; } = string.Empty;
        public List<OtherIdentification> Other { get; set; } = new();
    }

    public class OtherIdentification
    {
        public string Id { get; set; } = string.Empty;
        public string SchemeName { get; set; } = string.Empty;
        public string Issuer { get; set; } = string.Empty;
    }

    public class AccountIdentification
    {
        public string IBAN { get; set; } = string.Empty;
        public string OtherId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public string Name { get; set; } = string.Empty;
    }

    public class FinancialInstitution
    {
        public string BIC { get; set; } = string.Empty;
        public string ClearingSystemMemberId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public PostalAddress PostalAddress { get; set; } = new();
        public string LEI { get; set; } = string.Empty;
    }

    public class RemittanceInformation
    {
        public string Unstructured { get; set; } = string.Empty;
        public StructuredRemittance Structured { get; set; } = new();
    }

    public class StructuredRemittance
    {
        public string ReferredDocumentType { get; set; } = string.Empty;
        public string ReferredDocumentNumber { get; set; } = string.Empty;
        public DateTime? ReferredDocumentDate { get; set; }
        public decimal? ReferredDocumentAmount { get; set; }
        public string CreditorReference { get; set; } = string.Empty;
        public string Invoicer { get; set; } = string.Empty;
        public string Invoicee { get; set; } = string.Empty;
        public string AdditionalRemittanceInformation { get; set; } = string.Empty;
    }

    #endregion

    #region JPM Proprietary Models

    /// <summary>
    /// JPMorgan Chase proprietary payment instruction format
    /// </summary>
    public class JpmPaymentInstruction
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string ClientReference { get; set; } = string.Empty;
        public string PaymentType { get; set; } = "WIRE"; // WIRE, ACH, RTGS, BOOK
        public string Priority { get; set; } = "NORMAL"; // NORMAL, HIGH, URGENT
        public JpmDebitParty DebitParty { get; set; } = new();
        public JpmCreditParty CreditParty { get; set; } = new();
        public JpmPaymentAmount PaymentAmount { get; set; } = new();
        public JpmChargeDetails ChargeDetails { get; set; } = new();
        public JpmComplianceInfo ComplianceInfo { get; set; } = new();
        public JpmRoutingInfo RoutingInfo { get; set; } = new();
        public string ValueDate { get; set; } = DateTime.UtcNow.ToString("yyyy-MM-dd");
        public string Purpose { get; set; } = string.Empty;
        public string RemittanceInfo { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public string Status { get; set; } = "PENDING";
    }

    public class JpmDebitParty
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string BIC { get; set; } = "CHASUS33"; // JPMorgan Chase BIC
        public string RoutingNumber { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
        public string Country { get; set; } = "US";
    }

    public class JpmCreditParty
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string BIC { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BankAddress { get; set; } = string.Empty;
        public string BeneficiaryAddress { get; set; } = string.Empty;
        public string Country { get; set; } = string.Empty;
    }

    public class JpmPaymentAmount
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public decimal? EquivalentAmount { get; set; }
        public string EquivalentCurrency { get; set; } = string.Empty;
        public decimal? ExchangeRate { get; set; }
        public DateTime? RateTimestamp { get; set; }
    }

    public class JpmChargeDetails
    {
        public string ChargeBearer { get; set; } = "SHA"; // OUR, BEN, SHA
        public decimal? DebitCharges { get; set; }
        public decimal? CreditCharges { get; set; }
        public string ChargeAccount { get; set; } = string.Empty;
    }

    public class JpmComplianceInfo
    {
        public string SanctionsScreeningStatus { get; set; } = "PENDING";
        public string AmlStatus { get; set; } = "PENDING";
        public string KycStatus { get; set; } = "VERIFIED";
        public string FatfComplianceStatus { get; set; } = "COMPLIANT";
        public string OfacScreeningResult { get; set; } = "CLEAR";
        public List<string> ComplianceFlags { get; set; } = new();
        public DateTime? ScreeningTimestamp { get; set; }
        public string ScreeningReference { get; set; } = string.Empty;
    }

    public class JpmRoutingInfo
    {
        public string CorrespondentBank { get; set; } = string.Empty;
        public string CorrespondentBIC { get; set; } = string.Empty;
        public string IntermediaryBank { get; set; } = string.Empty;
        public string IntermediaryBIC { get; set; } = string.Empty;
        public string ClearingChannel { get; set; } = "FEDWIRE"; // FEDWIRE, CHIPS, SWIFT, ACH
        public string SettlementMethod { get; set; } = "CLRG";
    }

    /// <summary>
    /// JPMorgan Chase payment status response
    /// </summary>
    public class JpmPaymentStatus
    {
        public string InstructionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string StatusReason { get; set; } = string.Empty;
        public DateTime StatusTimestamp { get; set; } = DateTime.UtcNow;
        public JpmSettlementInfo SettlementInfo { get; set; } = new();
        public List<JpmStatusEvent> StatusHistory { get; set; } = new();
        public JpmTraceInfo TraceInfo { get; set; } = new();
    }

    public class JpmSettlementInfo
    {
        public string SettlementStatus { get; set; } = string.Empty;
        public DateTime? SettlementDate { get; set; }
        public string SettlementReference { get; set; } = string.Empty;
        public decimal? SettledAmount { get; set; }
        public string SettledCurrency { get; set; } = string.Empty;
        public string ClearingSystemReference { get; set; } = string.Empty;
    }

    public class JpmStatusEvent
    {
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string Status { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string Actor { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class JpmTraceInfo
    {
        public string TraceId { get; set; } = string.Empty;
        public List<JpmTraceHop> Hops { get; set; } = new();
        public string CurrentLocation { get; set; } = string.Empty;
        public DateTime LastUpdate { get; set; } = DateTime.UtcNow;
    }

    public class JpmTraceHop
    {
        public int Sequence { get; set; }
        public string Institution { get; set; } = string.Empty;
        public string BIC { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Action { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    #endregion

    #region Sandbox Models

    /// <summary>
    /// JPM Sandbox configuration
    /// </summary>
    public class JpmSandboxConfig
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string Environment { get; set; } = "SANDBOX";
        // PRODUCTION: Simulation flags default to false - must be explicitly enabled for sandbox environments only
        public bool EnableLedgerSimulation { get; set; } = false;
        public bool EnableNostroVostroMirror { get; set; } = true;
        public bool EnableStuckLedgerDiagnostics { get; set; } = true;
        // PRODUCTION: Callback simulation defaults to false - must be explicitly enabled for sandbox environments only
        public bool EnableCallbackSimulation { get; set; } = false;
        public bool EnableTraceLogging { get; set; } = true;
        public int SimulatedLatencyMs { get; set; } = 100;
        public decimal SimulatedFailureRate { get; set; } = 0.0m; // 0% failure in production
        public Dictionary<string, decimal> AccountBalances { get; set; } = new();
        public List<string> EnabledFeatures { get; set; } = new();
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Sandbox ledger entry
    /// </summary>
    public class SandboxLedgerEntry
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string AccountId { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty; // NOSTRO, VOSTRO, INTERNAL
        public string TransactionId { get; set; } = string.Empty;
        public decimal DebitAmount { get; set; }
        public decimal CreditAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public decimal RunningBalance { get; set; }
        public string Narrative { get; set; } = string.Empty;
        public string ValueDate { get; set; } = string.Empty;
        public string BookingDate { get; set; } = string.Empty;
        public string Status { get; set; } = "POSTED"; // PENDING, POSTED, REVERSED
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Nostro/Vostro account mirror
    /// </summary>
    public class NostroVostroMirror
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string NostroAccountId { get; set; } = string.Empty;
        public string VostroAccountId { get; set; } = string.Empty;
        public string CorrespondentBank { get; set; } = string.Empty;
        public string CorrespondentBIC { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
        public decimal NostroBalance { get; set; }
        public decimal VostroBalance { get; set; }
        public decimal ExpectedBalance { get; set; }
        public decimal Variance { get; set; }
        public string ReconciliationStatus { get; set; } = "MATCHED"; // MATCHED, VARIANCE, PENDING
        public DateTime LastReconciled { get; set; } = DateTime.UtcNow;
        public List<NostroVostroTransaction> PendingTransactions { get; set; } = new();
    }

    public class NostroVostroTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Direction { get; set; } = string.Empty; // INBOUND, OUTBOUND
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Status { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        public string Reference { get; set; } = string.Empty;
    }

    /// <summary>
    /// Stuck ledger diagnostic result
    /// </summary>
    public class StuckLedgerDiagnostic
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string TransactionId { get; set; } = string.Empty;
        public string StuckReason { get; set; } = string.Empty;
        public string StuckLocation { get; set; } = string.Empty;
        public TimeSpan StuckDuration { get; set; }
        public string RecommendedAction { get; set; } = string.Empty;
        public bool CanForceRelease { get; set; }
        public List<string> BlockingConditions { get; set; } = new();
        public List<string> RequiredApprovals { get; set; } = new();
        public Dictionary<string, object> DiagnosticData { get; set; } = new();
        public DateTime DiagnosedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Forced release request
    /// </summary>
    public class ForcedReleaseRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string DiagnosticId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string AuthorizedBy { get; set; } = string.Empty;
        public List<string> Approvers { get; set; } = new();
        public bool BypassComplianceCheck { get; set; } = false;
        public bool BypassBalanceCheck { get; set; } = false;
        public string OverrideCode { get; set; } = string.Empty;
        public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Forced release result
    /// </summary>
    public class ForcedReleaseResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string ReleaseId { get; set; } = string.Empty;
        public string NewStatus { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public List<string> ActionsPerformed { get; set; } = new();
        public DateTime ReleasedAt { get; set; } = DateTime.UtcNow;
        public string AuditTrailId { get; set; } = string.Empty;
    }

    /// <summary>
    /// Sandbox callback event
    /// </summary>
    public class SandboxCallback
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string EventType { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CallbackUrl { get; set; } = string.Empty;
        public Dictionary<string, object> Payload { get; set; } = new();
        public int RetryCount { get; set; }
        public string DeliveryStatus { get; set; } = "PENDING"; // PENDING, DELIVERED, FAILED
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? DeliveredAt { get; set; }
    }

    /// <summary>
    /// Sandbox trace log entry
    /// </summary>
    public class SandboxTraceLog
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string TransactionId { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public string Component { get; set; } = string.Empty;
        public string Level { get; set; } = "INFO"; // DEBUG, INFO, WARN, ERROR
        public string Message { get; set; } = string.Empty;
        public Dictionary<string, object> Data { get; set; } = new();
        public TimeSpan Duration { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    #endregion

    #region API Request/Response Models

    public class JpmPaymentRequest
    {
        public string ClientReference { get; set; } = string.Empty;
        public string PaymentType { get; set; } = "WIRE";
        public string Priority { get; set; } = "NORMAL";
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string DebitAccountNumber { get; set; } = string.Empty;
        public string CreditAccountNumber { get; set; } = string.Empty;
        public string CreditAccountName { get; set; } = string.Empty;
        public string CreditBankBIC { get; set; } = string.Empty;
        public string CreditBankName { get; set; } = string.Empty;
        public string CreditBankCountry { get; set; } = string.Empty;
        public string ChargeBearer { get; set; } = "SHA";
        public string Purpose { get; set; } = string.Empty;
        public string RemittanceInfo { get; set; } = string.Empty;
        public string ValueDate { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
    }

    public class JpmPaymentResponse
    {
        public bool Success { get; set; }
        public string InstructionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public Pacs008Message? Pacs008 { get; set; }
        public JpmPaymentInstruction? PaymentInstruction { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string UllBroadcastId { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
        public string? Error { get; set; }
    }

    public class JpmStatusRequest
    {
        public string InstructionId { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public bool IncludeTrace { get; set; } = true;
        public bool IncludeHistory { get; set; } = true;
    }

    public class JpmStatusResponse
    {
        public bool Success { get; set; }
        public JpmPaymentStatus? PaymentStatus { get; set; }
        public string? Error { get; set; }
    }

    public class JpmSandboxRequest
    {
        public string Operation { get; set; } = string.Empty; // CREATE, RESET, CONFIGURE
        public JpmSandboxConfig? Config { get; set; }
        public Dictionary<string, decimal>? InitialBalances { get; set; }
    }

    public class JpmSandboxResponse
    {
        public bool Success { get; set; }
        public string SandboxId { get; set; } = string.Empty;
        public JpmSandboxConfig? Config { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class JpmDiagnosticRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool IncludeLedgerAnalysis { get; set; } = true;
        public bool IncludeNostroVostroCheck { get; set; } = true;
        public bool IncludeComplianceCheck { get; set; } = true;
    }

    public class JpmDiagnosticResponse
    {
        public bool Success { get; set; }
        public StuckLedgerDiagnostic? Diagnostic { get; set; }
        public NostroVostroMirror? NostroVostroStatus { get; set; }
        public List<SandboxLedgerEntry>? LedgerEntries { get; set; }
        public string? Error { get; set; }
    }

    public class JpmVisibilityRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public bool IncludeOmniView { get; set; } = true;
        public bool IncludeUvLick { get; set; } = true;
        public bool IncludeLedgerTrace { get; set; } = true;
        public int TraceLevels { get; set; } = 5;
    }

    public class JpmVisibilityResponse
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public JpmOmniViewData? OmniViewData { get; set; }
        public JpmUvLickData? UvLickData { get; set; }
        public List<JpmLedgerTrace>? LedgerTraces { get; set; }
        public string? Error { get; set; }
    }

    public class JpmOmniViewData
    {
        public string ViewId { get; set; } = string.Empty;
        public string TransactionStatus { get; set; } = string.Empty;
        public string ApoState { get; set; } = string.Empty; // VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceVault { get; set; } = string.Empty;
        public string DestinationVault { get; set; } = string.Empty;
        public List<string> VisibilityLayers { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
        public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    }

    public class JpmUvLickData
    {
        public string LickId { get; set; } = string.Empty;
        public string SignatureStatus { get; set; } = string.Empty;
        public List<string> RequiredSigners { get; set; } = new();
        public List<string> CompletedSigners { get; set; } = new();
        public int SignatureThreshold { get; set; }
        public string AuthenticationLevel { get; set; } = string.Empty;
        public bool IsAuthenticated { get; set; }
        public DateTime AuthenticatedAt { get; set; }
    }

    public class JpmLedgerTrace
    {
        public int Level { get; set; }
        public string TraceType { get; set; } = string.Empty; // HUMMINGBIRD, SNIFFSNIFF, DEEP_LEDGER
        public string Component { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public Dictionary<string, object> Data { get; set; } = new();
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    }

    #endregion
}
