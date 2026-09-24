using System;
using System.Text.Json.Serialization;

namespace KoreNet.API.Models
{
    public class KoreIdIdentityDto
    {
        [JsonPropertyName("kore_id")]
        public string KoreId { get; set; } = string.Empty;

        [JsonPropertyName("entity_type")]
        public string EntityType { get; set; } = "individual";

        [JsonPropertyName("verification_level")]
        public string VerificationLevel { get; set; } = "basic";

        [JsonPropertyName("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [JsonPropertyName("last_updated")]
        public DateTime? LastUpdated { get; set; } = null;
    }

    public class KoreIdEntityDetailsDto
    {
        [JsonPropertyName("legal_name")]
        public string LegalName { get; set; } = string.Empty;

        [JsonPropertyName("registration_number")]
        public string? RegistrationNumber { get; set; }

        [JsonPropertyName("jurisdiction")]
        public string Jurisdiction { get; set; } = "US";

        [JsonPropertyName("incorporation_date")]
        public string? IncorporationDate { get; set; }

        [JsonPropertyName("business_type")]
        public string? BusinessType { get; set; }
    }

    public class KoreIdResponseDto
    {
        [JsonPropertyName("identity")]
        public KoreIdIdentityDto Identity { get; set; } = new();

        [JsonPropertyName("entity_details")]
        public KoreIdEntityDetailsDto EntityDetails { get; set; } = new();

        [JsonPropertyName("authorized_signatories")]
        public object[] AuthorizedSignatories { get; set; } = Array.Empty<object>();

        [JsonPropertyName("compliance")]
        public object Compliance { get; set; } = new
        {
            aml_status = "pending",
            sanctions_screening = "pending",
            risk_rating = "medium"
        };
    }
}
