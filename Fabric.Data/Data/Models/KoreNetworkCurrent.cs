using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models
{
    public class KoreNetworkCurrent
    {
        [Key]
        [StringLength(8)]
        public string Code { get; set; } = string.Empty;
<<<<<<< HEAD

=======
        
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        [Required]
        public string Name { get; set; } = string.Empty;
    }
}
