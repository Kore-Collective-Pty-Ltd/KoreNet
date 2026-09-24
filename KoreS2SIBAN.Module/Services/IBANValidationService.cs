using Common.Fabric.Compliance;
using Common.Fabric.Logging;
using KoreS2SIBAN.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text;

namespace KoreS2SIBAN.Module.Services;

public interface IIBANValidationService
{
    Task<IBANValidationResult> ValidateIBANTransferAsync(IBANTransferRequest request);
    Task<bool> ValidateIbanAsync(string iban);
    Task<bool> MatchBicAsync(string iban, string bic);
    Task<bool> CheckCorrespondentRoutingAsync(string bic);
    Task<bool> PerformSanctionsScreeningAsync(string beneficiaryName, string iban);
}

public class IBANValidationService : IIBANValidationService
{
    private readonly ILogger<IBANValidationService> _logger;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IOfacScreeningService _ofacScreening;
    private readonly IWatchlistService _watchlistService;

    private static readonly Dictionary<char, string> AlphaMap = new()
    {
        {'A', "10"}, {'B', "11"}, {'C', "12"}, {'D', "13"}, {'E', "14"},
        {'F', "15"}, {'G', "16"}, {'H', "17"}, {'I', "18"}, {'J', "19"},
        {'K', "20"}, {'L', "21"}, {'M', "22"}, {'N', "23"}, {'O', "24"},
        {'P', "25"}, {'Q', "26"}, {'R', "27"}, {'S', "28"}, {'T', "29"},
        {'U', "30"}, {'V', "31"}, {'W', "32"}, {'X', "33"}, {'Y', "34"},
        {'Z', "35"}
    };

    public IBANValidationService(
        ILogger<IBANValidationService> logger,
        IStructuredLogger structuredLogger,
        IOfacScreeningService ofacScreening,
        IWatchlistService watchlistService)
    {
        _logger = logger;
        _structuredLogger = structuredLogger;
        _ofacScreening = ofacScreening;
        _watchlistService = watchlistService;
    }

    public async Task<IBANValidationResult> ValidateIBANTransferAsync(IBANTransferRequest request)
    {
        var result = new IBANValidationResult
        {
            IsValid = true,
            ValidationErrors = new List<string>()
        };

        try
        {
            await _structuredLogger.LogInformationAsync("IBANValidation.Start", new
            {
                SenderIban = request.SenderIban,
                BeneficiaryIban = request.BeneficiaryIban,
                Amount = request.Amount,
                Currency = request.Currency
            });

            if (!await ValidateIbanAsync(request.SenderIban))
            {
                result.IsValid = false;
                result.ValidationErrors.Add("Invalid sender IBAN");
            }

            if (!await ValidateIbanAsync(request.BeneficiaryIban))
            {
                result.IsValid = false;
                result.ValidationErrors.Add("Invalid beneficiary IBAN");
            }

            result.BicMatched = await MatchBicAsync(request.BeneficiaryIban, request.BeneficiaryBankBic);
            if (!result.BicMatched)
            {
                result.ValidationErrors.Add("BIC does not match IBAN country code");
            }

            result.CorrespondentRoutingValid = await CheckCorrespondentRoutingAsync(request.BeneficiaryBankBic);
            if (!result.CorrespondentRoutingValid)
            {
                result.ValidationErrors.Add("Correspondent routing validation failed");
            }

            result.SanctionsCleared = await PerformSanctionsScreeningAsync(request.BeneficiaryName, request.BeneficiaryIban);
            if (!result.SanctionsCleared)
            {
                result.IsValid = false;
                result.ValidationErrors.Add("Beneficiary failed sanctions screening");
            }

            await _structuredLogger.LogInformationAsync("IBANValidation.Completed", new
            {
                IsValid = result.IsValid,
                ErrorCount = result.ValidationErrors.Count
            });

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating IBAN transfer");
            result.IsValid = false;
            result.ValidationErrors.Add($"Validation error: {ex.Message}");
            return result;
        }
    }

    public async Task<bool> ValidateIbanAsync(string iban)
    {
        try
        {
            var cleanIban = iban.Replace(" ", "").ToUpper();
            if (cleanIban.Length < 15 || cleanIban.Length > 34) return false;

            var rearranged = cleanIban.Substring(4) + cleanIban.Substring(0, 4);
            var numeric = new StringBuilder();

            foreach (var ch in rearranged)
            {
                if (char.IsDigit(ch))
                    numeric.Append(ch);
                else if (AlphaMap.ContainsKey(ch))
                    numeric.Append(AlphaMap[ch]);
                else
                    return false;
            }

            var numericString = numeric.ToString();
            var remainder = 0;

            for (var i = 0; i < numericString.Length; i += 7)
            {
                var chunk = remainder.ToString() + numericString.Substring(i, Math.Min(7, numericString.Length - i));
                remainder = int.Parse(chunk) % 97;
            }

            return await Task.FromResult(remainder == 1);
        }
        catch
        {
            return false;
        }
    }

    public async Task<bool> MatchBicAsync(string iban, string bic)
    {
        try
        {
            var cleanIban = iban.Replace(" ", "").ToUpper();
            var ibanCountryCode = cleanIban.Substring(0, 2);
            
            var cleanBic = bic.Replace(" ", "").ToUpper();
            var bicCountryCode = cleanBic.Length >= 6 ? cleanBic.Substring(4, 2) : "";

            var matched = ibanCountryCode == bicCountryCode;

            await _structuredLogger.LogInformationAsync("IBANValidation.BicMatch", new
            {
                IbanCountry = ibanCountryCode,
                BicCountry = bicCountryCode,
                Matched = matched
            });

            return matched;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error matching BIC to IBAN");
            return false;
        }
    }

    public async Task<bool> CheckCorrespondentRoutingAsync(string bic)
    {
        try
        {
            var cleanBic = bic.Replace(" ", "").ToUpper();
            
            var isValid = cleanBic.Length == 8 || cleanBic.Length == 11;

            await _structuredLogger.LogInformationAsync("IBANValidation.CorrespondentRouting", new
            {
                Bic = cleanBic,
                IsValid = isValid
            });

            return await Task.FromResult(isValid);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error checking correspondent routing");
            return false;
        }
    }

    public async Task<bool> PerformSanctionsScreeningAsync(string beneficiaryName, string iban)
    {
        try
        {
            var ofacResult = await _ofacScreening.PerformExactMatchAsync(new EntityInfo 
            { 
                Name = beneficiaryName,
                Type = "BENEFICIARY",
                Country = iban.Substring(0, 2)
            });
            var cleared = !ofacResult.IsMatch;

            await _structuredLogger.LogInformationAsync("IBANValidation.SanctionsScreening", new
            {
                BeneficiaryName = beneficiaryName,
                OfacCleared = !ofacResult.IsMatch,
                OverallCleared = cleared
            });

            return cleared;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error performing sanctions screening");
            return false;
        }
    }
}
