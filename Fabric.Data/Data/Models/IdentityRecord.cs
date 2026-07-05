using System;
using System.ComponentModel.DataAnnotations;
namespace Fabric.Data.Data.Models
{
    public class IdentityRecord
    {
        [Key] public string Id { get; set; } = string.Empty;
        public string Username { get; set; }
        public string Email { get; set; }
        public byte[] PasswordHash { get; set; }
        public byte[] PasswordSalt { get; set; }
        public DateTime CreatedAt { get; set; }
        public int DisplayNumber { get; set; }
    }
}
