using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Sentinel.Core.Models;
using System.Security.Cryptography;

namespace Sentinel.Core.Services.Integration;

public interface IBankingIntegrationService
{
    Task<BankTransferResult> ExecuteQuantumBarclaysTransferAsync(QuantumBankingRequest request);
    Task<BankTransferResult> ExecuteInvestecTransferAsync(BankingRequest request);
    Task<BankTransferResult> ExecuteStandardBankTransferAsync(BankingRequest request);
    Task<BankTransferResult> ExecuteFNBTransferAsync(BankingRequest request);
    Task<BankTransferResult> ExecuteNedbankTransferAsync(BankingRequest request);
    Task<SWIFTTransferResult> ExecuteSWIFTTransferAsync(SWIFTRequest request);
    Task<SEPATransferResult> ExecuteSEPATransferAsync(SEPARequest request);
    Task<BalanceCheckResult> CheckBankBalanceAsync(string accountNumber, string bankCode);
}

public class BankingIntegrationService : IBankingIntegrationService
{
    private readonly IQuantumBarclaysService _quantumBarclays;
    private readonly HttpClient _httpClient;
    private readonly ILogger<BankingIntegrationService> _logger;
    private readonly IConfiguration _configuration;

    public BankingIntegrationService(
        IQuantumBarclaysService quantumBarclays,
        HttpClient httpClient,
        ILogger<BankingIntegrationService> logger,
        IConfiguration configuration)
    {
        _quantumBarclays = quantumBarclays;
        _httpClient = httpClient;
        _logger = logger;
        _configuration = configuration;
    }

    // FAIL-CLOSED: none of the per-bank transfer paths below has a live
    // connector wired in Sentinel.Core. They previously minted a GUID transfer
    // reference and returned Success=true with no bank acknowledgement, which is
    // fabricated payment evidence. They now refuse and issue no reference.
    public Task<BankTransferResult> ExecuteQuantumBarclaysTransferAsync(QuantumBankingRequest request)
        => Task.FromResult(Refuse("Barclays Quantum", request));

    public Task<BankTransferResult> ExecuteInvestecTransferAsync(BankingRequest request)
        => Task.FromResult(Refuse("Investec", request));

    public Task<BankTransferResult> ExecuteStandardBankTransferAsync(BankingRequest request)
        => Task.FromResult(Refuse("Standard Bank", request));

    public Task<BankTransferResult> ExecuteFNBTransferAsync(BankingRequest request)
        => Task.FromResult(Refuse("FNB", request));

    public Task<BankTransferResult> ExecuteNedbankTransferAsync(BankingRequest request)
        => Task.FromResult(Refuse("Nedbank", request));

    private BankTransferResult Refuse(string bank, BankingRequest request)
    {
        var reason = $"{bank} transfer refused: no live {bank} connector is wired in Sentinel.Core; " +
                     "no transfer reference is issued without a bank acknowledgement.";
        _logger.LogError("FAIL-CLOSED {Bank} transfer {Amount} {Currency}: {Reason}",
            bank, request.Amount, request.Currency, reason);
        return new BankTransferResult
        {
            Success = false,
            Bank = bank,
            Amount = request.Amount,
            Currency = request.Currency,
            ProcessedTimestamp = DateTime.UtcNow,
            Reason = reason
        };
    }

    public async Task<SWIFTTransferResult> ExecuteSWIFTTransferAsync(SWIFTRequest request)
    {
        _logger.LogInformation("Executing SWIFT transfer: {SWIFT}", request.SWIFTCode);
        
        var swiftGatewayUrl = _configuration["SWIFT:AllianceGateway:Url"]
            ?? Environment.GetEnvironmentVariable("SWIFT_GATEWAY_URL")
            ?? throw new InvalidOperationException("SWIFT_GATEWAY_URL not configured for production SWIFT transfers");
        var swiftApiKey = _configuration["SWIFT:AllianceGateway:ApiKey"]
            ?? Environment.GetEnvironmentVariable("SWIFT_API_KEY")
            ?? throw new InvalidOperationException("SWIFT_API_KEY not configured for production SWIFT transfers");

        var uetr = Guid.NewGuid().ToString();
        var mt103Payload = new
        {
            MessageType = "MT103",
            UETR = uetr,
            SenderBIC = request.SWIFTCode,
            ReceiverBIC = request.BeneficiaryBank,
            Amount = request.Amount,
            Currency = request.Currency,
            ValueDate = DateTime.UtcNow.ToString("yyyyMMdd"),
            OrderingCustomer = request.OrderingCustomer,
            BeneficiaryCustomer = request.BeneficiaryCustomer
        };

        _httpClient.DefaultRequestHeaders.Clear();
        _httpClient.DefaultRequestHeaders.Add("X-API-Key", swiftApiKey);
        var response = await _httpClient.PostAsJsonAsync($"{swiftGatewayUrl}/v1/fin/messages", mt103Payload);
        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<System.Text.Json.JsonElement>();
        var mt103Reference = result.GetProperty("messageReference").GetString()
            ?? throw new InvalidOperationException("SWIFT gateway returned null MT103 reference");

        _logger.LogInformation("SWIFT MT103 sent via Alliance gateway: {Reference}, UETR: {UETR}", mt103Reference, uetr);

        return new SWIFTTransferResult
        {
            Success = true,
            MT103Reference = mt103Reference,
            SWIFTCode = request.SWIFTCode,
            Amount = request.Amount,
            Currency = request.Currency,
            ProcessedTimestamp = DateTime.UtcNow,
            EstimatedSettlement = DateTime.UtcNow.AddHours(24)
        };
    }

    // FAIL-CLOSED: no SEPA/SCT Inst connector is wired; never mint a reference.
    public Task<SEPATransferResult> ExecuteSEPATransferAsync(SEPARequest request)
    {
        _logger.LogError("FAIL-CLOSED SEPA transfer {Amount} EUR: no SEPA connector is wired in Sentinel.Core", request.Amount);
        return Task.FromResult(new SEPATransferResult
        {
            Success = false,
            IBAN = request.DestinationIBAN,
            Amount = request.Amount,
            ProcessedTimestamp = DateTime.UtcNow
        });
    }

    public async Task<BalanceCheckResult> CheckBankBalanceAsync(string accountNumber, string bankCode)
    {
        _logger.LogInformation("Checking balance for account {Account} at {Bank}", 
            accountNumber, bankCode);
        
        var bankingApiUrl = _configuration[$"Banking:{bankCode}:ApiUrl"]
            ?? Environment.GetEnvironmentVariable($"{bankCode.ToUpper()}_API_URL")
            ?? throw new InvalidOperationException($"{bankCode}_API_URL not configured for production balance checks");
        var bankingApiKey = _configuration[$"Banking:{bankCode}:ApiKey"]
            ?? Environment.GetEnvironmentVariable($"{bankCode.ToUpper()}_API_KEY")
            ?? throw new InvalidOperationException($"{bankCode}_API_KEY not configured for production balance checks");

        _httpClient.DefaultRequestHeaders.Clear();
        _httpClient.DefaultRequestHeaders.Add("X-API-Key", bankingApiKey);
        var response = await _httpClient.GetAsync($"{bankingApiUrl}/accounts/{accountNumber}/balance");
        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<System.Text.Json.JsonElement>();
        return new BalanceCheckResult
        {
            Success = true,
            AccountNumber = accountNumber,
            BankCode = bankCode,
            AvailableBalance = result.GetProperty("availableBalance").GetDecimal(),
            Currency = result.GetProperty("currency").GetString()
                ?? throw new InvalidOperationException("Bank balance response carried no currency"),
            CheckedTimestamp = DateTime.UtcNow
        };
    }

}
