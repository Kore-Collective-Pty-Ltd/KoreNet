namespace KoreGuard.Module.Models
{
    public class ThreatIntelligenceRequest
    {
        public string AccountKoreId { get; set; } = string.Empty;
        public string IpAddress { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
    }
}
