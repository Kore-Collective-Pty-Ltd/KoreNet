namespace Common.Fabric.Audit
{
    /// <summary>
    /// Writes encrypted audit entries to durable storage.
    /// Separate from IAuditTrail so callers never bypass encryption.
    /// </summary>
    public interface IAuditPersistence
    {
        Task PersistAsync(string action, string encryptedPayload, string traceId);
    }
}
