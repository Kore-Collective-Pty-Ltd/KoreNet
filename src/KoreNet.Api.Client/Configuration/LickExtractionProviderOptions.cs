namespace KoreNet.Api.Client.Configuration;

public sealed class LickExtractionProviderOptions
{
    public const string SectionName = "KoreNet:LickExtraction:Providers";

    public string JwtTokenEnvironmentVariable { get; set; } = "KORENET_JWT_TOKEN";
    public string JwtSecretEnvironmentVariable { get; set; } = "KORENET_JWT_SECRET";
    public string LickHmacKeyEnvironmentVariable { get; set; } = "KORE_LICK_HMAC_KEY";
    public string JwtIssuer { get; set; } = "korenet.cloud";
    public string JwtAudience { get; set; } = "api.korenet.cloud";
    public string ServicePrincipalId { get; set; } = "korenet-lick-extraction-client";
    public int JwtLifetimeMinutes { get; set; } = 60;
    public int QuorumSignatoryCount { get; set; } = 4;
}
