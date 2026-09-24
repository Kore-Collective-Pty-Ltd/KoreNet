using System;

namespace Common.Fabric.Crypto
{
    public interface IKeyRotationPolicy
    {
        TimeSpan RootKeyRotation { get; }
        TimeSpan TransactionKeyRotation { get; }
        TimeSpan BackupKeyRotation { get; }
        DateTimeOffset NextRotation(DateTimeOffset lastRotated, string keyType);
    }
}
