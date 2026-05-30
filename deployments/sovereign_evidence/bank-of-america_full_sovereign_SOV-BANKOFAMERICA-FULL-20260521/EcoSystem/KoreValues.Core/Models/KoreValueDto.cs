using System;

namespace KoreValues.Core.Models
{
    public class KoreValueDto
    {
        public Guid Id { get; set; }
        public string Key { get; set; } = null!;
        public string Value { get; set; } = null!;
        public DateTime CreatedUtc { get; set; }
    }
}
