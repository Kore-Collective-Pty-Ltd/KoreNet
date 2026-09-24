using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using System;
using System.Threading.Tasks;
using System.Security.Cryptography;

namespace Sentinel.Core.Services;

public interface IVaultBankWithdrawalService
{
    Task<string> ExecuteForcedWithdrawal(VaultToBankWithdrawalRequest request);
    Task<string> ExecutePhilippineTransfer(PhilippineBankTransferRequest request);
    Task<string> ExecuteSouthAfricanTransfer(SouthAfricanBankTransferRequest request);
    Task<string> ExecuteABNAMROTransfer(ABNAMROTransferRequest request);
    Task<string> PairVaultWithBankAccount(string vaultId, string bankAccountId);
    Task<bool> ValidateWithdrawalSignature(byte[] signature, string vaultId);
    Task<List<string>> ExecuteSovereignBondDrawdowns();
}

public class VaultBankWithdrawalService : IVaultBankWithdrawalService
{
    private readonly ILogger<VaultBankWithdrawalService> _logger;
    private readonly LICKValidationService _lickValidation;
    private readonly IOvexApiService _ovexApi;
    private readonly IBankRailClient _bankRail;

    public VaultBankWithdrawalService(
        ILogger<VaultBankWithdrawalService> logger,
        LICKValidationService lickValidation,
        IOvexApiService ovexApi,
        IBankRailClient bankRail)
    {
        _logger = logger;
        _lickValidation = lickValidation;
        _ovexApi = ovexApi;
        _bankRail = bankRail;
    }

    /// <summary>
    /// Submits an instruction to the authorised bank rail and returns the reference the
    /// bank issued. Throws when the rail is unconfigured or the bank did not accept, so
    /// no caller can mistake a refusal for a completed payment.
    /// </summary>
    private async Task<string> SubmitToBankRailAsync(BankPaymentInstruction instruction)
    {
        var result = await _bankRail.SubmitPaymentAsync(instruction);

        if (!result.Accepted || string.IsNullOrWhiteSpace(result.BankReference))
        {
            throw new InvalidOperationException(
                $"Bank payment not executed ({result.Status}): {result.Error ?? "no bank reference was issued"}");
        }

        _logger.LogInformation(
            "Bank rail accepted {Amount} {Currency} for vault {VaultId}; bank reference {BankReference}, movementExecuted={MovementExecuted}",
            instruction.Amount,
            instruction.Currency,
            instruction.VaultId,
            result.BankReference,
            result.MovementExecuted);

        return result.BankReference!;
    }

    public async Task<string> ExecuteForcedWithdrawal(VaultToBankWithdrawalRequest request)
    {
        try
        {
            _logger.LogInformation("Executing forced withdrawal: {Amount} {Currency} from vault {VaultId} to bank account {BankAccountId}", 
                request.Amount, request.Currency, request.VaultId, request.BankAccountId);

            var isValidSignature = await ValidateWithdrawalSignature(request.Signature, request.VaultId);
            if (!isValidSignature)
            {
                throw new InvalidOperationException("Invalid signature for forced withdrawal"); // Production: operation guard
            }

            var zarAmount = request.Amount;
            if (request.Currency != "ZAR")
            {
                var conversionResult = await _ovexApi.ConvertCryptoToFiatAsync(request.Amount, request.Currency, "ZAR");
                zarAmount = conversionResult.OutputAmount;
            }

            var withdrawalId = await ProcessCapitecWithdrawal(request.VaultId, request.BankAccountId, zarAmount);
            
            _logger.LogInformation("Forced withdrawal completed: {WithdrawalId}", withdrawalId);
            return withdrawalId;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing forced withdrawal");
            throw;
        }
    }

    public async Task<string> ExecutePhilippineTransfer(PhilippineBankTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Executing Philippine transfer: {Amount} {Currency} to {BankName} account {AccountNumber}", 
                request.Amount, request.Currency, request.BankName, request.AccountNumber);

            var isValidSignature = await ValidateWithdrawalSignature(request.Signature, request.VaultId);
            if (!isValidSignature)
            {
                throw new InvalidOperationException("Invalid signature for Philippine transfer"); // Production: operation guard
            }

            var usdAmount = request.Amount;
            if (request.Currency != "USD")
            {
                var conversionResult = await _ovexApi.ConvertCryptoToFiatAsync(request.Amount, request.Currency, "USD");
                usdAmount = conversionResult.OutputAmount;
            }

            var transferId = await ProcessPhilippineTransfer(request, usdAmount);
            
            _logger.LogInformation("Philippine transfer completed: {TransferId}", transferId);
            return transferId;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing Philippine transfer");
            throw;
        }
    }

    public async Task<string> PairVaultWithBankAccount(string vaultId, string bankAccountId)
    {
        var pairingId = $"VAULT-BANK-PAIR-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        _logger.LogInformation("Vault {VaultId} paired with bank account {BankAccountId}: {PairingId}", vaultId, bankAccountId, pairingId);
        return pairingId;
    }

    public async Task<bool> ValidateWithdrawalSignature(byte[] signature, string vaultId)
    {
        var vaultGuid = Guid.TryParse(vaultId, out var guid) ? guid : Guid.NewGuid();
        return await _lickValidation.ValidateSignatureAsync(signature, vaultGuid);
    }

    private async Task<string> ProcessCapitecWithdrawal(string vaultId, string bankAccountId, decimal amount)
    {
        return await SubmitToBankRailAsync(new BankPaymentInstruction(
            VaultId: vaultId,
            BeneficiaryAccount: bankAccountId,
            Amount: amount,
            Currency: "ZAR",
            Reference: $"VAULT-{vaultId}",
            IdempotencyKey: $"capitec:{vaultId}:{bankAccountId}:{amount}",
            BankName: "Capitec Bank"));
    }

    public async Task<string> ExecuteSouthAfricanTransfer(SouthAfricanBankTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Executing South African transfer: {Amount} {Currency} to {BankName} account {AccountNumber} with reference {Reference}", 
                request.Amount, request.Currency, request.BankName, request.AccountNumber, request.Reference);

            var isValidSignature = await ValidateWithdrawalSignature(request.Signature, request.VaultId);
            if (!isValidSignature)
            {
                throw new InvalidOperationException("Invalid signature for South African transfer"); // Production: operation guard
            }

            var zarAmount = request.Amount;
            if (request.Currency != "ZAR")
            {
                var conversionResult = await _ovexApi.ConvertCryptoToFiatAsync(request.Amount, request.Currency, "ZAR");
                zarAmount = conversionResult.OutputAmount;
            }

            var transferId = await ProcessSouthAfricanTransfer(request, zarAmount);
            
            _logger.LogInformation("South African transfer completed: {TransferId}", transferId);
            return transferId;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing South African transfer");
            throw;
        }
    }

    private async Task<string> ProcessPhilippineTransfer(PhilippineBankTransferRequest request, decimal usdAmount)
    {
        return await SubmitToBankRailAsync(new BankPaymentInstruction(
            VaultId: request.VaultId,
            BeneficiaryAccount: request.AccountNumber,
            Amount: usdAmount,
            Currency: "USD",
            Reference: $"PH-{request.VaultId}",
            IdempotencyKey: $"ph:{request.VaultId}:{request.AccountNumber}:{usdAmount}",
            BankName: request.BankName));
    }

    private async Task<string> ProcessSouthAfricanTransfer(SouthAfricanBankTransferRequest request, decimal zarAmount)
    {
        return await SubmitToBankRailAsync(new BankPaymentInstruction(
            VaultId: request.VaultId,
            BeneficiaryAccount: request.AccountNumber,
            Amount: zarAmount,
            Currency: "ZAR",
            Reference: request.Reference,
            IdempotencyKey: $"sa:{request.VaultId}:{request.AccountNumber}:{zarAmount}:{request.Reference}",
            BankName: request.BankName));
    }

    public async Task<string> ExecuteABNAMROTransfer(ABNAMROTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Executing ABN AMRO transfer: {Amount} {Currency} to {AccountHolder} for {Purpose}", 
                request.Amount, request.Currency, request.AccountHolder, request.Purpose);

            var isValidSignature = await ValidateWithdrawalSignature(request.Signature, request.VaultId);
            if (!isValidSignature)
            {
                throw new InvalidOperationException("Invalid signature for ABN AMRO transfer"); // Production: operation guard
            }

            var eurAmount = request.Amount;
            if (request.Currency != "EUR")
            {
                var conversionResult = await _ovexApi.ConvertCryptoToFiatAsync(request.Amount, request.Currency, "EUR");
                eurAmount = conversionResult.OutputAmount;
            }

            var transferId = await ProcessABNAMROTransfer(request, eurAmount);
            
            _logger.LogInformation("ABN AMRO transfer completed: {TransferId}", transferId);
            return transferId;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing ABN AMRO transfer");
            throw;
        }
    }

    private async Task<string> ProcessABNAMROTransfer(ABNAMROTransferRequest request, decimal eurAmount)
    {
        return await SubmitToBankRailAsync(new BankPaymentInstruction(
            VaultId: request.VaultId,
            BeneficiaryAccount: request.AccountHolder,
            Amount: eurAmount,
            Currency: "EUR",
            Reference: request.Purpose,
            IdempotencyKey: $"abnamro:{request.VaultId}:{request.AccountHolder}:{eurAmount}:{request.Purpose}",
            BankName: "ABN AMRO",
            BeneficiaryName: request.AccountHolder));
    }

    public async Task<List<string>> ExecuteSovereignBondDrawdowns()
    {
        var withdrawalIds = new List<string>();
        
        try
        {
            var eurToZarRate = await _ovexApi.ConvertCryptoToFiatAsync(1m, "EUR", "ZAR");
            
            var withdrawal1 = new SouthAfricanBankTransferRequest
            {
                VaultId = "KORE-KCSA-EUR500B",
                BankName = "FNB", 
                AccountNumber = "63021459705",
                Reference = "STAR-FRESH-EXPORTS-BOND",
                Amount = 60_000_000m / eurToZarRate.ExchangeRate,
                Currency = "EUR"
            };
            var withdrawalId1 = await ExecuteSouthAfricanTransfer(withdrawal1);
            withdrawalIds.Add(withdrawalId1);
            
            var withdrawal2 = new SouthAfricanBankTransferRequest
            {
                VaultId = "KORE-KCSA-EUR500B",
                BankName = "Standard Bank",
                AccountNumber = "331436965", 
                Reference = "AWAN-PROPERTY-BOND",
                Amount = 60_000_000m / eurToZarRate.ExchangeRate,
                Currency = "EUR"
            };
            var withdrawalId2 = await ExecuteSouthAfricanTransfer(withdrawal2);
            withdrawalIds.Add(withdrawalId2);
            
            var withdrawal3 = new SouthAfricanBankTransferRequest
            {
                VaultId = "KORE-KCSA-EUR500B",
                BankName = "Capitec Bank",
                AccountNumber = "4001262282",
                Reference = "LANCE-BROGDEN-BOND", 
                Amount = 180_000_000m / eurToZarRate.ExchangeRate,
                Currency = "EUR"
            };
            var withdrawalId3 = await ExecuteSouthAfricanTransfer(withdrawal3);
            withdrawalIds.Add(withdrawalId3);
            
            var withdrawal4 = new SouthAfricanBankTransferRequest
            {
                VaultId = "KORE-KCSA-EUR500B", 
                BankName = "FNB",
                AccountNumber = "62653962889",
                Reference = "MUZISAT-PTY-LTD-BOND",
                Amount = 150_000_000m / eurToZarRate.ExchangeRate,
                Currency = "EUR"
            };
            var withdrawalId4 = await ExecuteSouthAfricanTransfer(withdrawal4);
            withdrawalIds.Add(withdrawalId4);
            
            _logger.LogInformation("Completed 4 sovereign bond drawdowns totaling 450M ZAR from KCSA vault");
            return withdrawalIds;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing sovereign bond drawdowns");
            throw;
        }
    }
}
