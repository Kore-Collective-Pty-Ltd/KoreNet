using System.ComponentModel.DataAnnotations;
namespace Fabric.Data.Data.Models
{
    public class SequenceRecord
    {
        [Key] public string Type { get; set; }
        [Key] public string MonthYear { get; set; }
        public int CurrentId { get; set; }
    }
}
