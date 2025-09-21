using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models
{
    public class KoreNetwork
    {
        [Key]
        [StringLength(5)]
        public string Code { get; set; } = string.Empty;

        
        [Required]
        public string Name { get; set; } = string.Empty;
    }
}
