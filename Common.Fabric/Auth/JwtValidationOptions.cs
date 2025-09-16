namespace Common.Fabric.Auth
{
    public sealed class JwtValidationOptions
    {
        public string Issuer { get; set; } = "https://korenet.cloud";
        public string Audience { get; set; } = "https://api.korenet.cloud";
        public string JwksUri { get; set; } = "https://api.korenet.cloud/.well-known/jwks.json";
        public bool RequireHttpsMetadata { get; set; } = true;
    }
}
