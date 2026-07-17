using System;

namespace Common.Fabric.Crypto
{
    public class DefaultKeyRotationPolicy : IKeyRotationPolicy
    {
        public TimeSpan RootKeyRotation => TimeSpan.FromDays(90);
        public TimeSpan TransactionKeyRotation => TimeSpan.FromHours(24);
        public TimeSpan BackupKeyRotation => TimeSpan.FromDays(180);

        public DateTimeOffset NextRotation(DateTimeOffset lastRotated, string keyType)
        {
            return keyType switch
            {
                "root" => lastRotated.Add(RootKeyRotation),
                "tx" => lastRotated.Add(TransactionKeyRotation),
                "backup" => lastRotated.Add(BackupKeyRotation),
                _ => lastRotated.AddDays(30)
            };
        }
    }
}
