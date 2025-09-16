using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models
{
    public class KoreSequence
    {
        [StringLength(4)]
        public string MonthYear { get; set; } = string.Empty;
<<<<<<< HEAD

        [StringLength(2)]
        public string CurrentType { get; set; } = string.Empty;

        [StringLength(1)]
        public string Treasury { get; set; } = string.Empty;

        [StringLength(5)]
        public string Network { get; set; } = string.Empty;

        [StringLength(3)]
        public string Currency { get; set; } = string.Empty;

=======
        
        [StringLength(2)]
        public string CurrentType { get; set; } = string.Empty;
        
        [StringLength(1)]
        public string Treasury { get; set; } = string.Empty;
        
        [StringLength(5)]
        public string Network { get; set; } = string.Empty;
        
        [StringLength(3)]
        public string Currency { get; set; } = string.Empty;
        
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
        public int ParentSequence { get; set; }
        public int CurrentSequence { get; set; }
    }
}
