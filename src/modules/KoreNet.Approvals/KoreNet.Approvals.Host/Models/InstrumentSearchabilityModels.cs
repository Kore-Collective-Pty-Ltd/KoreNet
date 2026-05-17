namespace KoreNet.Approvals.Host.Models;

public sealed class InstrumentSearchabilityResponse
{
    public string GeneratedAt { get; init; } = DateTimeOffset.UtcNow.ToString("O");
    public string Query { get; init; } = string.Empty;
    public bool LiveVerificationAttempted { get; init; }
    public InstrumentSearchabilitySummary Summary { get; init; } = new();
    public SearchabilityProviderModes ProviderModes { get; init; } = new();
    public IReadOnlyList<InstrumentSearchabilityRecordDto> Records { get; init; } = Array.Empty<InstrumentSearchabilityRecordDto>();
}

public sealed class InstrumentSearchabilitySummary
{
    public int TotalRecords { get; init; }
    public int SearchableIsinCount { get; init; }
    public int CusipCount { get; init; }
    public int CinsCount { get; init; }
    public int BloombergCount { get; init; }
    public int EuroclearCount { get; init; }
    public int ClearstreamCount { get; init; }
    public int BinanceCount { get; init; }
    public int OkxCount { get; init; }
    public int ExchangeTaggedCount { get; init; }
    public int UnresolvedCount { get; init; }
}

public sealed class SearchabilityProviderModes
{
    public string Isin { get; init; } = "proof-index";
    public string Cusip { get; init; } = "registry-merge";
    public string Cins { get; init; } = "registry-merge";
    public string Bloomberg { get; init; } = "proof-only";
    public string Euroclear { get; init; } = "proof-only";
    public string Clearstream { get; init; } = "proof-only";
    public string Binance { get; init; } = "registry-merge";
    public string Okx { get; init; } = "registry-merge";
    public string Exchange { get; init; } = "registry-merge";
}

public sealed class InstrumentSearchabilityRecordDto
{
    public string Isin { get; init; } = string.Empty;
    public bool IsinImmutable { get; init; } = true;
    public string IsinMutabilityNote { get; init; } = string.Empty;
    public bool IsinFormatValid { get; init; } = true;
    public string? IsinFormatError { get; init; }
    public string Cusip { get; init; } = string.Empty;
    public bool CusipFormatValid { get; init; } = true;
    public string? CusipFormatError { get; init; }
    public string Cins { get; init; } = string.Empty;
    public bool CinsFormatValid { get; init; } = true;
    public string? CinsFormatError { get; init; }
    public string InstrumentType { get; init; } = string.Empty;
    public string Issuer { get; init; } = string.Empty;
    public string Holder { get; init; } = string.Empty;
    public string DepositReference { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty;
    public string PrimaryExchange { get; init; } = string.Empty;
    public bool IsExchangeTagged { get; init; }
    public IReadOnlyList<string> ExchangeFlags { get; init; } = Array.Empty<string>();
    public bool EscalationRequired { get; init; }
    public IReadOnlyList<string> MissingIdentifiers { get; init; } = Array.Empty<string>();
    public SearchabilityProviderStatuses ProviderStatuses { get; init; } = new();
}

public sealed class SearchabilityProviderStatuses
{
    public SearchabilityProviderResult Isin { get; init; } = new();
    public SearchabilityProviderResult Cusip { get; init; } = new();
    public SearchabilityProviderResult Cins { get; init; } = new();
    public SearchabilityProviderResult Bloomberg { get; init; } = new();
    public SearchabilityProviderResult Euroclear { get; init; } = new();
    public SearchabilityProviderResult Clearstream { get; init; } = new();
    public SearchabilityProviderResult Binance { get; init; } = new();
    public SearchabilityProviderResult Okx { get; init; } = new();
}

public sealed class SearchabilityProviderResult
{
    public string Provider { get; init; } = string.Empty;
    public string? SearchKey { get; init; }
    public bool IsSearchable { get; init; }
    public string Source { get; init; } = "proof";
    public string Note { get; init; } = string.Empty;
    public string? CheckedAt { get; init; }
    public int? StatusCode { get; init; }
}