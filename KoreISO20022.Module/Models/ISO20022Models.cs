using System;
using System.Collections.Generic;
using System.Xml.Serialization;

namespace KoreISO20022.Module.Models;

public class PACS008Message
{
    [XmlElement("GrpHdr")]
    public GroupHeader GrpHdr { get; set; } = new();
    
    [XmlElement("CdtTrfTxInf")]
    public CreditTransferTransactionInformation CdtTrfTxInf { get; set; } = new();
}

public class PACS002Message
{
    [XmlElement("GrpHdr")]
    public GroupHeader GrpHdr { get; set; } = new();
    
    [XmlElement("TxInfAndSts")]
    public TransactionInformationAndStatus TxInfAndSts { get; set; } = new();
}

public class GroupHeader
{
    [XmlElement("MsgId")]
    public string MsgId { get; set; } = string.Empty;
    
    [XmlElement("CreDtTm")]
    public DateTime CreDtTm { get; set; }
    
    [XmlElement("NbOfTxs")]
    public string NbOfTxs { get; set; } = "1";
    
    [XmlElement("SttlmInf")]
    public SettlementInformation SttlmInf { get; set; } = new();
}

public class SettlementInformation
{
    [XmlElement("SttlmMtd")]
    public string SttlmMtd { get; set; } = "CLRG";
    
    [XmlElement("SttlmAcct")]
    public SettlementAccount SttlmAcct { get; set; } = new();
}

public class SettlementAccount
{
    [XmlElement("Id")]
    public AccountIdentification Id { get; set; } = new();
}

public class AccountIdentification
{
    [XmlElement("Othr")]
    public OtherIdentification Othr { get; set; } = new();
}

public class OtherIdentification
{
    [XmlElement("Id")]
    public string Id { get; set; } = string.Empty;
    
    [XmlElement("SchmeNm")]
    public SchemeName SchmeNm { get; set; } = new();
}

public class SchemeName
{
    [XmlElement("Cd")]
    public string Cd { get; set; } = string.Empty;
}

public class CreditTransferTransactionInformation
{
    [XmlElement("PmtId")]
    public PaymentIdentification PmtId { get; set; } = new();
    
    [XmlElement("IntrBkSttlmAmt")]
    public ActiveCurrencyAndAmount IntrBkSttlmAmt { get; set; } = new();
    
    [XmlElement("InstgAgt")]
    public BranchAndFinancialInstitutionIdentification InstgAgt { get; set; } = new();
    
    [XmlElement("InstdAgt")]
    public BranchAndFinancialInstitutionIdentification InstdAgt { get; set; } = new();
    
    [XmlElement("Dbtr")]
    public PartyIdentification Dbtr { get; set; } = new();
    
    [XmlElement("DbtrAcct")]
    public CashAccount DbtrAcct { get; set; } = new();
    
    [XmlElement("Cdtr")]
    public PartyIdentification Cdtr { get; set; } = new();
    
    [XmlElement("CdtrAcct")]
    public CashAccount CdtrAcct { get; set; } = new();
    
    [XmlElement("RmtInf")]
    public RemittanceInformation RmtInf { get; set; } = new();
}

public class PaymentIdentification
{
    [XmlElement("InstrId")]
    public string InstrId { get; set; } = string.Empty;
    
    [XmlElement("EndToEndId")]
    public string EndToEndId { get; set; } = string.Empty;
    
    [XmlElement("TxId")]
    public string TxId { get; set; } = string.Empty;
    
    [XmlElement("UETR")]
    public string UETR { get; set; } = string.Empty;
}

public class ActiveCurrencyAndAmount
{
    [XmlAttribute("Ccy")]
    public string Ccy { get; set; } = string.Empty;
    
    [XmlText]
    public decimal Value { get; set; }
}

public class BranchAndFinancialInstitutionIdentification
{
    [XmlElement("FinInstnId")]
    public FinancialInstitutionIdentification FinInstnId { get; set; } = new();
}

public class FinancialInstitutionIdentification
{
    [XmlElement("BICFI")]
    public string BICFI { get; set; } = string.Empty;
    
    [XmlElement("Nm")]
    public string Nm { get; set; } = string.Empty;
}

public class PartyIdentification
{
    [XmlElement("Nm")]
    public string Nm { get; set; } = string.Empty;
    
    [XmlElement("PstlAdr")]
    public PostalAddress PstlAdr { get; set; } = new();
}

public class PostalAddress
{
    [XmlElement("Ctry")]
    public string Ctry { get; set; } = string.Empty;
    
    [XmlElement("AdrLine")]
    public List<string> AdrLine { get; set; } = new();
}

public class CashAccount
{
    [XmlElement("Id")]
    public AccountIdentification2 Id { get; set; } = new();
}

public class AccountIdentification2
{
    [XmlElement("Othr")]
    public OtherIdentification Othr { get; set; } = new();
}

public class RemittanceInformation
{
    [XmlElement("Ustrd")]
    public List<string> Ustrd { get; set; } = new();
}

public class TransactionInformationAndStatus
{
    [XmlElement("StsId")]
    public string StsId { get; set; } = string.Empty;
    
    [XmlElement("OrgnlInstrId")]
    public string OrgnlInstrId { get; set; } = string.Empty;
    
    [XmlElement("OrgnlEndToEndId")]
    public string OrgnlEndToEndId { get; set; } = string.Empty;
    
    [XmlElement("TxSts")]
    public string TxSts { get; set; } = string.Empty;
    
    [XmlElement("StsRsnInf")]
    public StatusReasonInformation StsRsnInf { get; set; } = new();
}

public class StatusReasonInformation
{
    [XmlElement("Rsn")]
    public Reason Rsn { get; set; } = new();
}

public class Reason
{
    [XmlElement("Cd")]
    public string Cd { get; set; } = string.Empty;
}

public class BitcoinSwiftBridgeRequest
{
    public string Txid { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string SenderAccount { get; set; } = string.Empty;
    public string ReceiverAccount { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Bridge { get; set; } = "BTC-FIAT";
    public ISO20022Message? IsoMessage { get; set; }
}

public class ISO20022Message
{
    public string MsgType { get; set; } = "pacs.008";
    public string EndToEndId { get; set; } = string.Empty;
    public string InstructingAgent { get; set; } = string.Empty;
    public string InstructedAgent { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
}

public class BridgeValidationResult
{
    public bool Success { get; set; }
    public string State { get; set; } = string.Empty;
    public BitcoinValidation? BitcoinValidation { get; set; }
    public SwiftValidation? SwiftValidation { get; set; }
    public string? ProofHash { get; set; }
    public DateTime Timestamp { get; set; }
    public string? ErrorMessage { get; set; }
}

public class BitcoinValidation
{
    public string Txid { get; set; } = string.Empty;
    public int Confirmations { get; set; }
    public bool Confirmed { get; set; }
    public string MerkleRoot { get; set; } = string.Empty;
    public DateTime ValidatedAt { get; set; }
}

public class SwiftValidation
{
    public string Uetr { get; set; } = string.Empty;
    public bool AckReceived { get; set; }
    public string AckHash { get; set; } = string.Empty;
    public string SettlementStatus { get; set; } = string.Empty;
    public DateTime ValidatedAt { get; set; }
}

public class BridgeRelayConfiguration
{
    public string Chain { get; set; } = "bitcoin";
    public string Fiat { get; set; } = "swift";
    public string MapFile { get; set; } = "/config/bridge_map.json";
    public int ReconcileIntervalSeconds { get; set; } = 5;
    public int MinimumBitcoinConfirmations { get; set; } = 3;
    public bool EnableAutoReconciliation { get; set; } = true;
}

public class UnifiedAuditHash
{
    public string Txid { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public decimal Amount { get; set; }
    public string Hash { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
}
