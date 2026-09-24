using System;

namespace KoreNet.API.Models
{
    public class BiometricExtractionRequest
    {
        public string ImageData { get; set; } = string.Empty;
        public string ImageFormat { get; set; } = "base64";
        public string ClaimId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public string ExtractionType { get; set; } = "FACIAL_RECOGNITION";
    }

    public class DocumentValidationRequest
    {
        public string DocumentImageData { get; set; } = string.Empty;
        public string DocumentType { get; set; } = "ID_DOCUMENT";
        public string ClaimId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public bool RequireOCR { get; set; } = true;
    }

    public class BiometricExtractionResult
    {
        public bool Success { get; set; }
        public string BiometricHash { get; set; } = string.Empty;
        public double ConfidenceScore { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
    }

    public class DocumentValidationResult
    {
        public bool IsValid { get; set; }
        public string DocumentType { get; set; } = string.Empty;
        public string ExtractedText { get; set; } = string.Empty;
        public double ValidationScore { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
    }
}
