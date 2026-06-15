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
    InsufficientFunds = 0,
    AccountClosed = 1,
    AccountNotFound = 2,
    PaymentStopped = 3,
    ReferToDrawer = 4,
    BeneficiaryDeceased = 5,
    TechnicalError = 6,
    ComplianceReject = 7,
    DuplicatePayment = 8,
    AmountMismatch = 9,
    AuthorityRevoked = 10,
    BankSpecific = 11,
    Timeout = 12,
    PaymentSuccessful = 13
}
