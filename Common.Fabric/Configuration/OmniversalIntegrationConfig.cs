using System.Collections.Generic;

namespace Common.Fabric.Configuration
{
    public class OmniversalIntegrationConfig
    {
        public bool EnableHttp2 { get; set; } = true;
        public bool EnableGrpc { get; set; } = true;
        public bool EnableTls { get; set; } = true;
        public bool EnableMtls { get; set; } = true;
        public bool EnableZeroTrust { get; set; } = true;
        public bool EnableLickAuth { get; set; } = true;
        public bool EnableUniversalLick { get; set; } = true;
        public bool EnableJwtAuth { get; set; } = true;
        public bool EnableKoreId { get; set; } = true;
        public bool EnableAiMl { get; set; } = true;
        public bool EnableNvidiaAiFoundry { get; set; } = true;
        public bool EnableEscrowSmartContracts { get; set; } = true;
        public bool EnableOrchestration { get; set; } = true;
        public bool EnableCrossModuleIntegration { get; set; } = true;
        public bool EnableUniversalVisibility { get; set; } = true;
        public bool EnableSentinelPersonas { get; set; } = true;
        public bool EnableWatchdog { get; set; } = true;
        
        public List<string> PersonaLevels { get; set; } = new List<string>
        {
            "standard", "advanced", "expert", "master", "enterprise", "world-expert", "military"
        };
        
        public List<string> ToolboxItems { get; set; } = new List<string>
        {
            "curl", "grpccurl", "korectl", "sentinelcli", "lick-cli", "wget", "jq", "yq"
        };
        
        public Dictionary<string, string> CrossModuleEndpoints { get; set; } = new Dictionary<string, string>
        {
            { "KoreRouter", "korerouter.korenet.svc.cluster.local:50051" },
            { "KoreOracle", "koreoracle.korenet.svc.cluster.local:50051" },
            { "KoreLedger", "koreledger.korenet.svc.cluster.local:50051" },
            { "KoreSettlement", "koresettlement.korenet.svc.cluster.local:50051" },
            { "KoreRelease", "korerelease.korenet.svc.cluster.local:50051" },
            { "ULL", "ull.korenet.svc.cluster.local:50051" },
            { "Symbolic", "symbolic.korenet.svc.cluster.local:50051" },
            { "Passport", "passport.korenet.svc.cluster.local:50051" },
            { "UFR", "ufr.korenet.svc.cluster.local:50051" },
            { "UPG", "upg.korenet.svc.cluster.local:50051" },
            { "UniversalVisibility", "universal-visibility.korenet.svc.cluster.local:50051" },
            { "KIP", "kip.korenet.svc.cluster.local:50051" },
            { "Watchdog", "watchdog.korenet.svc.cluster.local:50051" },
            { "Benjii", "benjii.korenet.svc.cluster.local:50051" },
            { "Sentinel", "sentinel.korenet.svc.cluster.local:50051" },
            { "Quest", "quest.korenet.svc.cluster.local:50051" },
            { "KoreHQ", "korehq.korenet.svc.cluster.local:50051" },
            { "KoreNation", "korenation.korenet.svc.cluster.local:50051" },
            { "KoreGuard", "koreguard.korenet.svc.cluster.local:50051" },
            { "KorePulse", "korepulse.korenet.svc.cluster.local:50051" },
            { "KoreDoctor", "koredoctor.korenet.svc.cluster.local:50051" },
            { "KoreNow", "korenow.korenet.svc.cluster.local:50051" },
            { "OneKore", "onekore.korenet.svc.cluster.local:50051" },
            { "KESF", "kesf.korenet.svc.cluster.local:50051" },
            { "GlobalMesh", "globalmesh.korenet.svc.cluster.local:50051" },
            { "FraudScoring", "koreguard.korenet.svc.cluster.local:50052" },
            { "AnomalyDetection", "koreguard.korenet.svc.cluster.local:50053" },
            { "AIInsights", "koreai.korenet.svc.cluster.local:50051" },
            { "Frontliners", "frontliners.korenet.svc.cluster.local:50051" },
            { "MASS", "mass.korenet.svc.cluster.local:50051" },
            { "Hummingbird", "hummingbird.korenet.svc.cluster.local:50051" },
            { "SaharaSands", "sahara-sands.korenet.svc.cluster.local:50051" },
            { "KoreIdentity", "koreidentity.korenet.svc.cluster.local:50051" },
            { "Remember", "remember.korenet.svc.cluster.local:50051" },
            { "KoreSovereignDAO", "koresovereigndao.korenet.svc.cluster.local:50051" },
            { "LPREDoctor", "lpre-doctor.korenet.svc.cluster.local:50051" },
            { "SniffSniff", "sniffsniff.korenet.svc.cluster.local:50051" },
            { "ITT", "itt.korenet.svc.cluster.local:50051" },
            { "KIPResync", "kip-resync.korenet.svc.cluster.local:50051" },
            { "Vaults", "vaults.korenet.svc.cluster.local:50051" },
            { "VaultsMaster", "vaults-master.korenet.svc.cluster.local:50051" },
            { "VaultsService", "vaults-service.korenet.svc.cluster.local:50051" },
            { "BenjiiCommandCenter", "benjii-command-center.korenet.svc.cluster.local:50051" },
            { "ControlCenter", "controlcenter.korenet.svc.cluster.local:50051" },
            { "KeyManagement", "keymanagement.korenet.svc.cluster.local:50051" }
        };
        
        public Http2Config Http2 { get; set; } = new Http2Config();
        public GrpcConfig Grpc { get; set; } = new GrpcConfig();
        public TlsConfig Tls { get; set; } = new TlsConfig();
        public ZeroTrustConfig ZeroTrust { get; set; } = new ZeroTrustConfig();
        public LickAuthConfig LickAuth { get; set; } = new LickAuthConfig();
        public JwtAuthConfig JwtAuth { get; set; } = new JwtAuthConfig();
        public AiMlConfig AiMl { get; set; } = new AiMlConfig();
    }
    
    public class Http2Config
    {
        public bool Enabled { get; set; } = true;
        public int MaxConcurrentStreams { get; set; } = 100;
        public int InitialWindowSize { get; set; } = 65535;
        public int MaxFrameSize { get; set; } = 16384;
        public int MaxHeaderListSize { get; set; } = 8192;
    }
    
    public class GrpcConfig
    {
        public bool Enabled { get; set; } = true;
        public int MaxReceiveMessageSize { get; set; } = 52428800; // 50MB
        public int MaxSendMessageSize { get; set; } = 52428800; // 50MB
        public int KeepAliveTime { get; set; } = 30;
        public int KeepAliveTimeout { get; set; } = 10;
        public bool PermitKeepAliveWithoutCalls { get; set; } = true;
    }
    
    public class TlsConfig
    {
        public bool Enabled { get; set; } = true;
        public bool RequireMutualTls { get; set; } = true;
        public string CertificatePath { get; set; } = "/etc/certs/tls.crt";
        public string KeyPath { get; set; } = "/etc/certs/tls.key";
        public string CaCertPath { get; set; } = "/etc/certs/ca.crt";
        public string TlsSecretName { get; set; } = "wildcardcloudcert";
        public List<string> AllowedProtocols { get; set; } = new List<string> { "TLSv1.2", "TLSv1.3" };
    }
    
    public class ZeroTrustConfig
    {
        public bool Enabled { get; set; } = true;
        public bool RequireCertificateValidation { get; set; } = true;
        public bool RequireIdentityVerification { get; set; } = true;
        public bool RequireRequestSigning { get; set; } = true;
        public int CertificateRotationDays { get; set; } = 90;
    }
    
    public class LickAuthConfig
    {
        public bool Enabled { get; set; } = true;
        public bool EnableUniversalLick { get; set; } = true;
        public string HmacAlgorithm { get; set; } = "HMACSHA256";
        public int TimestampToleranceSeconds { get; set; } = 300;
        public bool RequireBothLickTypes { get; set; } = true;
    }
    
    public class JwtAuthConfig
    {
        public bool Enabled { get; set; } = true;
        public string Issuer { get; set; } = "korenet.cloud";
        public string Audience { get; set; } = "api.korenet.cloud";
        public int ExpirationMinutes { get; set; } = 60;
        public bool ValidateIssuer { get; set; } = true;
        public bool ValidateAudience { get; set; } = true;
        public bool ValidateLifetime { get; set; } = true;
        public bool ValidateIssuerSigningKey { get; set; } = true;
    }
    
    public class AiMlConfig
    {
        public bool Enabled { get; set; } = true;
        public bool EnableNvidiaAiFoundry { get; set; } = true;
        public bool EnableUniversalAiOrchestration { get; set; } = true;
        public int MaxParallelModules { get; set; } = 60;
        public int OrchestrationTimeoutSeconds { get; set; } = 300;
    }
}
