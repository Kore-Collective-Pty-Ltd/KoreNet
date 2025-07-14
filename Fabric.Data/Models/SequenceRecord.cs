using System;
using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Models
{
    public class SequenceRecord
    {
        public string Type { get; set; } = string.Empty;
        public string MonthYear { get; set; } = string.Empty;
        public long CurrentValue { get; set; }
        public long MaxValue { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public bool IsActive { get; set; } = true;
    }
}
