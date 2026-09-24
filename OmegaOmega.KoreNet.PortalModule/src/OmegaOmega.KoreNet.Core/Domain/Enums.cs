namespace OmegaOmega.KoreNet.Core.Domain;

public enum UserRole
{
    Regulator,
    BankOps,
    Sovereign,
    Admin
}

public enum VisibilityStatus
{
    Initiated,
    Posted,
    VisibleToCustomer,
    SyncPending,
    Exception,
    InternalOnly
}
