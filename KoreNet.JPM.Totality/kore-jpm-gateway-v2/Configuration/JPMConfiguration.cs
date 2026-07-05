using System;
using System.Collections.Generic;

namespace KoreNet.JPM.Gateway.Configuration
{
    public class JPMGatewayConfiguration
    {
        public string BaseUrl { get; set; } = "https://api.jpmorgan.com";
        public string ApiKey { get; set; } = string.Empty;
        public string ClientId { get; set; } = string.Empty;
        public string ClientSecret { get; set; } = string.Empty;
        public string DefaultABA { get; set; } = "021000021";
        public string DefaultBIC { get; set; } = "CHABORNYXXX";
        public string DefaultRTPAgent { get; set; } = "021000021";
        public int TimeoutSeconds { get; set; } = 120;
        public int MaxRetries { get; set; } = 3;
        public bool EnableDetailedLogging { get; set; } = true;
        public SwiftConfiguration Swift { get; set; } = new();
        public FedwireConfiguration Fedwire { get; set; } = new();
        public ACHConfiguration ACH { get; set; } = new();
        public RTPConfiguration RTP { get; set; } = new();
    }

    public class SwiftConfiguration
    {
        public string SenderBIC { get; set; } = "CHABORNYXXX";
        public string DefaultChargeBearer { get; set; } = "SHA";
        public string DefaultPriority { get; set; } = "NORM";
        public bool EnableGPI { get; set; } = true;
        public int MaxMessageSize { get; set; } = 10000;
    }

    public class FedwireConfiguration
    {
        public string OriginatorABA { get; set; } = "021000021";
        public string DefaultBusinessFunctionCode { get; set; } = "CTR";
        public string DefaultTypeSubtype { get; set; } = "1000";
        public bool EnableSameDay { get; set; } = true;
    }

    public class ACHConfiguration
    {
        public string OriginatingDFI { get; set; } = "021000021";
        public string DefaultSEC { get; set; } = "CCD";
        public string CompanyId { get; set; } = string.Empty;
        public string CompanyName { get; set; } = "KORENET";
        public bool EnableSameDay { get; set; } = true;
    }

    public class RTPConfiguration
    {
        public string DebtorAgent { get; set; } = "021000021";
        public string DefaultCategoryPurpose { get; set; } = "CASH";
        public int MaxAmount { get; set; } = 1000000;
        public bool EnableRequestForPayment { get; set; } = true;
    }

    public class OmniViewConfiguration
    {
        public string BaseUrl { get; set; } = "https://omniview.korenet.cloud";
        public string ApiKey { get; set; } = string.Empty;
        public bool EnableGodMode { get; set; } = true;
        public bool EnableCinematic { get; set; } = true;
        public bool EnableRealTimeBroadcast { get; set; } = true;
        public int BroadcastTimeoutMs { get; set; } = 5000;
        public TraceConfiguration Trace { get; set; } = new();
        public DashboardConfiguration Dashboard { get; set; } = new();
    }

    public class TraceConfiguration
    {
        public int DefaultDepth { get; set; } = 4;
        public int MaxDepth { get; set; } = 6;
        public bool EnableHummingbird { get; set; } = true;
        public bool EnableSniffSniff { get; set; } = true;
        public bool EnableLedgerTrace { get; set; } = true;
        public bool EnableDownstreamTrace { get; set; } = true;
    }

    public class DashboardConfiguration
    {
        public int RefreshIntervalMs { get; set; } = 5000;
        public int MaxTransactionsDisplay { get; set; } = 1000;
        public bool EnableAlerts { get; set; } = true;
        public bool EnableMetrics { get; set; } = true;
    }

    public class UVLICKConfiguration
    {
        public string BaseUrl { get; set; } = "https://lick.korenet.cloud";
        public string HMACKey { get; set; } = string.Empty;
        public string KeyVaultUri { get; set; } = "https://koreconfigsa.vault.azure.net";
        public int DefaultSignatureThreshold { get; set; } = 2;
        public int HighValueSignatureThreshold { get; set; } = 4;
        public bool EnableSovereignOverride { get; set; } = true;
        public bool EnableKeyRotation { get; set; } = true;
        public int KeyRotationDays { get; set; } = 90;
        public HighValueThresholds HighValueThresholds { get; set; } = new();
        public List<string> SovereignSigners { get; set; } = new()
        {
            "BW Maiden Governor",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public"
        };
    }

    public class HighValueThresholds
    {
        public decimal USD { get; set; } = 10000000m;
        public decimal EUR { get; set; } = 10000000m;
        public decimal GBP { get; set; } = 8000000m;
        public decimal ZAR { get; set; } = 150000000m;
        public decimal BTC { get; set; } = 100m;
        public decimal ETH { get; set; } = 1000m;
    }

    public class RegulatorConfiguration
    {
        public bool EnableAllRegulators { get; set; } = true;
        public SARBConfiguration SARB { get; set; } = new();
        public BoAConfiguration BoA { get; set; } = new();
        public AFRAConfiguration AFRA { get; set; } = new();
        public ACBConfiguration ACB { get; set; } = new();
        public BISConfiguration BIS { get; set; } = new();
        public FEDConfiguration FED { get; set; } = new();
        public ECBConfiguration ECB { get; set; } = new();
    }

    public class SARBConfiguration
    {
        public bool Enabled { get; set; } = true;
        public string ApiEndpoint { get; set; } = "https://api.sarb.co.za";
        public string ReportingCode { get; set; } = "SARB-001";
        public List<string> RequiredReports { get; set; } = new() { "BA900", "BA930", "DI900", "FIC-CTR", "FIC-STR" };
    }

    public class BoAConfiguration
    {
        public bool Enabled { get; set; } = true;
        public string ApiEndpoint { get; set; } = "https://api.bankofamerica.com/regulatory";
        public string ReportingCode { get; set; } = "BOA-REG-001";
    }

    public class AFRAConfiguration
    {
        public bool Enabled { get; set; } = true;
        public string ApiEndpoint { get; set; } = "https://api.afra.org";
        public string ReportingCode { get; set; } = "AFRA-001";
    }

    public class ACBConfiguration
    {
        public bool Enabled { get; set; } = true;
        public string ApiEndpoint { get; set; } = "https://api.acb.org";
        public string ReportingCode { get; set; } = "ACB-001";
    }

    public class BISConfiguration
    {
        public bool Enabled { get; set; } = true;
        public string ApiEndpoint { get; set; } = "https://api.bis.org";
        public string ReportingCode { get; set; } = "BIS-001";
        public List<string> RequiredReports { get; set; } = new() { "BIS-LCR", "BIS-NSFR", "BIS-LEV" };
    }

    public class FEDConfiguration
    {
        public bool Enabled { get; set; } = true;
        public string ApiEndpoint { get; set; } = "https://api.federalreserve.gov";
        public string ReportingCode { get; set; } = "FED-001";
        public List<string> RequiredReports { get; set; } = new() { "FR-2900", "FFIEC-031", "CTR", "SAR" };
    }

    public class ECBConfiguration
    {
        public bool Enabled { get; set; } = true;
        public string ApiEndpoint { get; set; } = "https://api.ecb.europa.eu";
        public string ReportingCode { get; set; } = "ECB-001";
        public List<string> RequiredReports { get; set; } = new() { "COREP", "FINREP", "AnaCredit" };
    }
}
