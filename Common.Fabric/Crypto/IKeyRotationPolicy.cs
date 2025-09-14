using System;

namespace Common.Fabric.Crypto
{
    public interface IKeyRotationPolicy
    {
        TimeSpan RootKeyRotation { get; }
        TimeSpan TransactionKeyRotation { get; }
        TimeSpan BackupKeyRotation { get; }
    }

    public class DefaultKeyRotationPolicy : IKeyRotationPolicy
    {
        public TimeSpan RootKeyRotation => TimeSpan.FromDays(90);
        public TimeSpan TransactionKeyRotation => TimeSpan.FromHours(24);
        public TimeSpan BackupKeyRotation => TimeSpan.FromDays(180);
    }
}
