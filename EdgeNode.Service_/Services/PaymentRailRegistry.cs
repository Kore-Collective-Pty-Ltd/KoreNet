using System.Collections.Frozen;
using KoreNet.EdgeNode.Configuration;
using KoreNet.EdgeNode.Models;
using Microsoft.Extensions.Options;

namespace KoreNet.EdgeNode.Services;

public interface IPaymentRailRegistry
{
    PaymentRail? GetRail(string railCode);
    IReadOnlyList<PaymentRail> GetRailsForJurisdiction(string jurisdiction);
    IReadOnlyList<PaymentRail> GetRailsForCurrency(string currency);
    IReadOnlyList<PaymentRail> GetAllRails();
}

public sealed class PaymentRailRegistry : IPaymentRailRegistry
{
    private readonly FrozenDictionary<string, PaymentRail> _rails;
    private readonly FrozenDictionary<string, List<PaymentRail>> _byJurisdiction;
    private readonly FrozenDictionary<string, List<PaymentRail>> _byCurrency;

    public PaymentRailRegistry(IOptions<RoutingConfiguration> config, ILogger<PaymentRailRegistry> logger)
    {
        var rails = BuildDefaultRails();

        foreach (var rc in config.Value.Rails)
        {
            rails[rc.Code] = new PaymentRail
            {
                Code = rc.Code,
                Name = rc.Name,
                Jurisdiction = rc.Jurisdiction,
                Currency = rc.Currency,
                RailType = rc.RailType,
                SettlementSpeed = rc.SettlementSpeed,
                MaxTransactionLimit = rc.MaxTransactionLimit,
                RequiresSarbApproval = rc.RequiresRegulatorApproval,
                IsRtgs = rc.IsRtgs,
                SupportedMessageFormats = rc.SupportedFormats
            };
        }

        _rails = rails.ToFrozenDictionary();

        var byJurisdiction = new Dictionary<string, List<PaymentRail>>();
        var byCurrency = new Dictionary<string, List<PaymentRail>>();

        foreach (var rail in _rails.Values)
        {
            if (!byJurisdiction.TryGetValue(rail.Jurisdiction, out var jList))
            {
                jList = [];
                byJurisdiction[rail.Jurisdiction] = jList;
            }
            jList.Add(rail);

            if (!byCurrency.TryGetValue(rail.Currency, out var cList))
            {
                cList = [];
                byCurrency[rail.Currency] = cList;
            }
            cList.Add(rail);
        }

        _byJurisdiction = byJurisdiction.ToFrozenDictionary();
        _byCurrency = byCurrency.ToFrozenDictionary();

        logger.LogInformation("PaymentRailRegistry initialized with {Count} rails across {Jurisdictions} jurisdictions",
            _rails.Count, _byJurisdiction.Count);
    }

    public PaymentRail? GetRail(string railCode) =>
        _rails.TryGetValue(railCode, out var r) ? r : null;

    public IReadOnlyList<PaymentRail> GetRailsForJurisdiction(string jurisdiction) =>
        _byJurisdiction.TryGetValue(jurisdiction, out var list) ? list : [];

    public IReadOnlyList<PaymentRail> GetRailsForCurrency(string currency) =>
        _byCurrency.TryGetValue(currency, out var list) ? list : [];

    public IReadOnlyList<PaymentRail> GetAllRails() => _rails.Values.ToList();

    private static Dictionary<string, PaymentRail> BuildDefaultRails() => new()
    {
        ["SAMOS"] = new PaymentRail
        {
            Code = "SAMOS", Name = "South African Multiple Option Settlement",
            Jurisdiction = "ZA", Currency = "ZAR", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = true,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["SIRESS"] = new PaymentRail
        {
            Code = "SIRESS", Name = "SADC Integrated Regional Electronic Settlement System",
            Jurisdiction = "SADC", Currency = "ZAR", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = true,
            MaxTransactionLimit = 50_000_000_000m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["EFT_ZA"] = new PaymentRail
        {
            Code = "EFT_ZA", Name = "South Africa Electronic Funds Transfer",
            Jurisdiction = "ZA", Currency = "ZAR", RailType = "ACH",
            SettlementSpeed = "T+1", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 5_000_000m,
            SupportedMessageFormats = ["ISO20022"]
        },
        ["RTC_ZA"] = new PaymentRail
        {
            Code = "RTC_ZA", Name = "South Africa Real-Time Clearing",
            Jurisdiction = "ZA", Currency = "ZAR", RailType = "RTC",
            SettlementSpeed = "T+0", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 5_000_000m,
            SupportedMessageFormats = ["ISO20022"]
        },
        ["TARGET2"] = new PaymentRail
        {
            Code = "TARGET2", Name = "Trans-European Automated Real-time Gross Settlement Express Transfer",
            Jurisdiction = "EU", Currency = "EUR", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["SEPA_CT"] = new PaymentRail
        {
            Code = "SEPA_CT", Name = "Single Euro Payments Area Credit Transfer",
            Jurisdiction = "EU", Currency = "EUR", RailType = "ACH",
            SettlementSpeed = "T+1", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999m,
            SupportedMessageFormats = ["ISO20022"]
        },
        ["SEPA_INST"] = new PaymentRail
        {
            Code = "SEPA_INST", Name = "SEPA Instant Credit Transfer",
            Jurisdiction = "EU", Currency = "EUR", RailType = "RTC",
            SettlementSpeed = "T+0", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 100_000m,
            SupportedMessageFormats = ["ISO20022"]
        },
        ["FEDWIRE"] = new PaymentRail
        {
            Code = "FEDWIRE", Name = "Federal Reserve Wire Network",
            Jurisdiction = "US", Currency = "USD", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["CHIPS"] = new PaymentRail
        {
            Code = "CHIPS", Name = "Clearing House Interbank Payments System",
            Jurisdiction = "US", Currency = "USD", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["ACH_US"] = new PaymentRail
        {
            Code = "ACH_US", Name = "Automated Clearing House (US)",
            Jurisdiction = "US", Currency = "USD", RailType = "ACH",
            SettlementSpeed = "T+1", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 100_000_000m,
            SupportedMessageFormats = ["ISO20022"]
        },
        ["FEDNOW"] = new PaymentRail
        {
            Code = "FEDNOW", Name = "FedNow Service",
            Jurisdiction = "US", Currency = "USD", RailType = "RTC",
            SettlementSpeed = "T+0", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 10_000_000m,
            SupportedMessageFormats = ["ISO20022"]
        },
        ["CHAPS"] = new PaymentRail
        {
            Code = "CHAPS", Name = "Clearing House Automated Payment System",
            Jurisdiction = "GB", Currency = "GBP", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["FASTER_PAYMENTS"] = new PaymentRail
        {
            Code = "FASTER_PAYMENTS", Name = "UK Faster Payments Service",
            Jurisdiction = "GB", Currency = "GBP", RailType = "RTC",
            SettlementSpeed = "T+0", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 1_000_000m,
            SupportedMessageFormats = ["ISO20022"]
        },
        ["BACS"] = new PaymentRail
        {
            Code = "BACS", Name = "Bankers' Automated Clearing Services",
            Jurisdiction = "GB", Currency = "GBP", RailType = "ACH",
            SettlementSpeed = "T+3", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 20_000_000m,
            SupportedMessageFormats = ["ISO20022"]
        },
        ["CNAPS"] = new PaymentRail
        {
            Code = "CNAPS", Name = "China National Advanced Payment System",
            Jurisdiction = "CN", Currency = "CNY", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["CIPS"] = new PaymentRail
        {
            Code = "CIPS", Name = "Cross-Border Interbank Payment System",
            Jurisdiction = "CN", Currency = "CNY", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["BOJ_NET"] = new PaymentRail
        {
            Code = "BOJ_NET", Name = "Bank of Japan Financial Network System",
            Jurisdiction = "JP", Currency = "JPY", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["MEPS_PLUS"] = new PaymentRail
        {
            Code = "MEPS_PLUS", Name = "MAS Electronic Payment System",
            Jurisdiction = "SG", Currency = "SGD", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["NPP_AU"] = new PaymentRail
        {
            Code = "NPP_AU", Name = "New Payments Platform (Australia)",
            Jurisdiction = "AU", Currency = "AUD", RailType = "RTC",
            SettlementSpeed = "T+0", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 1_000_000m,
            SupportedMessageFormats = ["ISO20022"]
        },
        ["RITS"] = new PaymentRail
        {
            Code = "RITS", Name = "Reserve Bank Information and Transfer System",
            Jurisdiction = "AU", Currency = "AUD", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["UAEFTS"] = new PaymentRail
        {
            Code = "UAEFTS", Name = "UAE Funds Transfer System",
            Jurisdiction = "AE", Currency = "AED", RailType = "RTGS",
            SettlementSpeed = "T+0", IsRtgs = true, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103"]
        },
        ["SWIFT_GPI"] = new PaymentRail
        {
            Code = "SWIFT_GPI", Name = "SWIFT Global Payments Innovation",
            Jurisdiction = "GLOBAL", Currency = "MULTI", RailType = "CORRESPONDENT",
            SettlementSpeed = "T+0..T+2", IsRtgs = false, RequiresSarbApproval = false,
            MaxTransactionLimit = 999_999_999_999m,
            SupportedMessageFormats = ["ISO20022", "SWIFT_MT103", "SWIFT_MT202"]
        }
    };
}
