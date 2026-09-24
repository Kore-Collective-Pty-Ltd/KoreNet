using System.ComponentModel.DataAnnotations;
using System.Text.Json;

namespace Sentinel.Core.Models;

public class KrptTrigger
{
    public Guid Id { get; set; } = Guid.NewGuid();
    
    [Required] 
    public string Type { get; set; } = string.Empty; // payment_instruction|infra_deployment|etc
    
    [Required] 
    public string ActionRequired { get; set; } = string.Empty;
    
    // Never self-populate: an unsigned trigger must fail signature and compliance checks, not pass them.
    [Required] 
    public byte[] Signature { get; set; } = Array.Empty<byte>();
    
    public Guid SignerId { get; set; }
    
    public JsonElement Payload { get; set; }
    
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}
