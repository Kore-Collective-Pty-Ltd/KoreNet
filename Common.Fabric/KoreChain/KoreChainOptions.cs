namespace Common.Fabric.KoreChain
{
    public sealed class KoreChainOptions
    {
        public string Endpoint { get; set; } = "";
        public string Network { get; set; } = "KoreChain";
        public string Transport { get; set; } = "http";
        public bool UseMtls { get; set; } = false;
        public string? ApiKey { get; set; }
        public string? ApiKeyHeader { get; set; } = "Authorization";
        public string? ClientCertPath { get; set; }
        public string? ClientKeyPath { get; set; }
        public string? CaCertPath { get; set; }
        public int TimeoutSeconds { get; set; } = 120;
        public string? ApiKeySecretName { get; set; } = "JWT-API-KEY";
    }
}
