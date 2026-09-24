using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models
{
    public class KoreCurrency
    {
        [Key]
        [StringLength(3)]
        public string Code { get; set; } = string.Empty;

        
        [Required]
        [StringLength(3)]
        public string Hex { get; set; } = string.Empty;
    }
}
