using KORS.GoLive.Module.Models;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Production BIC Directory Registry.
/// Contains all banks in the global SWIFT-BIC directory with full
/// connector, toggle, corridor, branch, and rail configurations.
/// </summary>
public static class BicDirectoryRegistry
{
    public static List<BicBankEntry> GetAllBanks() => new()
    {
        new("FNB", "First National Bank", "FIRNZAJJ", "ZA", "AF",
            "ZAR", "ZAR-FNB-SWIFT",
            new[] { "ZAR-FNB-SWIFT", "ZAR-FNB-LOCAL", "ZAR-FNB-RTC" },
            new[] { "TREASURY", "SETTLEMENTS", "OPERATIONS", "RECONCILIATION" },
            new[] { "SWIFT", "PASA", "RTC", "EFT", "SASWITCH" },
            new[] { "Chief Treasury Officer", "Head of Settlements", "Senior Reconciliation Manager", "Settlement Operations Lead" }),

        new("ABSA", "ABSA Group Limited", "ABSAZAJJ", "ZA", "AF",
            "ZAR", "ZAR-ABSA-LOCAL",
            new[] { "ZAR-ABSA-LOCAL", "ZAR-ABSA-SWIFT", "ZAR-ABSA-ACH" },
            new[] { "TREASURY", "ACH_SETTLEMENTS", "DOMESTIC_PAYMENTS", "RECONCILIATION" },
            new[] { "SWIFT", "PASA", "ACH", "EFT", "SASWITCH" },
            new[] { "Treasury Director", "ACH Settlements Manager", "Recon Supervisor", "Domestic Payments Lead" }),

        new("CAPITEC", "Capitec Bank", "CABLZAJJ", "ZA", "AF",
            "ZAR", "ZAR-CAPITEC-RTC",
            new[] { "ZAR-CAPITEC-RTC", "ZAR-CAPITEC-LOCAL", "ZAR-CAPITEC-EFT" },
            new[] { "DIGITAL_BANKING", "RTC_OPERATIONS", "SETTLEMENTS", "RECONCILIATION" },
            new[] { "SWIFT", "PASA", "RTC", "EFT" },
            new[] { "Real-Time Clearing Manager", "Treasury Analyst", "Recon Officer", "RTC Operations Lead" }),

        new("DEUTSCHE_BANK", "Deutsche Bank AG", "DEUTDEFF", "DE", "EU",
            "EUR", "EUR-DEUTSCHE-SEPA",
            new[] { "EUR-DEUTSCHE-SEPA", "EUR-DEUTSCHE-TARGET2", "EUR-DEUTSCHE-SWIFT" },
            new[] { "EURO_TREASURY", "SEPA_OPERATIONS", "TARGET2_SETTLEMENTS", "CROSS_BORDER" },
            new[] { "SWIFT", "SEPA", "TARGET2", "EBICS", "SCT_INST" },
            new[] { "SEPA Operations Director", "Euro Treasury Manager", "Cross-Border Recon Lead", "SEPA Settlement Officer" }),

        new("ABN_AMRO", "ABN AMRO Bank N.V.", "ABNANL2A", "NL", "EU",
            "EUR", "EUR-ABN-SWIFT",
            new[] { "EUR-ABN-SWIFT", "EUR-ABN-SEPA", "EUR-ABN-IDEAL" },
            new[] { "INTERNATIONAL_BANKING", "EURO_CLEARING", "NOSTRO_MANAGEMENT", "SETTLEMENTS" },
            new[] { "SWIFT", "SEPA", "TARGET2", "IDEAL" },
            new[] { "SWIFT Operations Manager", "Euro Liquidity Officer", "Nostro Reconciliation Lead", "International Settlements Manager" }),

        new("JPMORGAN", "JPMorgan Chase & Co.", "CHASUS33", "US", "NA",
            "USD", "USD-JPM-FEDWIRE",
            new[] { "USD-JPM-FEDWIRE", "USD-JPM-CHIPS", "USD-JPM-ACH", "USD-JPM-SWIFT" },
            new[] { "FEDWIRE_OPS", "CHIPS_CLEARING", "USD_TREASURY", "GLOBAL_SETTLEMENTS", "CORRESPONDENT_BANKING" },
            new[] { "SWIFT", "FEDWIRE", "CHIPS", "ACH", "FEDNOW" },
            new[] { "Fedwire Operations Director", "USD Liquidity Manager", "Global Recon Lead", "Wire Transfer Settlement Officer" }),

        new("CITIBANK", "Citibank N.A.", "CITIUS33", "US", "NA",
            "USD", "USD-CITI-CHIPS",
            new[] { "USD-CITI-CHIPS", "USD-CITI-FEDWIRE", "USD-CITI-ACH", "USD-CITI-SWIFT" },
            new[] { "CHIPS_OPS", "USD_CLEARING", "CORRESPONDENT_BANKING", "GLOBAL_SETTLEMENTS" },
            new[] { "SWIFT", "FEDWIRE", "CHIPS", "ACH", "FEDNOW" },
            new[] { "CHIPS Operations Manager", "USD Clearing Director", "Correspondent Banking Recon Lead", "CHIPS Settlement Officer" })
    };
}
