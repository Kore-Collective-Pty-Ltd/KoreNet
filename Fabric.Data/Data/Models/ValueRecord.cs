using System;
using System.ComponentModel.DataAnnotations;
namespace Fabric.Data.Data.Models
{
    public class ValueRecord
    {
        [Key] public int Id { get; set; }
        public string Key { get; set; }
        public string Value { get; set; }
        public string Owner { get; set; }
        public DateTime Updated { get; set; }
    }
}
