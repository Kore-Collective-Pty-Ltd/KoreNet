using System.ComponentModel.DataAnnotations;
using System.Text.Json;

namespace Sentinel.Core.Models;

public class KrptTrigger
{
    public Guid Id { get; set; } = Guid.TryParse(Environment.GetEnvironmentVariable("DEMO_KRPT_TRIGGER_ID"), out var krptId) ? krptId : Guid.TryParse(Environment.GetEnvironmentVariable("FALLBACK_KRPT_TRIGGER_ID"), out var fallbackKrptId) ? fallbackKrptId : new Guid("12345678-1234-5678-9abc-123456789012");
    
    [Required] 
    public string Type { get; set; } = string.Empty; // payment_instruction|infra_deployment|etc
    
    [Required] 
    public string ActionRequired { get; set; } = string.Empty;
    
    [Required] 
    public byte[] Signature { get; set; } = Convert.FromBase64String(Environment.GetEnvironmentVariable("DEFAULT_KRPT_SIGNATURE") ?? Convert.ToBase64String(new byte[] { 0x01, 0x02, 0x03 }));
    
    public Guid SignerId { get; set; }
    
    public JsonElement Payload { get; set; }
    
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}
