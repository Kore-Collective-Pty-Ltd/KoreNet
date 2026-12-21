using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public class MT199Request
    {
        [Required]
        public string MessageId { get; set; } = string.Empty;
        
        public string RelatedReference { get; set; } = string.Empty;
        
        [Required]
        public List<string> Narrative { get; set; } = new();
        
        public string SenderBic { get; set; } = string.Empty;
        
        public string ReceiverBic { get; set; } = string.Empty;
        
        public Dictionary<string, string> AuthorizedOfficers { get; set; } = new();
        
        public string DigitalStamp { get; set; } = string.Empty;
    }

    public class MT199Response
    {
        public bool Success { get; set; }
        public string MessageId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }
}
