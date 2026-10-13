using Microsoft.AspNetCore.Mvc;
using System.Text.Json;
using System.Security.Cryptography;
using System.Data.Common;
using KoreNet.Common.Persistence;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
// Include XML documentation comments for Swagger
    var xmlFile = $"{System.Reflection.Assembly.GetExecutingAssembly().GetName().Name}.xml";
    var xmlPath = Path.Combine(AppContext.BaseDirectory, xmlFile);
    if (File.Exists(xmlPath))
    {
        c.IncludeXmlComments(xmlPath, includeControllerXmlComments: true);
    }
});

builder.Services.AddSingleton<RegulatoryDataService>();
builder.Services.AddSingleton<DataSourceRegistry>();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

// Initialize data source registry
var registry = app.Services.GetRequiredService<DataSourceRegistry>();

app.MapGet("/health", () => Results.Ok(new { 
    status = "healthy", 
    timestamp = DateTime.UtcNow,
    totalDataSources = DataSourceRegistry.GetAllSources().Count,
    categories = new {
        centralBanks = DataSourceRegistry.GetSourcesByCategory("CENTRAL_BANK").Count,
        regulators = DataSourceRegistry.GetSourcesByCategory("REGULATOR").Count,
        commercialBanks = DataSourceRegistry.GetSourcesByCategory("COMMERCIAL_BANK").Count,
        investmentBanks = DataSourceRegistry.GetSourcesByCategory("INVESTMENT_BANK").Count
    }
}));

app.MapGet("/api/v1/sources", () => Results.Ok(new {
    totalSources = DataSourceRegistry.GetAllSources().Count,
    sources = DataSourceRegistry.GetAllSources(),
    byCategory = new {
        centralBanks = DataSourceRegistry.GetSourcesByCategory("CENTRAL_BANK"),
        regulators = DataSourceRegistry.GetSourcesByCategory("REGULATOR"),
        commercialBanks = DataSourceRegistry.GetSourcesByCategory("COMMERCIAL_BANK"),
        investmentBanks = DataSourceRegistry.GetSourcesByCategory("INVESTMENT_BANK")
    },
    byRegion = new {
        americas = DataSourceRegistry.GetSourcesByRegion("AMERICAS"),
        europe = DataSourceRegistry.GetSourcesByRegion("EUROPE"),
        asiaPacific = DataSourceRegistry.GetSourcesByRegion("ASIA_PACIFIC"),
        middleEastAfrica = DataSourceRegistry.GetSourcesByRegion("MIDDLE_EAST_AFRICA"),
        global = DataSourceRegistry.GetSourcesByRegion("GLOBAL")
    }
}));

app.MapGet("/api/v1/restrictions/active", async (
    [FromQuery] string? entityId,
    RegulatoryDataService service,
    HttpContext context) =>
{
    var host = context.Request.Host.Host;
    var subdomain = host.Split('.')[0].ToUpperInvariant();
    
    // Map hostnames to database source names
    var source = subdomain switch
    {
        "PBOC" => "PBOC_DATASTORE",
        "CBUAE" => "CBUAE_DATASTORE",
        "DEUTSCHEBANK" => "DEUTSCHE_DATASTORE",
        "BUNDESBANK" => "BUNDESBANK_DATASTORE",
        "BOE" => "BOE_DATASTORE",
        "BARCLAYS" => "BARCLAYS_DATASTORE",
        "ECB" => "ECB_DATASTORE",
        "FED" => "FED_DATASTORE",
        _ => subdomain
    };
    
    var restrictions = await service.GetRestrictionsAsync(source, entityId);
    return Results.Ok(restrictions);
});

app.MapGet("/api/v1/sanctions/active", async (
    [FromQuery] string? entityId,
    RegulatoryDataService service) =>
{
    var restrictions = await service.GetRestrictionsAsync("OFAC", entityId);
    return Results.Ok(restrictions);
});

app.Run();

// ============================================================================
// DATA SOURCE REGISTRY - Comprehensive Global Coverage
// ============================================================================
public class DataSourceRegistry
{
    public record DataSource(string Code, string Name, string Category, string Region, string Country, string Description);
    
    private static readonly List<DataSource> _sources = new()
    {
        // ========== CENTRAL BANKS - AMERICAS ==========
        new("FED", "Federal Reserve System", "CENTRAL_BANK", "AMERICAS", "US", "United States central bank"),
        new("BOC_CA", "Bank of Canada", "CENTRAL_BANK", "AMERICAS", "CA", "Canadian central bank"),
        new("BANXICO", "Banco de México", "CENTRAL_BANK", "AMERICAS", "MX", "Mexican central bank"),
        new("BCB", "Banco Central do Brasil", "CENTRAL_BANK", "AMERICAS", "BR", "Brazilian central bank"),
        new("BCRA", "Banco Central de la República Argentina", "CENTRAL_BANK", "AMERICAS", "AR", "Argentine central bank"),
        new("BCV", "Banco Central de Venezuela", "CENTRAL_BANK", "AMERICAS", "VE", "Venezuelan central bank"),
        new("BCENTRAL_CL", "Banco Central de Chile", "CENTRAL_BANK", "AMERICAS", "CL", "Chilean central bank"),
        new("BCRP", "Banco Central de Reserva del Perú", "CENTRAL_BANK", "AMERICAS", "PE", "Peruvian central bank"),
        new("BCU", "Banco Central del Uruguay", "CENTRAL_BANK", "AMERICAS", "UY", "Uruguayan central bank"),
        new("BCP", "Banco Central del Paraguay", "CENTRAL_BANK", "AMERICAS", "PY", "Paraguayan central bank"),
        new("ECCB", "Eastern Caribbean Central Bank", "CENTRAL_BANK", "AMERICAS", "EC", "Eastern Caribbean central bank"),
        new("CBB", "Central Bank of Barbados", "CENTRAL_BANK", "AMERICAS", "BB", "Barbados central bank"),
        new("CBTT", "Central Bank of Trinidad and Tobago", "CENTRAL_BANK", "AMERICAS", "TT", "Trinidad and Tobago central bank"),
        new("BOJ_JM", "Bank of Jamaica", "CENTRAL_BANK", "AMERICAS", "JM", "Jamaican central bank"),
        new("CBOB", "Central Bank of The Bahamas", "CENTRAL_BANK", "AMERICAS", "BS", "Bahamas central bank"),
        
        // ========== CENTRAL BANKS - EUROPE ==========
        new("ECB", "European Central Bank", "CENTRAL_BANK", "EUROPE", "EU", "Eurozone central bank"),
        new("BOE", "Bank of England", "CENTRAL_BANK", "EUROPE", "GB", "UK central bank"),
        new("BUNDESBANK", "Deutsche Bundesbank", "CENTRAL_BANK", "EUROPE", "DE", "German central bank"),
        new("BDF", "Banque de France", "CENTRAL_BANK", "EUROPE", "FR", "French central bank"),
        new("BANCA_ITALIA", "Banca d'Italia", "CENTRAL_BANK", "EUROPE", "IT", "Italian central bank"),
        new("BDE", "Banco de España", "CENTRAL_BANK", "EUROPE", "ES", "Spanish central bank"),
        new("SNB", "Swiss National Bank", "CENTRAL_BANK", "EUROPE", "CH", "Swiss central bank"),
        new("RIKSBANK", "Sveriges Riksbank", "CENTRAL_BANK", "EUROPE", "SE", "Swedish central bank"),
        new("NORGES_BANK", "Norges Bank", "CENTRAL_BANK", "EUROPE", "NO", "Norwegian central bank"),
        new("DNB", "Danmarks Nationalbank", "CENTRAL_BANK", "EUROPE", "DK", "Danish central bank"),
        new("SUOMEN_PANKKI", "Suomen Pankki", "CENTRAL_BANK", "EUROPE", "FI", "Finnish central bank"),
        new("DNB_NL", "De Nederlandsche Bank", "CENTRAL_BANK", "EUROPE", "NL", "Dutch central bank"),
        new("NBB", "National Bank of Belgium", "CENTRAL_BANK", "EUROPE", "BE", "Belgian central bank"),
        new("OeNB", "Oesterreichische Nationalbank", "CENTRAL_BANK", "EUROPE", "AT", "Austrian central bank"),
        new("BNP", "Banco de Portugal", "CENTRAL_BANK", "EUROPE", "PT", "Portuguese central bank"),
        new("NBG", "National Bank of Greece", "CENTRAL_BANK", "EUROPE", "GR", "Greek central bank"),
        new("CBI", "Central Bank of Ireland", "CENTRAL_BANK", "EUROPE", "IE", "Irish central bank"),
        new("NBP", "Narodowy Bank Polski", "CENTRAL_BANK", "EUROPE", "PL", "Polish central bank"),
        new("CNB", "Czech National Bank", "CENTRAL_BANK", "EUROPE", "CZ", "Czech central bank"),
        new("MNB", "Magyar Nemzeti Bank", "CENTRAL_BANK", "EUROPE", "HU", "Hungarian central bank"),
        new("NBR", "National Bank of Romania", "CENTRAL_BANK", "EUROPE", "RO", "Romanian central bank"),
        new("BNB", "Bulgarian National Bank", "CENTRAL_BANK", "EUROPE", "BG", "Bulgarian central bank"),
        new("NBS", "National Bank of Slovakia", "CENTRAL_BANK", "EUROPE", "SK", "Slovak central bank"),
        new("BANKA_SLOVENIJE", "Banka Slovenije", "CENTRAL_BANK", "EUROPE", "SI", "Slovenian central bank"),
        new("LATVIJAS_BANKA", "Latvijas Banka", "CENTRAL_BANK", "EUROPE", "LV", "Latvian central bank"),
        new("LIETUVOS_BANKAS", "Lietuvos Bankas", "CENTRAL_BANK", "EUROPE", "LT", "Lithuanian central bank"),
        new("EESTI_PANK", "Eesti Pank", "CENTRAL_BANK", "EUROPE", "EE", "Estonian central bank"),
        new("CBR", "Central Bank of Russia", "CENTRAL_BANK", "EUROPE", "RU", "Russian central bank"),
        new("NBU", "National Bank of Ukraine", "CENTRAL_BANK", "EUROPE", "UA", "Ukrainian central bank"),
        new("TCMB", "Türkiye Cumhuriyet Merkez Bankası", "CENTRAL_BANK", "EUROPE", "TR", "Turkish central bank"),
        
        // ========== CENTRAL BANKS - ASIA PACIFIC ==========
        new("PBOC", "People's Bank of China", "CENTRAL_BANK", "ASIA_PACIFIC", "CN", "Chinese central bank"),
        new("BOJ", "Bank of Japan", "CENTRAL_BANK", "ASIA_PACIFIC", "JP", "Japanese central bank"),
        new("RBI", "Reserve Bank of India", "CENTRAL_BANK", "ASIA_PACIFIC", "IN", "Indian central bank"),
        new("MAS", "Monetary Authority of Singapore", "CENTRAL_BANK", "ASIA_PACIFIC", "SG", "Singapore central bank"),
        new("HKMA", "Hong Kong Monetary Authority", "CENTRAL_BANK", "ASIA_PACIFIC", "HK", "Hong Kong central bank"),
        new("RBA", "Reserve Bank of Australia", "CENTRAL_BANK", "ASIA_PACIFIC", "AU", "Australian central bank"),
        new("RBNZ", "Reserve Bank of New Zealand", "CENTRAL_BANK", "ASIA_PACIFIC", "NZ", "New Zealand central bank"),
        new("BOK", "Bank of Korea", "CENTRAL_BANK", "ASIA_PACIFIC", "KR", "South Korean central bank"),
        new("CBC", "Central Bank of the Republic of China (Taiwan)", "CENTRAL_BANK", "ASIA_PACIFIC", "TW", "Taiwan central bank"),
        new("BI", "Bank Indonesia", "CENTRAL_BANK", "ASIA_PACIFIC", "ID", "Indonesian central bank"),
        new("BSP", "Bangko Sentral ng Pilipinas", "CENTRAL_BANK", "ASIA_PACIFIC", "PH", "Philippine central bank"),
        new("BOT", "Bank of Thailand", "CENTRAL_BANK", "ASIA_PACIFIC", "TH", "Thai central bank"),
        new("SBV", "State Bank of Vietnam", "CENTRAL_BANK", "ASIA_PACIFIC", "VN", "Vietnamese central bank"),
        new("BNM", "Bank Negara Malaysia", "CENTRAL_BANK", "ASIA_PACIFIC", "MY", "Malaysian central bank"),
        new("SBP", "State Bank of Pakistan", "CENTRAL_BANK", "ASIA_PACIFIC", "PK", "Pakistani central bank"),
        new("BB", "Bangladesh Bank", "CENTRAL_BANK", "ASIA_PACIFIC", "BD", "Bangladeshi central bank"),
        new("CBSL", "Central Bank of Sri Lanka", "CENTRAL_BANK", "ASIA_PACIFIC", "LK", "Sri Lankan central bank"),
        new("NRB", "Nepal Rastra Bank", "CENTRAL_BANK", "ASIA_PACIFIC", "NP", "Nepalese central bank"),
        new("RMA", "Royal Monetary Authority of Bhutan", "CENTRAL_BANK", "ASIA_PACIFIC", "BT", "Bhutanese central bank"),
        new("NBC", "National Bank of Cambodia", "CENTRAL_BANK", "ASIA_PACIFIC", "KH", "Cambodian central bank"),
        new("BOL", "Bank of the Lao PDR", "CENTRAL_BANK", "ASIA_PACIFIC", "LA", "Laotian central bank"),
        new("CBM", "Central Bank of Myanmar", "CENTRAL_BANK", "ASIA_PACIFIC", "MM", "Myanmar central bank"),
        new("AMBD", "Autoriti Monetari Brunei Darussalam", "CENTRAL_BANK", "ASIA_PACIFIC", "BN", "Brunei central bank"),
        new("BCRD", "Banco Central de Timor-Leste", "CENTRAL_BANK", "ASIA_PACIFIC", "TL", "Timor-Leste central bank"),
        new("BOM", "Bank of Mongolia", "CENTRAL_BANK", "ASIA_PACIFIC", "MN", "Mongolian central bank"),
        new("RBFJ", "Reserve Bank of Fiji", "CENTRAL_BANK", "ASIA_PACIFIC", "FJ", "Fiji central bank"),
        new("BPNG", "Bank of Papua New Guinea", "CENTRAL_BANK", "ASIA_PACIFIC", "PG", "Papua New Guinea central bank"),
        
        // ========== CENTRAL BANKS - MIDDLE EAST & AFRICA ==========
        new("SARB", "South African Reserve Bank", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "ZA", "South African central bank"),
        new("CBUAE", "Central Bank of the UAE", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "AE", "UAE central bank"),
        new("SAMA", "Saudi Central Bank", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "SA", "Saudi Arabian central bank"),
        new("CBE", "Central Bank of Egypt", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "EG", "Egyptian central bank"),
        new("CBK", "Central Bank of Kenya", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "KE", "Kenyan central bank"),
        new("CBN", "Central Bank of Nigeria", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "NG", "Nigerian central bank"),
        new("BAM", "Bank Al-Maghrib", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "MA", "Moroccan central bank"),
        new("BA", "Bank of Algeria", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "DZ", "Algerian central bank"),
        new("BCT", "Banque Centrale de Tunisie", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "TN", "Tunisian central bank"),
        new("CBL", "Central Bank of Libya", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "LY", "Libyan central bank"),
        new("BOI_IL", "Bank of Israel", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "IL", "Israeli central bank"),
        new("CBI_IQ", "Central Bank of Iraq", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "IQ", "Iraqi central bank"),
        new("CBI_IR", "Central Bank of Iran", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "IR", "Iranian central bank"),
        new("CBJ", "Central Bank of Jordan", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "JO", "Jordanian central bank"),
        new("CBS", "Central Bank of Syria", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "SY", "Syrian central bank"),
        new("BDL", "Banque du Liban", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "LB", "Lebanese central bank"),
        new("CBK_KW", "Central Bank of Kuwait", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "KW", "Kuwaiti central bank"),
        new("QCB", "Qatar Central Bank", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "QA", "Qatari central bank"),
        new("CBO", "Central Bank of Oman", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "OM", "Omani central bank"),
        new("CBB_BH", "Central Bank of Bahrain", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "BH", "Bahraini central bank"),
        new("CBY", "Central Bank of Yemen", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "YE", "Yemeni central bank"),
        new("DAB", "Da Afghanistan Bank", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "AF", "Afghan central bank"),
        new("BOG", "Bank of Ghana", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "GH", "Ghanaian central bank"),
        new("BOU", "Bank of Uganda", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "UG", "Ugandan central bank"),
        new("BOT_TZ", "Bank of Tanzania", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "TZ", "Tanzanian central bank"),
        new("BOR", "Bank of Rwanda", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "RW", "Rwandan central bank"),
        new("NBE", "National Bank of Ethiopia", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "ET", "Ethiopian central bank"),
        new("BRB", "Banque de la République du Burundi", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "BI", "Burundian central bank"),
        new("BOZ", "Bank of Zambia", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "ZM", "Zambian central bank"),
        new("RBZ", "Reserve Bank of Zimbabwe", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "ZW", "Zimbabwean central bank"),
        new("RBM", "Reserve Bank of Malawi", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "MW", "Malawian central bank"),
        new("BOM_MZ", "Banco de Moçambique", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "MZ", "Mozambican central bank"),
        new("BOB_BW", "Bank of Botswana", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "BW", "Botswanan central bank"),
        new("BON", "Bank of Namibia", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "NA", "Namibian central bank"),
        new("CBS_SZ", "Central Bank of Eswatini", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "SZ", "Eswatini central bank"),
        new("CBL_LS", "Central Bank of Lesotho", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "LS", "Lesotho central bank"),
        new("BCEAO", "Banque Centrale des États de l'Afrique de l'Ouest", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "WAEMU", "West African central bank"),
        new("BEAC", "Banque des États de l'Afrique Centrale", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "CEMAC", "Central African central bank"),
        new("BCC", "Banque Centrale du Congo", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "CD", "DRC central bank"),
        new("BNA", "Banco Nacional de Angola", "CENTRAL_BANK", "MIDDLE_EAST_AFRICA", "AO", "Angolan central bank"),
        
        // ========== INTERNATIONAL FINANCIAL INSTITUTIONS ==========
        new("WORLD_BANK", "World Bank Group", "IFI", "GLOBAL", "INTL", "International development bank"),
        new("IMF", "International Monetary Fund", "IFI", "GLOBAL", "INTL", "International monetary cooperation"),
        new("BIS", "Bank for International Settlements", "IFI", "GLOBAL", "INTL", "Central banks' bank"),
        new("IFC", "International Finance Corporation", "IFI", "GLOBAL", "INTL", "Private sector development"),
        new("MIGA", "Multilateral Investment Guarantee Agency", "IFI", "GLOBAL", "INTL", "Investment guarantees"),
        new("ICSID", "International Centre for Settlement of Investment Disputes", "IFI", "GLOBAL", "INTL", "Investment dispute resolution"),
        new("ADB", "Asian Development Bank", "IFI", "ASIA_PACIFIC", "INTL", "Asian regional development bank"),
        new("AIIB", "Asian Infrastructure Investment Bank", "IFI", "ASIA_PACIFIC", "INTL", "Asian infrastructure bank"),
        new("AfDB", "African Development Bank", "IFI", "MIDDLE_EAST_AFRICA", "INTL", "African regional development bank"),
        new("EBRD", "European Bank for Reconstruction and Development", "IFI", "EUROPE", "INTL", "European development bank"),
        new("EIB", "European Investment Bank", "IFI", "EUROPE", "INTL", "EU investment bank"),
        new("IDB", "Inter-American Development Bank", "IFI", "AMERICAS", "INTL", "Latin American development bank"),
        new("CAF", "Development Bank of Latin America", "IFI", "AMERICAS", "INTL", "Andean development bank"),
        new("NDB", "New Development Bank", "IFI", "GLOBAL", "INTL", "BRICS development bank"),
        new("IsDB", "Islamic Development Bank", "IFI", "GLOBAL", "INTL", "Islamic finance development"),
        new("BADEA", "Arab Bank for Economic Development in Africa", "IFI", "MIDDLE_EAST_AFRICA", "INTL", "Arab-African development"),
        new("BSTDB", "Black Sea Trade and Development Bank", "IFI", "EUROPE", "INTL", "Black Sea regional bank"),
        new("CDB", "Caribbean Development Bank", "IFI", "AMERICAS", "INTL", "Caribbean development bank"),
        new("NIB", "Nordic Investment Bank", "IFI", "EUROPE", "INTL", "Nordic development bank"),
        new("FONPLATA", "Financial Fund for the Development of the River Plate Basin", "IFI", "AMERICAS", "INTL", "River Plate development"),
        
        // ========== SWIFT & PAYMENT SYSTEMS ==========
        new("SWIFT", "Society for Worldwide Interbank Financial Telecommunication", "PAYMENT_SYSTEM", "GLOBAL", "INTL", "Global financial messaging"),
        new("CHIPS", "Clearing House Interbank Payments System", "PAYMENT_SYSTEM", "AMERICAS", "US", "US dollar clearing"),
        new("FEDWIRE", "Fedwire Funds Service", "PAYMENT_SYSTEM", "AMERICAS", "US", "US real-time gross settlement"),
        new("TARGET2", "Trans-European Automated Real-time Gross Settlement Express Transfer", "PAYMENT_SYSTEM", "EUROPE", "EU", "Eurozone RTGS"),
        new("CHAPS", "Clearing House Automated Payment System", "PAYMENT_SYSTEM", "EUROPE", "GB", "UK RTGS"),
        new("BACS", "Bankers' Automated Clearing Services", "PAYMENT_SYSTEM", "EUROPE", "GB", "UK bulk payments"),
        new("SEPA", "Single Euro Payments Area", "PAYMENT_SYSTEM", "EUROPE", "EU", "Eurozone payments"),
        new("CIPS", "Cross-Border Interbank Payment System", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "CN", "Chinese cross-border payments"),
        new("CNAPS", "China National Advanced Payment System", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "CN", "Chinese domestic payments"),
        new("BOJ_NET", "Bank of Japan Financial Network System", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "JP", "Japanese RTGS"),
        new("RTGS_IN", "Real Time Gross Settlement (India)", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "IN", "Indian RTGS"),
        new("NEFT", "National Electronic Funds Transfer", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "IN", "Indian electronic transfer"),
        new("IMPS", "Immediate Payment Service", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "IN", "Indian instant payments"),
        new("UPI", "Unified Payments Interface", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "IN", "Indian mobile payments"),
        new("FAST", "Fast And Secure Transfers", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "SG", "Singapore instant payments"),
        new("FPS_HK", "Faster Payment System (Hong Kong)", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "HK", "Hong Kong instant payments"),
        new("NPP", "New Payments Platform", "PAYMENT_SYSTEM", "ASIA_PACIFIC", "AU", "Australian instant payments"),
        new("SAMOS", "South African Multiple Option Settlement", "PAYMENT_SYSTEM", "MIDDLE_EAST_AFRICA", "ZA", "South African RTGS"),
        new("PASA", "Payments Association of South Africa", "PAYMENT_SYSTEM", "MIDDLE_EAST_AFRICA", "ZA", "South African payments governance"),
        new("SIRESS", "SADC Integrated Regional Electronic Settlement System", "PAYMENT_SYSTEM", "MIDDLE_EAST_AFRICA", "SADC", "Southern African regional settlement"),
        
        // ========== SANCTIONS & SCREENING SYSTEMS ==========
        new("OFAC", "Office of Foreign Assets Control", "SANCTIONS", "AMERICAS", "US", "US Treasury sanctions"),
        new("EU_SANCTIONS", "EU Consolidated Sanctions List", "SANCTIONS", "EUROPE", "EU", "European Union sanctions"),
        new("UN_SANCTIONS", "UN Security Council Consolidated List", "SANCTIONS", "GLOBAL", "INTL", "United Nations sanctions"),
        new("OFSI", "Office of Financial Sanctions Implementation", "SANCTIONS", "EUROPE", "GB", "UK sanctions"),
        new("DFAT_SANCTIONS", "DFAT Consolidated List", "SANCTIONS", "ASIA_PACIFIC", "AU", "Australian sanctions"),
        new("OSFI_SANCTIONS", "OSFI Consolidated List", "SANCTIONS", "AMERICAS", "CA", "Canadian sanctions"),
        new("MOF_SANCTIONS", "Ministry of Finance Sanctions List", "SANCTIONS", "ASIA_PACIFIC", "JP", "Japanese sanctions"),
        new("SECO_SANCTIONS", "SECO Sanctions List", "SANCTIONS", "EUROPE", "CH", "Swiss sanctions"),
        new("MAS_SANCTIONS", "MAS Sanctions List", "SANCTIONS", "ASIA_PACIFIC", "SG", "Singapore sanctions"),
        new("HKMA_SANCTIONS", "HKMA Sanctions List", "SANCTIONS", "ASIA_PACIFIC", "HK", "Hong Kong sanctions"),
        new("FIC_SANCTIONS", "Financial Intelligence Centre Sanctions", "SANCTIONS", "MIDDLE_EAST_AFRICA", "ZA", "South African sanctions"),
        new("WORLD_CHECK", "Refinitiv World-Check", "SANCTIONS", "GLOBAL", "INTL", "Global screening database"),
        new("DOW_JONES_RISK", "Dow Jones Risk & Compliance", "SANCTIONS", "GLOBAL", "INTL", "Global risk screening"),
        new("LEXISNEXIS_RISK", "LexisNexis Risk Solutions", "SANCTIONS", "GLOBAL", "INTL", "Global risk intelligence"),
        new("ACCUITY", "Accuity (LexisNexis)", "SANCTIONS", "GLOBAL", "INTL", "Payment screening"),
        new("FIRCO", "Fircosoft (Accuity)", "SANCTIONS", "GLOBAL", "INTL", "Financial crime screening"),
        new("ACTIMIZE", "NICE Actimize", "SANCTIONS", "GLOBAL", "INTL", "Financial crime prevention"),
        new("ORACLE_FCCM", "Oracle Financial Crime and Compliance Management", "SANCTIONS", "GLOBAL", "INTL", "Compliance management"),
        new("SAS_AML", "SAS Anti-Money Laundering", "SANCTIONS", "GLOBAL", "INTL", "AML analytics"),
        
        // ========== INTELLIGENCE AGENCIES ==========
        new("CIA", "Central Intelligence Agency", "INTELLIGENCE", "AMERICAS", "US", "US foreign intelligence"),
        new("NSA", "National Security Agency", "INTELLIGENCE", "AMERICAS", "US", "US signals intelligence"),
        new("FBI", "Federal Bureau of Investigation", "INTELLIGENCE", "AMERICAS", "US", "US domestic intelligence"),
        new("DHS", "Department of Homeland Security", "INTELLIGENCE", "AMERICAS", "US", "US homeland security"),
        new("FINCEN", "Financial Crimes Enforcement Network", "INTELLIGENCE", "AMERICAS", "US", "US financial intelligence"),
        new("DEA", "Drug Enforcement Administration", "INTELLIGENCE", "AMERICAS", "US", "US drug enforcement"),
        new("ATF", "Bureau of Alcohol, Tobacco, Firearms and Explosives", "INTELLIGENCE", "AMERICAS", "US", "US firearms enforcement"),
        new("SECRET_SERVICE", "United States Secret Service", "INTELLIGENCE", "AMERICAS", "US", "US protective intelligence"),
        new("DIA", "Defense Intelligence Agency", "INTELLIGENCE", "AMERICAS", "US", "US military intelligence"),
        new("NGA", "National Geospatial-Intelligence Agency", "INTELLIGENCE", "AMERICAS", "US", "US geospatial intelligence"),
        new("NRO", "National Reconnaissance Office", "INTELLIGENCE", "AMERICAS", "US", "US reconnaissance"),
        new("ODNI", "Office of the Director of National Intelligence", "INTELLIGENCE", "AMERICAS", "US", "US intelligence coordination"),
        new("MI5", "Security Service (MI5)", "INTELLIGENCE", "EUROPE", "GB", "UK domestic intelligence"),
        new("MI6", "Secret Intelligence Service (MI6)", "INTELLIGENCE", "EUROPE", "GB", "UK foreign intelligence"),
        new("GCHQ", "Government Communications Headquarters", "INTELLIGENCE", "EUROPE", "GB", "UK signals intelligence"),
        new("NCA", "National Crime Agency", "INTELLIGENCE", "EUROPE", "GB", "UK serious crime"),
        new("BND", "Bundesnachrichtendienst", "INTELLIGENCE", "EUROPE", "DE", "German foreign intelligence"),
        new("BFV", "Bundesamt für Verfassungsschutz", "INTELLIGENCE", "EUROPE", "DE", "German domestic intelligence"),
        new("MAD", "Militärischer Abschirmdienst", "INTELLIGENCE", "EUROPE", "DE", "German military intelligence"),
        new("DGSE", "Direction Générale de la Sécurité Extérieure", "INTELLIGENCE", "EUROPE", "FR", "French foreign intelligence"),
        new("DGSI", "Direction Générale de la Sécurité Intérieure", "INTELLIGENCE", "EUROPE", "FR", "French domestic intelligence"),
        new("AIVD", "Algemene Inlichtingen- en Veiligheidsdienst", "INTELLIGENCE", "EUROPE", "NL", "Dutch intelligence"),
        new("MIVD", "Militaire Inlichtingen- en Veiligheidsdienst", "INTELLIGENCE", "EUROPE", "NL", "Dutch military intelligence"),
        new("AISI", "Agenzia Informazioni e Sicurezza Interna", "INTELLIGENCE", "EUROPE", "IT", "Italian domestic intelligence"),
        new("AISE", "Agenzia Informazioni e Sicurezza Esterna", "INTELLIGENCE", "EUROPE", "IT", "Italian foreign intelligence"),
        new("CNI", "Centro Nacional de Inteligencia", "INTELLIGENCE", "EUROPE", "ES", "Spanish intelligence"),
        new("NDB", "Nachrichtendienst des Bundes", "INTELLIGENCE", "EUROPE", "CH", "Swiss intelligence"),
        new("SAPO", "Säkerhetspolisen", "INTELLIGENCE", "EUROPE", "SE", "Swedish security service"),
        new("MUST", "Militära underrättelse- och säkerhetstjänsten", "INTELLIGENCE", "EUROPE", "SE", "Swedish military intelligence"),
        new("PST", "Politiets sikkerhetstjeneste", "INTELLIGENCE", "EUROPE", "NO", "Norwegian security service"),
        new("PET", "Politiets Efterretningstjeneste", "INTELLIGENCE", "EUROPE", "DK", "Danish security intelligence"),
        new("SUPO", "Suojelupoliisi", "INTELLIGENCE", "EUROPE", "FI", "Finnish security intelligence"),
        new("ABW", "Agencja Bezpieczeństwa Wewnętrznego", "INTELLIGENCE", "EUROPE", "PL", "Polish internal security"),
        new("AW", "Agencja Wywiadu", "INTELLIGENCE", "EUROPE", "PL", "Polish foreign intelligence"),
        new("BIS_CZ", "Bezpečnostní informační služba", "INTELLIGENCE", "EUROPE", "CZ", "Czech security intelligence"),
        new("FSB", "Federal Security Service", "INTELLIGENCE", "EUROPE", "RU", "Russian security service"),
        new("SVR", "Foreign Intelligence Service", "INTELLIGENCE", "EUROPE", "RU", "Russian foreign intelligence"),
        new("GRU", "Main Intelligence Directorate", "INTELLIGENCE", "EUROPE", "RU", "Russian military intelligence"),
        new("SBU", "Security Service of Ukraine", "INTELLIGENCE", "EUROPE", "UA", "Ukrainian security service"),
        new("MIT", "Millî İstihbarat Teşkilatı", "INTELLIGENCE", "EUROPE", "TR", "Turkish intelligence"),
        new("MOSSAD", "HaMossad leModiʿin uleTafkidim Meyuḥadim", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "IL", "Israeli foreign intelligence"),
        new("SHIN_BET", "Sherut haBitaẖon haKlali", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "IL", "Israeli internal security"),
        new("AMAN", "Agaf HaModi'in", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "IL", "Israeli military intelligence"),
        new("GIP", "General Intelligence Presidency", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "SA", "Saudi intelligence"),
        new("GID", "General Intelligence Directorate", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "JO", "Jordanian intelligence"),
        new("GIS", "General Intelligence Service", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "EG", "Egyptian intelligence"),
        new("SSA", "State Security Agency", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "ZA", "South African intelligence"),
        new("NIA", "National Intelligence Agency", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "ZA", "South African foreign intelligence"),
        new("SASS", "South African Secret Service", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "ZA", "South African secret service"),
        new("NIS", "National Intelligence Service", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "KE", "Kenyan intelligence"),
        new("DSS", "Department of State Services", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "NG", "Nigerian intelligence"),
        new("DGSN", "Direction Générale de la Sûreté Nationale", "INTELLIGENCE", "MIDDLE_EAST_AFRICA", "MA", "Moroccan intelligence"),
        new("MSS", "Ministry of State Security", "INTELLIGENCE", "ASIA_PACIFIC", "CN", "Chinese intelligence"),
        new("CAIFC", "China Association for International Friendly Contact", "INTELLIGENCE", "ASIA_PACIFIC", "CN", "Chinese military intelligence"),
        new("NAICHO", "Cabinet Intelligence and Research Office", "INTELLIGENCE", "ASIA_PACIFIC", "JP", "Japanese intelligence"),
        new("NIS_KR", "National Intelligence Service", "INTELLIGENCE", "ASIA_PACIFIC", "KR", "South Korean intelligence"),
        new("NSB", "National Security Bureau", "INTELLIGENCE", "ASIA_PACIFIC", "TW", "Taiwan intelligence"),
        new("RAW", "Research and Analysis Wing", "INTELLIGENCE", "ASIA_PACIFIC", "IN", "Indian foreign intelligence"),
        new("IB", "Intelligence Bureau", "INTELLIGENCE", "ASIA_PACIFIC", "IN", "Indian domestic intelligence"),
        new("ISI", "Inter-Services Intelligence", "INTELLIGENCE", "ASIA_PACIFIC", "PK", "Pakistani intelligence"),
        new("ASIS", "Australian Secret Intelligence Service", "INTELLIGENCE", "ASIA_PACIFIC", "AU", "Australian foreign intelligence"),
        new("ASIO", "Australian Security Intelligence Organisation", "INTELLIGENCE", "ASIA_PACIFIC", "AU", "Australian domestic intelligence"),
        new("ASD", "Australian Signals Directorate", "INTELLIGENCE", "ASIA_PACIFIC", "AU", "Australian signals intelligence"),
        new("NZSIS", "New Zealand Security Intelligence Service", "INTELLIGENCE", "ASIA_PACIFIC", "NZ", "New Zealand intelligence"),
        new("GCSB", "Government Communications Security Bureau", "INTELLIGENCE", "ASIA_PACIFIC", "NZ", "New Zealand signals intelligence"),
        new("CSIS", "Canadian Security Intelligence Service", "INTELLIGENCE", "AMERICAS", "CA", "Canadian intelligence"),
        new("CSE", "Communications Security Establishment", "INTELLIGENCE", "AMERICAS", "CA", "Canadian signals intelligence"),
        new("ABIN", "Agência Brasileira de Inteligência", "INTELLIGENCE", "AMERICAS", "BR", "Brazilian intelligence"),
        new("SIDE", "Secretaría de Inteligencia del Estado", "INTELLIGENCE", "AMERICAS", "AR", "Argentine intelligence"),
        new("CNI_CL", "Agencia Nacional de Inteligencia", "INTELLIGENCE", "AMERICAS", "CL", "Chilean intelligence"),
        new("CISEN", "Centro de Investigación y Seguridad Nacional", "INTELLIGENCE", "AMERICAS", "MX", "Mexican intelligence"),
        
        // ========== INTERNATIONAL LAW ENFORCEMENT ==========
        new("INTERPOL", "International Criminal Police Organization", "LAW_ENFORCEMENT", "GLOBAL", "INTL", "International police cooperation"),
        new("EUROPOL", "European Union Agency for Law Enforcement Cooperation", "LAW_ENFORCEMENT", "EUROPE", "EU", "EU police cooperation"),
        new("FATF", "Financial Action Task Force", "LAW_ENFORCEMENT", "GLOBAL", "INTL", "AML/CFT standards"),
        new("EGMONT", "Egmont Group of Financial Intelligence Units", "LAW_ENFORCEMENT", "GLOBAL", "INTL", "FIU cooperation"),
        new("MONEYVAL", "Committee of Experts on the Evaluation of Anti-Money Laundering Measures", "LAW_ENFORCEMENT", "EUROPE", "EU", "European AML evaluation"),
        new("APG", "Asia/Pacific Group on Money Laundering", "LAW_ENFORCEMENT", "ASIA_PACIFIC", "INTL", "Asia-Pacific AML"),
        new("CFATF", "Caribbean Financial Action Task Force", "LAW_ENFORCEMENT", "AMERICAS", "INTL", "Caribbean AML"),
        new("EAG", "Eurasian Group on Combating Money Laundering", "LAW_ENFORCEMENT", "EUROPE", "INTL", "Eurasian AML"),
        new("ESAAMLG", "Eastern and Southern Africa Anti-Money Laundering Group", "LAW_ENFORCEMENT", "MIDDLE_EAST_AFRICA", "INTL", "East/South African AML"),
        new("GABAC", "Groupe d'Action contre le Blanchiment d'Argent en Afrique Centrale", "LAW_ENFORCEMENT", "MIDDLE_EAST_AFRICA", "INTL", "Central African AML"),
        new("GAFILAT", "Financial Action Task Force of Latin America", "LAW_ENFORCEMENT", "AMERICAS", "INTL", "Latin American AML"),
        new("GIABA", "Inter-Governmental Action Group against Money Laundering in West Africa", "LAW_ENFORCEMENT", "MIDDLE_EAST_AFRICA", "INTL", "West African AML"),
        new("MENAFATF", "Middle East and North Africa Financial Action Task Force", "LAW_ENFORCEMENT", "MIDDLE_EAST_AFRICA", "INTL", "MENA AML"),
        
        // ========== FINANCIAL REGULATORS ==========
        new("SEC", "Securities and Exchange Commission", "REGULATOR", "AMERICAS", "US", "US securities regulator"),
        new("CFTC", "Commodity Futures Trading Commission", "REGULATOR", "AMERICAS", "US", "US derivatives regulator"),
        new("OCC", "Office of the Comptroller of the Currency", "REGULATOR", "AMERICAS", "US", "US bank regulator"),
        new("FDIC", "Federal Deposit Insurance Corporation", "REGULATOR", "AMERICAS", "US", "US deposit insurance"),
        new("FINRA", "Financial Industry Regulatory Authority", "REGULATOR", "AMERICAS", "US", "US broker-dealer regulator"),
        new("NCUA", "National Credit Union Administration", "REGULATOR", "AMERICAS", "US", "US credit union regulator"),
        new("CFPB", "Consumer Financial Protection Bureau", "REGULATOR", "AMERICAS", "US", "US consumer finance"),
        new("FCA", "Financial Conduct Authority", "REGULATOR", "EUROPE", "GB", "UK conduct regulator"),
        new("PRA", "Prudential Regulation Authority", "REGULATOR", "EUROPE", "GB", "UK prudential regulator"),
        new("ESMA", "European Securities and Markets Authority", "REGULATOR", "EUROPE", "EU", "EU securities regulator"),
        new("EBA", "European Banking Authority", "REGULATOR", "EUROPE", "EU", "EU banking regulator"),
        new("EIOPA", "European Insurance and Occupational Pensions Authority", "REGULATOR", "EUROPE", "EU", "EU insurance regulator"),
        new("BAFIN", "Bundesanstalt für Finanzdienstleistungsaufsicht", "REGULATOR", "EUROPE", "DE", "German financial regulator"),
        new("AMF", "Autorité des marchés financiers", "REGULATOR", "EUROPE", "FR", "French financial regulator"),
        new("ACPR", "Autorité de contrôle prudentiel et de résolution", "REGULATOR", "EUROPE", "FR", "French prudential regulator"),
        new("CONSOB", "Commissione Nazionale per le Società e la Borsa", "REGULATOR", "EUROPE", "IT", "Italian securities regulator"),
        new("CNMV", "Comisión Nacional del Mercado de Valores", "REGULATOR", "EUROPE", "ES", "Spanish securities regulator"),
        new("FINMA", "Swiss Financial Market Supervisory Authority", "REGULATOR", "EUROPE", "CH", "Swiss financial regulator"),
        new("AFM", "Autoriteit Financiële Markten", "REGULATOR", "EUROPE", "NL", "Dutch financial regulator"),
        new("FSMA", "Financial Services and Markets Authority", "REGULATOR", "EUROPE", "BE", "Belgian financial regulator"),
        new("FMA_AT", "Finanzmarktaufsicht", "REGULATOR", "EUROPE", "AT", "Austrian financial regulator"),
        new("CMVM", "Comissão do Mercado de Valores Mobiliários", "REGULATOR", "EUROPE", "PT", "Portuguese securities regulator"),
        new("HCMC", "Hellenic Capital Market Commission", "REGULATOR", "EUROPE", "GR", "Greek securities regulator"),
        new("KNF", "Komisja Nadzoru Finansowego", "REGULATOR", "EUROPE", "PL", "Polish financial regulator"),
        new("CBR_REG", "Central Bank of Russia (Regulatory)", "REGULATOR", "EUROPE", "RU", "Russian financial regulator"),
        new("NBRB", "National Bank of the Republic of Belarus", "REGULATOR", "EUROPE", "BY", "Belarusian regulator"),
        new("CSRC", "China Securities Regulatory Commission", "REGULATOR", "ASIA_PACIFIC", "CN", "Chinese securities regulator"),
        new("CBIRC", "China Banking and Insurance Regulatory Commission", "REGULATOR", "ASIA_PACIFIC", "CN", "Chinese banking regulator"),
        new("SAFE", "State Administration of Foreign Exchange", "REGULATOR", "ASIA_PACIFIC", "CN", "Chinese forex regulator"),
        new("FSA_JP", "Financial Services Agency", "REGULATOR", "ASIA_PACIFIC", "JP", "Japanese financial regulator"),
        new("JFSA", "Japan Financial Services Agency", "REGULATOR", "ASIA_PACIFIC", "JP", "Japanese FSA"),
        new("SEBI", "Securities and Exchange Board of India", "REGULATOR", "ASIA_PACIFIC", "IN", "Indian securities regulator"),
        new("IRDAI", "Insurance Regulatory and Development Authority of India", "REGULATOR", "ASIA_PACIFIC", "IN", "Indian insurance regulator"),
        new("PFRDA", "Pension Fund Regulatory and Development Authority", "REGULATOR", "ASIA_PACIFIC", "IN", "Indian pension regulator"),
        new("SFC", "Securities and Futures Commission", "REGULATOR", "ASIA_PACIFIC", "HK", "Hong Kong securities regulator"),
        new("FSC_KR", "Financial Services Commission", "REGULATOR", "ASIA_PACIFIC", "KR", "Korean financial regulator"),
        new("FSS", "Financial Supervisory Service", "REGULATOR", "ASIA_PACIFIC", "KR", "Korean supervisory service"),
        new("FSC_TW", "Financial Supervisory Commission", "REGULATOR", "ASIA_PACIFIC", "TW", "Taiwan financial regulator"),
        new("OJK", "Otoritas Jasa Keuangan", "REGULATOR", "ASIA_PACIFIC", "ID", "Indonesian financial regulator"),
        new("SEC_TH", "Securities and Exchange Commission", "REGULATOR", "ASIA_PACIFIC", "TH", "Thai securities regulator"),
        new("SEC_PH", "Securities and Exchange Commission", "REGULATOR", "ASIA_PACIFIC", "PH", "Philippine securities regulator"),
        new("SC", "Securities Commission Malaysia", "REGULATOR", "ASIA_PACIFIC", "MY", "Malaysian securities regulator"),
        new("SSC", "State Securities Commission", "REGULATOR", "ASIA_PACIFIC", "VN", "Vietnamese securities regulator"),
        new("ASIC", "Australian Securities and Investments Commission", "REGULATOR", "ASIA_PACIFIC", "AU", "Australian securities regulator"),
        new("APRA", "Australian Prudential Regulation Authority", "REGULATOR", "ASIA_PACIFIC", "AU", "Australian prudential regulator"),
        new("FMA_NZ", "Financial Markets Authority", "REGULATOR", "ASIA_PACIFIC", "NZ", "New Zealand financial regulator"),
        new("RBNZ_REG", "Reserve Bank of New Zealand (Regulatory)", "REGULATOR", "ASIA_PACIFIC", "NZ", "New Zealand prudential regulator"),
        new("OSFI", "Office of the Superintendent of Financial Institutions", "REGULATOR", "AMERICAS", "CA", "Canadian financial regulator"),
        new("AMF_QC", "Autorité des marchés financiers (Quebec)", "REGULATOR", "AMERICAS", "CA", "Quebec financial regulator"),
        new("CVM", "Comissão de Valores Mobiliários", "REGULATOR", "AMERICAS", "BR", "Brazilian securities regulator"),
        new("CNV", "Comisión Nacional de Valores", "REGULATOR", "AMERICAS", "AR", "Argentine securities regulator"),
        new("CMF", "Comisión para el Mercado Financiero", "REGULATOR", "AMERICAS", "CL", "Chilean financial regulator"),
        new("CNBV", "Comisión Nacional Bancaria y de Valores", "REGULATOR", "AMERICAS", "MX", "Mexican banking regulator"),
        new("FSCA", "Financial Sector Conduct Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "ZA", "South African conduct regulator"),
        new("PA", "Prudential Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "ZA", "South African prudential regulator"),
        new("FIC", "Financial Intelligence Centre", "REGULATOR", "MIDDLE_EAST_AFRICA", "ZA", "South African FIU"),
        new("CMA_KE", "Capital Markets Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "KE", "Kenyan capital markets regulator"),
        new("SEC_NG", "Securities and Exchange Commission", "REGULATOR", "MIDDLE_EAST_AFRICA", "NG", "Nigerian securities regulator"),
        new("SEC_GH", "Securities and Exchange Commission", "REGULATOR", "MIDDLE_EAST_AFRICA", "GH", "Ghanaian securities regulator"),
        new("CMA_EG", "Egyptian Financial Regulatory Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "EG", "Egyptian financial regulator"),
        new("CMA_SA", "Capital Market Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "SA", "Saudi capital markets regulator"),
        new("SCA", "Securities and Commodities Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "AE", "UAE securities regulator"),
        new("DFSA", "Dubai Financial Services Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "AE", "DIFC regulator"),
        new("ADGM_FSRA", "ADGM Financial Services Regulatory Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "AE", "ADGM regulator"),
        new("QFC_RA", "Qatar Financial Centre Regulatory Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "QA", "QFC regulator"),
        new("CBB_REG", "Central Bank of Bahrain (Regulatory)", "REGULATOR", "MIDDLE_EAST_AFRICA", "BH", "Bahraini regulator"),
        new("CMA_KW", "Capital Markets Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "KW", "Kuwaiti capital markets regulator"),
        new("CMA_OM", "Capital Market Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "OM", "Omani capital markets regulator"),
        new("ISA", "Israel Securities Authority", "REGULATOR", "MIDDLE_EAST_AFRICA", "IL", "Israeli securities regulator"),
        
        // ========== KORENET INTERNAL SYSTEMS ==========
        new("LICK", "Ledger Integrity and Cryptographic Key Service", "KORENET", "GLOBAL", "KORENET", "KoreNet authentication service"),
        new("GBCC", "Global Bank Compliance and Control Authority", "KORENET", "GLOBAL", "KORENET", "KoreNet bank compliance automation"),
        new("ULL", "Universal Ledger Layer", "KORENET", "GLOBAL", "KORENET", "KoreNet ledger broadcast"),
        new("APO", "Asset Position Orchestrator", "KORENET", "GLOBAL", "KORENET", "KoreNet asset state management"),
        new("SENTINEL", "KoreNet Sentinel Monitoring", "KORENET", "GLOBAL", "KORENET", "KoreNet escalation system"),
        new("KORE_VAULT", "KoreNet Master Vault", "KORENET", "GLOBAL", "KORENET", "KoreNet vault management"),
        new("KORE_LEDGER", "KoreNet Core Ledger", "KORENET", "GLOBAL", "KORENET", "KoreNet ledger service"),
        new("KORE_ORACLE", "KoreNet Oracle Service", "KORENET", "GLOBAL", "KORENET", "KoreNet price oracle"),
        new("KORE_ROUTER", "KoreNet Payment Router", "KORENET", "GLOBAL", "KORENET", "KoreNet payment routing"),
        new("KORE_SETTLEMENT", "KoreNet Settlement Engine", "KORENET", "GLOBAL", "KORENET", "KoreNet settlement processing"),
        new("KORE_COMPLIANCE", "KoreNet Compliance Service", "KORENET", "GLOBAL", "KORENET", "KoreNet compliance monitoring"),
        new("KORE_GUARD", "KoreNet Guard Service", "KORENET", "GLOBAL", "KORENET", "KoreNet security monitoring"),
        new("KORE_PULSE", "KoreNet Pulse Monitor", "KORENET", "GLOBAL", "KORENET", "KoreNet health monitoring"),
        new("KORE_NETWORK", "KoreNet Network Service", "KORENET", "GLOBAL", "KORENET", "KoreNet network management"),
        new("KORE_ORCHESTRATOR", "KoreNet Orchestrator", "KORENET", "GLOBAL", "KORENET", "KoreNet workflow orchestration"),
        
        // ========== COMMERCIAL BANKS - GLOBAL ==========
        // US Banks
        new("JPM", "JPMorgan Chase & Co.", "COMMERCIAL_BANK", "AMERICAS", "US", "US global bank"),
        new("CITI", "Citigroup Inc.", "COMMERCIAL_BANK", "AMERICAS", "US", "US global bank"),
        new("BOFA", "Bank of America Corporation", "COMMERCIAL_BANK", "AMERICAS", "US", "US national bank"),
        new("WELLS_FARGO", "Wells Fargo & Company", "COMMERCIAL_BANK", "AMERICAS", "US", "US national bank"),
        new("GOLDMAN", "Goldman Sachs Group, Inc.", "INVESTMENT_BANK", "AMERICAS", "US", "US investment bank"),
        new("MORGAN_STANLEY", "Morgan Stanley", "INVESTMENT_BANK", "AMERICAS", "US", "US investment bank"),
        new("US_BANK", "U.S. Bancorp", "COMMERCIAL_BANK", "AMERICAS", "US", "US regional bank"),
        new("PNC", "PNC Financial Services Group", "COMMERCIAL_BANK", "AMERICAS", "US", "US regional bank"),
        new("TRUIST", "Truist Financial Corporation", "COMMERCIAL_BANK", "AMERICAS", "US", "US regional bank"),
        new("CAPITAL_ONE", "Capital One Financial Corporation", "COMMERCIAL_BANK", "AMERICAS", "US", "US consumer bank"),
        new("TD_US", "TD Bank, N.A.", "COMMERCIAL_BANK", "AMERICAS", "US", "US subsidiary of TD"),
        new("BNY_MELLON", "Bank of New York Mellon Corporation", "COMMERCIAL_BANK", "AMERICAS", "US", "US custody bank"),
        new("STATE_STREET", "State Street Corporation", "COMMERCIAL_BANK", "AMERICAS", "US", "US custody bank"),
        new("NORTHERN_TRUST", "Northern Trust Corporation", "COMMERCIAL_BANK", "AMERICAS", "US", "US custody bank"),
        
        // UK Banks
        new("BARCLAYS", "Barclays PLC", "COMMERCIAL_BANK", "EUROPE", "GB", "UK global bank"),
        new("HSBC", "HSBC Holdings plc", "COMMERCIAL_BANK", "EUROPE", "GB", "UK global bank"),
        new("LLOYDS", "Lloyds Banking Group plc", "COMMERCIAL_BANK", "EUROPE", "GB", "UK retail bank"),
        new("NATWEST", "NatWest Group plc", "COMMERCIAL_BANK", "EUROPE", "GB", "UK retail bank"),
        new("STANDARD_CHARTERED", "Standard Chartered PLC", "COMMERCIAL_BANK", "EUROPE", "GB", "UK emerging markets bank"),
        new("SANTANDER_UK", "Santander UK plc", "COMMERCIAL_BANK", "EUROPE", "GB", "UK subsidiary of Santander"),
        new("VIRGIN_MONEY", "Virgin Money UK PLC", "COMMERCIAL_BANK", "EUROPE", "GB", "UK challenger bank"),
        new("METRO_BANK", "Metro Bank PLC", "COMMERCIAL_BANK", "EUROPE", "GB", "UK challenger bank"),
        
        // European Banks
        new("DEUTSCHE", "Deutsche Bank AG", "COMMERCIAL_BANK", "EUROPE", "DE", "German global bank"),
        new("COMMERZBANK", "Commerzbank AG", "COMMERCIAL_BANK", "EUROPE", "DE", "German commercial bank"),
        new("DZ_BANK", "DZ Bank AG", "COMMERCIAL_BANK", "EUROPE", "DE", "German cooperative bank"),
        new("KFW", "KfW Bankengruppe", "COMMERCIAL_BANK", "EUROPE", "DE", "German development bank"),
        new("BNP_PARIBAS", "BNP Paribas S.A.", "COMMERCIAL_BANK", "EUROPE", "FR", "French global bank"),
        new("CREDIT_AGRICOLE", "Crédit Agricole S.A.", "COMMERCIAL_BANK", "EUROPE", "FR", "French cooperative bank"),
        new("SOCIETE_GENERALE", "Société Générale S.A.", "COMMERCIAL_BANK", "EUROPE", "FR", "French global bank"),
        new("BPCE", "Groupe BPCE", "COMMERCIAL_BANK", "EUROPE", "FR", "French cooperative bank"),
        new("UBS", "UBS Group AG", "COMMERCIAL_BANK", "EUROPE", "CH", "Swiss global bank"),
        new("CREDIT_SUISSE", "Credit Suisse Group AG", "COMMERCIAL_BANK", "EUROPE", "CH", "Swiss global bank"),
        new("ING", "ING Group N.V.", "COMMERCIAL_BANK", "EUROPE", "NL", "Dutch global bank"),
        new("ABN_AMRO", "ABN AMRO Bank N.V.", "COMMERCIAL_BANK", "EUROPE", "NL", "Dutch commercial bank"),
        new("RABOBANK", "Rabobank", "COMMERCIAL_BANK", "EUROPE", "NL", "Dutch cooperative bank"),
        new("SANTANDER", "Banco Santander, S.A.", "COMMERCIAL_BANK", "EUROPE", "ES", "Spanish global bank"),
        new("BBVA", "Banco Bilbao Vizcaya Argentaria, S.A.", "COMMERCIAL_BANK", "EUROPE", "ES", "Spanish global bank"),
        new("CAIXABANK", "CaixaBank, S.A.", "COMMERCIAL_BANK", "EUROPE", "ES", "Spanish retail bank"),
        new("UNICREDIT", "UniCredit S.p.A.", "COMMERCIAL_BANK", "EUROPE", "IT", "Italian global bank"),
        new("INTESA_SANPAOLO", "Intesa Sanpaolo S.p.A.", "COMMERCIAL_BANK", "EUROPE", "IT", "Italian retail bank"),
        new("NORDEA", "Nordea Bank Abp", "COMMERCIAL_BANK", "EUROPE", "FI", "Nordic bank"),
        new("SEB", "Skandinaviska Enskilda Banken AB", "COMMERCIAL_BANK", "EUROPE", "SE", "Swedish bank"),
        new("SWEDBANK", "Swedbank AB", "COMMERCIAL_BANK", "EUROPE", "SE", "Swedish bank"),
        new("HANDELSBANKEN", "Svenska Handelsbanken AB", "COMMERCIAL_BANK", "EUROPE", "SE", "Swedish bank"),
        new("DANSKE_BANK", "Danske Bank A/S", "COMMERCIAL_BANK", "EUROPE", "DK", "Danish bank"),
        new("DNB_BANK", "DNB Bank ASA", "COMMERCIAL_BANK", "EUROPE", "NO", "Norwegian bank"),
        new("KBC", "KBC Group N.V.", "COMMERCIAL_BANK", "EUROPE", "BE", "Belgian bank"),
        new("ERSTE", "Erste Group Bank AG", "COMMERCIAL_BANK", "EUROPE", "AT", "Austrian bank"),
        new("RAIFFEISEN", "Raiffeisen Bank International AG", "COMMERCIAL_BANK", "EUROPE", "AT", "Austrian bank"),
        new("SBERBANK", "Sberbank of Russia", "COMMERCIAL_BANK", "EUROPE", "RU", "Russian bank"),
        new("VTB", "VTB Bank", "COMMERCIAL_BANK", "EUROPE", "RU", "Russian bank"),
        new("ALFA_BANK", "Alfa-Bank", "COMMERCIAL_BANK", "EUROPE", "RU", "Russian private bank"),
        new("PRIVATBANK", "PrivatBank", "COMMERCIAL_BANK", "EUROPE", "UA", "Ukrainian bank"),
        new("GARANTI", "Garanti BBVA", "COMMERCIAL_BANK", "EUROPE", "TR", "Turkish bank"),
        new("ISBANK", "Türkiye İş Bankası", "COMMERCIAL_BANK", "EUROPE", "TR", "Turkish bank"),
        new("AKBANK", "Akbank T.A.Ş.", "COMMERCIAL_BANK", "EUROPE", "TR", "Turkish bank"),
        
        // Asian Banks
        new("ICBC", "Industrial and Commercial Bank of China", "COMMERCIAL_BANK", "ASIA_PACIFIC", "CN", "Chinese state bank"),
        new("CCB", "China Construction Bank Corporation", "COMMERCIAL_BANK", "ASIA_PACIFIC", "CN", "Chinese state bank"),
        new("ABC", "Agricultural Bank of China", "COMMERCIAL_BANK", "ASIA_PACIFIC", "CN", "Chinese state bank"),
        new("BOC", "Bank of China Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "CN", "Chinese state bank"),
        new("BOCOM", "Bank of Communications", "COMMERCIAL_BANK", "ASIA_PACIFIC", "CN", "Chinese commercial bank"),
        new("CMB", "China Merchants Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "CN", "Chinese commercial bank"),
        new("CITIC", "CITIC Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "CN", "Chinese commercial bank"),
        new("SPDB", "Shanghai Pudong Development Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "CN", "Chinese commercial bank"),
        new("CEB", "China Everbright Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "CN", "Chinese commercial bank"),
        new("MUFG", "Mitsubishi UFJ Financial Group", "COMMERCIAL_BANK", "ASIA_PACIFIC", "JP", "Japanese megabank"),
        new("MIZUHO", "Mizuho Financial Group", "COMMERCIAL_BANK", "ASIA_PACIFIC", "JP", "Japanese megabank"),
        new("SMBC", "Sumitomo Mitsui Banking Corporation", "COMMERCIAL_BANK", "ASIA_PACIFIC", "JP", "Japanese megabank"),
        new("NOMURA", "Nomura Holdings, Inc.", "INVESTMENT_BANK", "ASIA_PACIFIC", "JP", "Japanese investment bank"),
        new("DAIWA", "Daiwa Securities Group Inc.", "INVESTMENT_BANK", "ASIA_PACIFIC", "JP", "Japanese investment bank"),
        new("DBS", "DBS Bank Ltd.", "COMMERCIAL_BANK", "ASIA_PACIFIC", "SG", "Singapore bank"),
        new("OCBC", "Oversea-Chinese Banking Corporation", "COMMERCIAL_BANK", "ASIA_PACIFIC", "SG", "Singapore bank"),
        new("UOB", "United Overseas Bank Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "SG", "Singapore bank"),
        new("HANG_SENG", "Hang Seng Bank Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "HK", "Hong Kong bank"),
        new("BOC_HK", "Bank of China (Hong Kong)", "COMMERCIAL_BANK", "ASIA_PACIFIC", "HK", "Hong Kong bank"),
        new("HSBC_HK", "HSBC Hong Kong", "COMMERCIAL_BANK", "ASIA_PACIFIC", "HK", "Hong Kong bank"),
        new("STANDARD_CHARTERED_HK", "Standard Chartered Hong Kong", "COMMERCIAL_BANK", "ASIA_PACIFIC", "HK", "Hong Kong bank"),
        new("KB_KOOKMIN", "KB Kookmin Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "KR", "Korean bank"),
        new("SHINHAN", "Shinhan Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "KR", "Korean bank"),
        new("WOORI", "Woori Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "KR", "Korean bank"),
        new("HANA", "Hana Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "KR", "Korean bank"),
        new("CTBC", "CTBC Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "TW", "Taiwan bank"),
        new("MEGA", "Mega International Commercial Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "TW", "Taiwan bank"),
        new("CATHAY", "Cathay United Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "TW", "Taiwan bank"),
        new("BRI", "Bank Rakyat Indonesia", "COMMERCIAL_BANK", "ASIA_PACIFIC", "ID", "Indonesian bank"),
        new("MANDIRI", "Bank Mandiri", "COMMERCIAL_BANK", "ASIA_PACIFIC", "ID", "Indonesian bank"),
        new("BCA", "Bank Central Asia", "COMMERCIAL_BANK", "ASIA_PACIFIC", "ID", "Indonesian bank"),
        new("BNI", "Bank Negara Indonesia", "COMMERCIAL_BANK", "ASIA_PACIFIC", "ID", "Indonesian bank"),
        new("MAYBANK", "Malayan Banking Berhad", "COMMERCIAL_BANK", "ASIA_PACIFIC", "MY", "Malaysian bank"),
        new("CIMB", "CIMB Group Holdings Berhad", "COMMERCIAL_BANK", "ASIA_PACIFIC", "MY", "Malaysian bank"),
        new("PUBLIC_BANK", "Public Bank Berhad", "COMMERCIAL_BANK", "ASIA_PACIFIC", "MY", "Malaysian bank"),
        new("BANGKOK_BANK", "Bangkok Bank Public Company Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "TH", "Thai bank"),
        new("KASIKORNBANK", "Kasikornbank Public Company Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "TH", "Thai bank"),
        new("SCB_TH", "Siam Commercial Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "TH", "Thai bank"),
        new("BDO", "BDO Unibank, Inc.", "COMMERCIAL_BANK", "ASIA_PACIFIC", "PH", "Philippine bank"),
        new("BPI", "Bank of the Philippine Islands", "COMMERCIAL_BANK", "ASIA_PACIFIC", "PH", "Philippine bank"),
        new("METROBANK_PH", "Metropolitan Bank and Trust Company", "COMMERCIAL_BANK", "ASIA_PACIFIC", "PH", "Philippine bank"),
        new("VIETCOMBANK", "Joint Stock Commercial Bank for Foreign Trade of Vietnam", "COMMERCIAL_BANK", "ASIA_PACIFIC", "VN", "Vietnamese bank"),
        new("VIETINBANK", "Vietnam Joint Stock Commercial Bank for Industry and Trade", "COMMERCIAL_BANK", "ASIA_PACIFIC", "VN", "Vietnamese bank"),
        new("BIDV", "Bank for Investment and Development of Vietnam", "COMMERCIAL_BANK", "ASIA_PACIFIC", "VN", "Vietnamese bank"),
        new("HDFC", "HDFC Bank Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "IN", "Indian private bank"),
        new("ICICI", "ICICI Bank Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "IN", "Indian private bank"),
        new("SBI", "State Bank of India", "COMMERCIAL_BANK", "ASIA_PACIFIC", "IN", "Indian state bank"),
        new("AXIS", "Axis Bank Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "IN", "Indian private bank"),
        new("KOTAK", "Kotak Mahindra Bank Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "IN", "Indian private bank"),
        new("HBL", "Habib Bank Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "PK", "Pakistani bank"),
        new("UBL", "United Bank Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "PK", "Pakistani bank"),
        new("MCB", "MCB Bank Limited", "COMMERCIAL_BANK", "ASIA_PACIFIC", "PK", "Pakistani bank"),
        
        // Australian Banks
        new("ANZ", "Australia and New Zealand Banking Group", "COMMERCIAL_BANK", "ASIA_PACIFIC", "AU", "Australian bank"),
        new("NAB", "National Australia Bank", "COMMERCIAL_BANK", "ASIA_PACIFIC", "AU", "Australian bank"),
        new("CBA", "Commonwealth Bank of Australia", "COMMERCIAL_BANK", "ASIA_PACIFIC", "AU", "Australian bank"),
        new("WESTPAC", "Westpac Banking Corporation", "COMMERCIAL_BANK", "ASIA_PACIFIC", "AU", "Australian bank"),
        new("MACQUARIE", "Macquarie Group Limited", "INVESTMENT_BANK", "ASIA_PACIFIC", "AU", "Australian investment bank"),
        
        // Canadian Banks
        new("TD", "Toronto-Dominion Bank", "COMMERCIAL_BANK", "AMERICAS", "CA", "Canadian bank"),
        new("RBC", "Royal Bank of Canada", "COMMERCIAL_BANK", "AMERICAS", "CA", "Canadian bank"),
        new("SCOTIABANK", "Bank of Nova Scotia", "COMMERCIAL_BANK", "AMERICAS", "CA", "Canadian bank"),
        new("BMO", "Bank of Montreal", "COMMERCIAL_BANK", "AMERICAS", "CA", "Canadian bank"),
        new("CIBC", "Canadian Imperial Bank of Commerce", "COMMERCIAL_BANK", "AMERICAS", "CA", "Canadian bank"),
        new("NATIONAL_BANK_CA", "National Bank of Canada", "COMMERCIAL_BANK", "AMERICAS", "CA", "Canadian bank"),
        
        // Latin American Banks
        new("ITAU", "Itaú Unibanco Holding S.A.", "COMMERCIAL_BANK", "AMERICAS", "BR", "Brazilian bank"),
        new("BRADESCO", "Banco Bradesco S.A.", "COMMERCIAL_BANK", "AMERICAS", "BR", "Brazilian bank"),
        new("BANCO_DO_BRASIL", "Banco do Brasil S.A.", "COMMERCIAL_BANK", "AMERICAS", "BR", "Brazilian state bank"),
        new("SANTANDER_BR", "Banco Santander Brasil S.A.", "COMMERCIAL_BANK", "AMERICAS", "BR", "Brazilian subsidiary"),
        new("BTG_PACTUAL", "BTG Pactual", "INVESTMENT_BANK", "AMERICAS", "BR", "Brazilian investment bank"),
        new("BANORTE", "Grupo Financiero Banorte", "COMMERCIAL_BANK", "AMERICAS", "MX", "Mexican bank"),
        new("BBVA_MX", "BBVA México", "COMMERCIAL_BANK", "AMERICAS", "MX", "Mexican subsidiary"),
        new("SANTANDER_MX", "Banco Santander México", "COMMERCIAL_BANK", "AMERICAS", "MX", "Mexican subsidiary"),
        new("BANCO_GALICIA", "Banco de Galicia y Buenos Aires", "COMMERCIAL_BANK", "AMERICAS", "AR", "Argentine bank"),
        new("BANCO_MACRO", "Banco Macro S.A.", "COMMERCIAL_BANK", "AMERICAS", "AR", "Argentine bank"),
        new("BANCO_DE_CHILE", "Banco de Chile", "COMMERCIAL_BANK", "AMERICAS", "CL", "Chilean bank"),
        new("BANCO_SANTANDER_CL", "Banco Santander Chile", "COMMERCIAL_BANK", "AMERICAS", "CL", "Chilean subsidiary"),
        new("BCP", "Banco de Crédito del Perú", "COMMERCIAL_BANK", "AMERICAS", "PE", "Peruvian bank"),
        new("BANCOLOMBIA", "Bancolombia S.A.", "COMMERCIAL_BANK", "AMERICAS", "CO", "Colombian bank"),
        
        // South African Banks
        new("FNB", "First National Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "ZA", "South African bank"),
        new("ABSA", "ABSA Group Limited", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "ZA", "South African bank"),
        new("CAPITEC", "Capitec Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "ZA", "South African retail bank"),
        new("NEDBANK", "Nedbank Group Limited", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "ZA", "South African bank"),
        new("STANDARD_BANK", "Standard Bank Group Limited", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "ZA", "South African bank"),
        new("INVESTEC", "Investec Bank Limited", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "ZA", "South African specialist bank"),
        new("AFRICAN_BANK", "African Bank Limited", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "ZA", "South African retail bank"),
        new("BIDVEST_BANK", "Bidvest Bank Limited", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "ZA", "South African bank"),
        
        // Middle East Banks
        new("EMIRATES_NBD", "Emirates NBD PJSC", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "AE", "UAE bank"),
        new("FAB", "First Abu Dhabi Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "AE", "UAE bank"),
        new("ADCB", "Abu Dhabi Commercial Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "AE", "UAE bank"),
        new("DIB", "Dubai Islamic Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "AE", "UAE Islamic bank"),
        new("MASHREQ", "Mashreqbank PSC", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "AE", "UAE bank"),
        new("NCB", "The National Commercial Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "SA", "Saudi bank"),
        new("AL_RAJHI", "Al Rajhi Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "SA", "Saudi Islamic bank"),
        new("SAMBA", "Samba Financial Group", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "SA", "Saudi bank"),
        new("RIYAD_BANK", "Riyad Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "SA", "Saudi bank"),
        new("QNB", "Qatar National Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "QA", "Qatari bank"),
        new("NBK", "National Bank of Kuwait", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "KW", "Kuwaiti bank"),
        new("BANK_MUSCAT", "Bank Muscat", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "OM", "Omani bank"),
        new("ARAB_BANK", "Arab Bank PLC", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "JO", "Jordanian bank"),
        new("BANK_LEUMI", "Bank Leumi", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "IL", "Israeli bank"),
        new("BANK_HAPOALIM", "Bank Hapoalim", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "IL", "Israeli bank"),
        
        // African Banks
        new("ECOBANK", "Ecobank Transnational Incorporated", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "TG", "Pan-African bank"),
        new("EQUITY_BANK", "Equity Group Holdings", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "KE", "Kenyan bank"),
        new("KCB", "Kenya Commercial Bank Group", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "KE", "Kenyan bank"),
        new("ZENITH_BANK", "Zenith Bank Plc", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "NG", "Nigerian bank"),
        new("GTB", "Guaranty Trust Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "NG", "Nigerian bank"),
        new("ACCESS_BANK", "Access Bank Plc", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "NG", "Nigerian bank"),
        new("FIRST_BANK_NG", "First Bank of Nigeria", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "NG", "Nigerian bank"),
        new("UBA", "United Bank for Africa", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "NG", "Nigerian pan-African bank"),
        new("STANBIC", "Stanbic Holdings", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "KE", "Standard Bank subsidiary"),
        new("ATTIJARIWAFA", "Attijariwafa Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "MA", "Moroccan bank"),
        new("BMCE", "Bank of Africa (formerly BMCE)", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "MA", "Moroccan bank"),
        new("CIB_EG", "Commercial International Bank", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "EG", "Egyptian bank"),
        new("NBE_BANK", "National Bank of Egypt", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "EG", "Egyptian state bank"),
        new("BANQUE_MISR", "Banque Misr", "COMMERCIAL_BANK", "MIDDLE_EAST_AFRICA", "EG", "Egyptian state bank")
    };
    
    public static List<DataSource> GetAllSources() => _sources;
    
    public static List<DataSource> GetSourcesByCategory(string category) => 
        _sources.Where(s => s.Category == category).ToList();
    
    public static List<DataSource> GetSourcesByRegion(string region) => 
        _sources.Where(s => s.Region == region).ToList();
    
    public static List<DataSource> GetSourcesByCountry(string country) => 
        _sources.Where(s => s.Country == country).ToList();
    
    public static DataSource? GetSource(string code) => 
        _sources.FirstOrDefault(s => s.Code == code);
    
    public static int TotalSourceCount => _sources.Count;
}

public class RegulatoryRestriction
{
    public string RestrictionId { get; set; } = Guid.NewGuid().ToString();
    public string? EntityId { get; set; }
    public string? EntityName { get; set; }
    public string? RestrictionType { get; set; }
    public string? Reason { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public string? RegulatoryReference { get; set; }
    public string? SanctionsProgram { get; set; }
    public string? FedwireRef { get; set; }
    public DateTime? SlaDeadline { get; set; }
    public string? Source { get; set; }
    public string? ReportingEntityName { get; set; }
    public string? TargetEntityName { get; set; }
    public string? ReferenceEntityName { get; set; }
    public string? ReportedBy { get; set; }
}

public class RegulatoryDataService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<RegulatoryDataService> _logger;

    public RegulatoryDataService(IConfiguration configuration, ILogger<RegulatoryDataService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<List<RegulatoryRestriction>> GetRestrictionsAsync(string source, string? entityId)
    {
        var restrictions = new List<RegulatoryRestriction>();
        
        try
        {
            var connectionString = _configuration.GetConnectionString("FabricSqlDb")
                ?? _configuration.GetConnectionString("PostgreSQL")
                ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING");

            if (!string.IsNullOrEmpty(connectionString))
            {
                await using var conn = KoreDb.CreateResolved(connectionString, _configuration, "FabricSqlDb");
                await conn.OpenAsync();

                var query = KoreDb.Sql(@"
                    SELECT restriction_id, entity_id, restriction_type, reason, created_at,
                           regulatory_reference, sanctions_program, fedwire_ref, sla_deadline, source,
                           entity_name, reporting_entity_name, target_entity_name, reference_entity_name, reported_by
                    FROM regulatory_restrictions
                    WHERE source = @source AND is_active = true");

                if (!string.IsNullOrEmpty(entityId))
                {
                    query += " AND entity_id = @entityId";
                }

                await using var cmd = conn.CreateCommand();
                cmd.CommandText = query;
                cmd.AddParam("@source", source);
                if (!string.IsNullOrEmpty(entityId))
                {
                    cmd.AddParam("@entityId", entityId);
                }
                
                using var reader = await cmd.ExecuteReaderAsync();
                while (await reader.ReadAsync())
                {
                    restrictions.Add(new RegulatoryRestriction
                    {
                        RestrictionId = reader.GetGuid(0).ToString(),
                        EntityId = reader.IsDBNull(1) ? null : reader.GetString(1),
                        RestrictionType = reader.IsDBNull(2) ? null : reader.GetString(2),
                        Reason = reader.IsDBNull(3) ? null : reader.GetString(3),
                        CreatedAt = reader.GetDateTime(4),
                        RegulatoryReference = reader.IsDBNull(5) ? null : reader.GetString(5),
                        SanctionsProgram = reader.IsDBNull(6) ? null : reader.GetString(6),
                        FedwireRef = reader.IsDBNull(7) ? null : reader.GetString(7),
                        SlaDeadline = reader.IsDBNull(8) ? null : reader.GetDateTime(8),
                        Source = source,
                        EntityName = reader.IsDBNull(10) ? null : reader.GetString(10),
                        ReportingEntityName = reader.IsDBNull(11) ? null : reader.GetString(11),
                        TargetEntityName = reader.IsDBNull(12) ? null : reader.GetString(12),
                        ReferenceEntityName = reader.IsDBNull(13) ? null : reader.GetString(13),
                        ReportedBy = reader.IsDBNull(14) ? null : reader.GetString(14)
                    });
                }
                
                _logger.LogInformation("REGULATORY_GATEWAY: Retrieved {Count} restrictions from {Source} database", 
                    restrictions.Count, source);
            }
            else
            {
                _logger.LogWarning("REGULATORY_GATEWAY: No database connection configured for {Source}, returning empty", source);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "REGULATORY_GATEWAY: Error querying {Source} restrictions", source);
        }
        
        return restrictions;
    }
}
