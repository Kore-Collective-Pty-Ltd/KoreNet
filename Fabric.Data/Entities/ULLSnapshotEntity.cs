using System;

namespace Fabric.Data.Entities
{
    public class ULLSnapshotEntity
    {
        public Guid Id { get; set; }
        public DateTimeOffset Timestamp { get; set; }
        public decimal UllValue { get; set; }
        public decimal Aggregated { get; set; }
    }
}
