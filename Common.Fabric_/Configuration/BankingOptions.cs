using System.ComponentModel.DataAnnotations;

namespace Common.Fabric.Configuration
{
    public class BankingOptions
    {
        public const string SectionName = "Banking";

        public BankingFeaturesOptions Features { get; set; } = new();
        public BankingLimitsOptions Limits { get; set; } = new();
        public EscrowOptions Escrow { get; set; } = new();
    }

    public class BankingFeaturesOptions
    {
        public bool EscrowEnabled { get; set; } = true;
        public bool LedgerSyncEnabled { get; set; } = true;
        public bool STPEnabled { get; set; } = true;
        public bool MoneyCreationEnabled { get; set; } = false;
        public bool GoldCertificatesEnabled { get; set; } = false;
    }

    public class BankingLimitsOptions
    {
        public Dictionary<string, CurrencyLimits> Default { get; set; } = new();
    }

    public class CurrencyLimits
    {
        public decimal Daily { get; set; }
        public decimal Weekly { get; set; }
        public decimal PerTx { get; set; }
    }

    public class EscrowOptions
    {
        public bool AutoReleaseEnabled { get; set; } = true;
        public decimal EscrowThreshold { get; set; } = 250000.0m;
        public int TimeoutHours { get; set; } = 24;
    }
}
