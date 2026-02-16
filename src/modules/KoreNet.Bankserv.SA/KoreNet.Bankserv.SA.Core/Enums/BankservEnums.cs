namespace KoreNet.Bankserv.SA.Core.Enums;

public enum BankservFileType
{
    EftBatch = 0,
    RtcConfirmation = 1,
    ReturnFile = 2,
    SettlementConfirmation = 3,
    DebitOrderBatch = 4,
    NaedoCollection = 5
}

public enum BankservFileStatus
{
    Received = 0,
    Validated = 1,
    Processing = 2,
    Processed = 3,
    Failed = 4,
    Duplicate = 5
}

public enum BankservItemStatus
{
    Pending = 0,
    Accepted = 1,
    Rejected = 2,
    Returned = 3,
    Settled = 4,
    Disputed = 5
}

public enum BankservReturnReasonCategory
{
    PaymentSuccessful = 0,
    InsufficientFunds = 1,
    AccountClosed = 2,
    AccountNotFound = 3,
    PaymentStopped = 4,
    ReferToDrawer = 5,
    BeneficiaryDeceased = 6,
    TechnicalError = 7,
    ComplianceReject = 8,
    DuplicatePayment = 9,
    AmountMismatch = 10,
    AuthorityRevoked = 11,
    BankSpecific = 12,
    Timeout = 13
}
