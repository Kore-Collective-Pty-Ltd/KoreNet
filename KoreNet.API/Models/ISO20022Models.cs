using System.ComponentModel.DataAnnotations;
using System.Xml.Serialization;

namespace KoreNet.API.Models.ISO20022
{
    using PartyInfo = PartyIdentification;
    
    [XmlRoot("Document", Namespace = "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09")]
    public class Pain001Document
    {
        [XmlElement("CstmrCdtTrfInitn")]
        public CustomerCreditTransferInitiation CustomerCreditTransferInitiation { get; set; } = new();
    }

    public class CustomerCreditTransferInitiation
    {
        [XmlElement("GrpHdr")]
        public GroupHeader GroupHeader { get; set; } = new();

        [XmlElement("PmtInf")]
        public List<PaymentInstruction> PaymentInstructions { get; set; } = new();
    }

    public class GroupHeader
    {
        [XmlElement("MsgId")]
        public string MessageId { get; set; } = string.Empty;

        [XmlElement("CreDtTm")]
        public DateTime CreationDateTime { get; set; }

        [XmlElement("NbOfTxs")]
        public string NumberOfTransactions { get; set; } = "1";

        [XmlElement("CtrlSum")]
        public decimal? ControlSum { get; set; }

        [XmlElement("InitgPty")]
        public PartyIdentification InitiatingParty { get; set; } = new();
    }

    public class PaymentInstruction
    {
        [XmlElement("PmtInfId")]
        public string PaymentInformationId { get; set; } = string.Empty;

        [XmlElement("PmtMtd")]
        public string PaymentMethod { get; set; } = "TRF"; // Transfer

        [XmlElement("ReqdExctnDt")]
        public DateTime RequestedExecutionDate { get; set; }

        [XmlElement("Dbtr")]
        public PartyIdentification Debtor { get; set; } = new();

        [XmlElement("DbtrAcct")]
        public CashAccount DebtorAccount { get; set; } = new();

        [XmlElement("DbtrAgt")]
        public FinancialInstitution DebtorAgent { get; set; } = new();

        [XmlElement("CdtTrfTxInf")]
        public List<CreditTransferTransaction> CreditTransferTransactions { get; set; } = new();
    }

    
    [XmlRoot("Document", Namespace = "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08")]
    public class Pacs008Document
    {
        [XmlElement("FIToFICstmrCdtTrf")]
        public FIToFICustomerCreditTransfer FIToFICustomerCreditTransfer { get; set; } = new();
    }

    public class FIToFICustomerCreditTransfer
    {
        [XmlElement("GrpHdr")]
        public GroupHeader GroupHeader { get; set; } = new();

        [XmlElement("CdtTrfTxInf")]
        public List<CreditTransferTransaction> CreditTransferTransactions { get; set; } = new();
    }

    public class CreditTransferTransaction
    {
        [XmlElement("PmtId")]
        public PaymentIdentification PaymentIdentification { get; set; } = new();

        [XmlElement("IntrBkSttlmAmt")]
        public ActiveCurrencyAndAmount InterbankSettlementAmount { get; set; } = new();

        [XmlElement("ChrgBr")]
        public string ChargeBearer { get; set; } = "SLEV"; // Shared

        [XmlElement("CdtrAgt")]
        public FinancialInstitution CreditorAgent { get; set; } = new();

        [XmlElement("Cdtr")]
        public PartyIdentification Creditor { get; set; } = new();

        [XmlElement("CdtrAcct")]
        public CashAccount CreditorAccount { get; set; } = new();

        [XmlElement("RmtInf")]
        public RemittanceInformation? RemittanceInformation { get; set; }
    }

    public class PaymentIdentification
    {
        [XmlElement("InstrId")]
        public string InstructionId { get; set; } = string.Empty;

        [XmlElement("EndToEndId")]
        public string EndToEndId { get; set; } = string.Empty;

        [XmlElement("TxId")]
        public string TransactionId { get; set; } = string.Empty;

        [XmlElement("UETR")]
        public string UETR { get; set; } = string.Empty; // Unique End-to-End Transaction Reference
    }

    public class PartyIdentification
    {
        [XmlElement("Nm")]
        public string Name { get; set; } = string.Empty;

        [XmlElement("PstlAdr")]
        public PostalAddress? PostalAddress { get; set; }

        [XmlElement("Id")]
        public Party? Id { get; set; }
    }

    public class PostalAddress
    {
        [XmlElement("Ctry")]
        public string Country { get; set; } = string.Empty;

        [XmlElement("AdrLine")]
        public List<string> AddressLines { get; set; } = new();
    }

    public class Party
    {
        [XmlElement("OrgId")]
        public OrganisationIdentification? OrganisationIdentification { get; set; }
    }

    public class OrganisationIdentification
    {
        [XmlElement("Othr")]
        public List<GenericIdentification> Other { get; set; } = new();
    }

    public class GenericIdentification
    {
        [XmlElement("Id")]
        public string Id { get; set; } = string.Empty;

        [XmlElement("SchmeNm")]
        public SchemeName? SchemeName { get; set; }
    }

    public class SchemeName
    {
        [XmlElement("Cd")]
        public string Code { get; set; } = string.Empty;
    }

    public class CashAccount
    {
        [XmlElement("Id")]
        public AccountIdentification Id { get; set; } = new();

        [XmlElement("Ccy")]
        public string? Currency { get; set; }
    }

    public class AccountIdentification
    {
        [XmlElement("IBAN")]
        public string? IBAN { get; set; }

        [XmlElement("Othr")]
        public GenericAccountIdentification? Other { get; set; }
    }

    public class GenericAccountIdentification
    {
        [XmlElement("Id")]
        public string Id { get; set; } = string.Empty;
    }

    public class FinancialInstitution
    {
        [XmlElement("FinInstnId")]
        public FinancialInstitutionIdentification FinancialInstitutionId { get; set; } = new();
    }

    public class FinancialInstitutionIdentification
    {
        [XmlElement("BICFI")]
        public string? BIC { get; set; }

        [XmlElement("Nm")]
        public string? Name { get; set; }

        [XmlElement("PstlAdr")]
        public PostalAddress? PostalAddress { get; set; }
    }

    public class ActiveCurrencyAndAmount
    {
        [XmlAttribute("Ccy")]
        public string Currency { get; set; } = string.Empty;

        [XmlText]
        public decimal Value { get; set; }
    }

    public class RemittanceInformation
    {
        [XmlElement("Ustrd")]
        public List<string> Unstructured { get; set; } = new();

        [XmlElement("Strd")]
        public List<StructuredRemittanceInformation>? Structured { get; set; }
    }

    public class StructuredRemittanceInformation
    {
        [XmlElement("RfrdDocInf")]
        public ReferredDocumentInformation? ReferredDocumentInformation { get; set; }
    }

    public class ReferredDocumentInformation
    {
        [XmlElement("Tp")]
        public DocumentType? Type { get; set; }

        [XmlElement("Nb")]
        public string? Number { get; set; }
    }

    public class DocumentType
    {
        [XmlElement("CdOrPrtry")]
        public CodeOrProprietary CodeOrProprietary { get; set; } = new();
    }

    public class CodeOrProprietary
    {
        [XmlElement("Cd")]
        public string? Code { get; set; }

        [XmlElement("Prtry")]
        public string? Proprietary { get; set; }
    }


    public class ISO20022PaymentRequest
    {
        [Required]
        public string EndToEndId { get; set; } = string.Empty;

        [Required]
        public string InstructionId { get; set; } = string.Empty;

        public string? UETR { get; set; } // Auto-generated if not provided

        [Required]
        public decimal Amount { get; set; }

        [Required]
        [RegularExpression("^[A-Z]{3}$")]
        public string Currency { get; set; } = string.Empty;

        [Required]
        public PartyDetails Debtor { get; set; } = new();

        [Required]
        public PartyDetails Creditor { get; set; } = new();

        public string? RemittanceInformation { get; set; }

        public List<string> Signers { get; set; } = new();

        public bool ApprovedExecution { get; set; } = false;
    }

    public class PartyDetails
    {
        [Required]
        public string Name { get; set; } = string.Empty;

        public string? IBAN { get; set; }

        public string? AccountNumber { get; set; }

        [Required]
        [RegularExpression("^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")]
        public string BIC { get; set; } = string.Empty;

        [Required]
        [RegularExpression("^[A-Z]{2}$")]
        public string Country { get; set; } = string.Empty;

        public string? AddressLine1 { get; set; }

        public string? AddressLine2 { get; set; }
    }

    public class ISO20022PaymentResponse
    {
        public bool Success { get; set; }

        public string MessageId { get; set; } = string.Empty;

        public string TransactionId { get; set; } = string.Empty;

        public string UETR { get; set; } = string.Empty;

        public string Status { get; set; } = string.Empty;

        public string? Error { get; set; }

        public Dictionary<string, string> ValidationResults { get; set; } = new();

        public Dictionary<string, string> EnrichmentResults { get; set; } = new();

        public GpiTrackingInfo? GpiTracking { get; set; }
    }

    public class GpiTrackingInfo
    {
        public string UETR { get; set; } = string.Empty;

        public string Status { get; set; } = string.Empty;

        public DateTime LastUpdated { get; set; }

        public List<GpiStatusUpdate> StatusHistory { get; set; } = new();
    }

    public class GpiStatusUpdate
    {
        public string Status { get; set; } = string.Empty;

        public DateTime Timestamp { get; set; }

        public string? BIC { get; set; }

        public string? Message { get; set; }
    }
}
