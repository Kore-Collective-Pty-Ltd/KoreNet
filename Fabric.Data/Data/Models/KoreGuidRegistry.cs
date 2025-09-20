using System;
using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models
{
    public class KoreGuidRegistry
    {
        [Key]
        [StringLength(34)]
        public string DisplayId { get; set; } = string.Empty;

        [Required]
        public Guid FullGuid { get; set; }

        public string Metadata { get; set; } = string.Empty;

        
        [Required]
        public Guid FullGuid { get; set; }
        
        public string Metadata { get; set; } = string.Empty;
        
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }
}
