using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using KoreNet.API.Models;
using Common.Fabric.Services;
using Common.Fabric.Compliance;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IIbanParcelService
    {
        Task<IbanValidationResponse> ValidateIbanAsync(string iban);
        Task<BicValidationResponse> ValidateBicAsync(string bic);
        Task<IbanTransferResponse> PrepareIbanParcelAsync(IbanTransferRequest request);
        Task<string> GenerateMt103MessageAsync(IbanTransferRequest request, string transferId, string uetr);
        Task<string> GeneratePain001MessageAsync(IbanTransferRequest request, string messageId);
        Task<bool> ValidateSepaEligibilityAsync(string iban, string bic, string currency);
        Task<string> DetermineSettlementRailAsync(string iban, string bic, string currency, bool urgent);
    }

    public class IbanParcelService : IIbanParcelService
    {
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<IbanParcelService> _logger;
        private readonly IRegulatoryComplianceService _complianceService;

        private static readonly Dictionary<string, string> IbanCountries = new()
        {
            { "AD", "Andorra" }, { "AE", "United Arab Emirates" }, { "AL", "Albania" },
            { "AT", "Austria" }, { "AZ", "Azerbaijan" }, { "BA", "Bosnia and Herzegovina" },
            { "BE", "Belgium" }, { "BG", "Bulgaria" }, { "BH", "Bahrain" },
            { "BR", "Brazil" }, { "BY", "Belarus" }, { "CH", "Switzerland" },
            { "CR", "Costa Rica" }, { "CY", "Cyprus" }, { "CZ", "Czech Republic" },
            { "DE", "Germany" }, { "DK", "Denmark" }, { "DO", "Dominican Republic" },
            { "EE", "Estonia" }, { "EG", "Egypt" }, { "ES", "Spain" },
            { "FI", "Finland" }, { "FO", "Faroe Islands" }, { "FR", "France" },
            { "GB", "United Kingdom" }, { "GE", "Georgia" }, { "GI", "Gibraltar" },
            { "GL", "Greenland" }, { "GR", "Greece" }, { "GT", "Guatemala" },
            { "HR", "Croatia" }, { "HU", "Hungary" }, { "IE", "Ireland" },
            { "IL", "Israel" }, { "IQ", "Iraq" }, { "IS", "Iceland" },
            { "IT", "Italy" }, { "JO", "Jordan" }, { "KW", "Kuwait" },
            { "KZ", "Kazakhstan" }, { "LB", "Lebanon" }, { "LC", "Saint Lucia" },
            { "LI", "Liechtenstein" }, { "LT", "Lithuania" }, { "LU", "Luxembourg" },
            { "LV", "Latvia" }, { "MC", "Monaco" }, { "MD", "Moldova" },
            { "ME", "Montenegro" }, { "MK", "North Macedonia" }, { "MR", "Mauritania" },
            { "MT", "Malta" }, { "MU", "Mauritius" }, { "NL", "Netherlands" },
            { "NO", "Norway" }, { "PK", "Pakistan" }, { "PL", "Poland" },
            { "PS", "Palestine" }, { "PT", "Portugal" }, { "QA", "Qatar" },
            { "RO", "Romania" }, { "RS", "Serbia" }, { "SA", "Saudi Arabia" },
            { "SE", "Sweden" }, { "SI", "Slovenia" }, { "SK", "Slovakia" },
            { "SM", "San Marino" }, { "TN", "Tunisia" }, { "TR", "Turkey" },
            { "UA", "Ukraine" }, { "VA", "Vatican City" }, { "VG", "British Virgin Islands" },
            { "XK", "Kosovo" }
        };

        private static readonly HashSet<string> SepaCountries = new()
        {
            "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR",
            "DE", "GR", "HU", "IS", "IE", "IT", "LV", "LI", "LT", "LU",
            "MT", "MC", "NL", "NO", "PL", "PT", "RO", "SM", "SK", "SI",
            "ES", "SE", "CH", "GB"
        };

        public IbanParcelService(
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<IbanParcelService> logger,
            IRegulatoryComplianceService complianceService)
        {
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
            _complianceService = complianceService;
        }

        public async Task<IbanValidationResponse> ValidateIbanAsync(string iban)
        {
            try
            {
                iban = iban.Replace(" ", "").ToUpperInvariant();

                if (!Regex.IsMatch(iban, @"^[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}$"))
                {
                    return new IbanValidationResponse
                    {
                        IsValid = false,
                        Error = "Invalid IBAN format"
                    };
                }

                var countryCode = iban.Substring(0, 2);
                var checkDigits = iban.Substring(2, 2);
                var bban = iban.Substring(4);

                if (!IbanCountries.ContainsKey(countryCode))
                {
                    return new IbanValidationResponse
                    {
                        IsValid = false,
                        Error = $"Unsupported country code: {countryCode}"
                    };
                }

                var rearranged = bban + countryCode + checkDigits;
                var numericString = new StringBuilder();

                foreach (var c in rearranged)
                {
                    if (char.IsDigit(c))
                    {
                        numericString.Append(c);
                    }
                    else if (char.IsLetter(c))
                    {
                        numericString.Append((int)c - 55);
                    }
                }

                var mod97 = Mod97(numericString.ToString());
                var isValid = mod97 == 1;

                await _auditTrail.LogAsync("IbanValidation", new
                {
                    iban = MaskIban(iban),
                    countryCode,
                    isValid,
                    timestamp = DateTime.UtcNow
                });

                return new IbanValidationResponse
                {
                    IsValid = isValid,
                    CountryCode = countryCode,
                    CheckDigits = checkDigits,
                    Bban = bban,
                    Country = IbanCountries[countryCode],
                    SupportsSepa = SepaCountries.Contains(countryCode),
                    SupportsInstantPayments = SepaCountries.Contains(countryCode) && countryCode != "CH",
                    Error = isValid ? null : "IBAN checksum validation failed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "IBAN validation failed");
                return new IbanValidationResponse
                {
                    IsValid = false,
                    Error = $"Validation error: {ex.Message}"
                };
            }
        }

        public async Task<BicValidationResponse> ValidateBicAsync(string bic)
        {
            try
            {
                bic = bic.Replace(" ", "").ToUpperInvariant();

                if (!Regex.IsMatch(bic, @"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$"))
                {
                    return new BicValidationResponse
                    {
                        IsValid = false,
                        Error = "Invalid BIC/SWIFT format"
                    };
                }

                var bankCode = bic.Substring(0, 4);
                var countryCode = bic.Substring(4, 2);
                var locationCode = bic.Substring(6, 2);
                var branchCode = bic.Length == 11 ? bic.Substring(8, 3) : "XXX";

                if (!IbanCountries.ContainsKey(countryCode))
                {
                    return new BicValidationResponse
                    {
                        IsValid = false,
                        Error = $"Unsupported country code: {countryCode}"
                    };
                }

                await _auditTrail.LogAsync("BicValidation", new
                {
                    bic,
                    countryCode,
                    timestamp = DateTime.UtcNow
                });

                return new BicValidationResponse
                {
                    IsValid = true,
                    BankCode = bankCode,
                    CountryCode = countryCode,
                    LocationCode = locationCode,
                    BranchCode = branchCode,
                    Country = IbanCountries[countryCode],
                    SupportsSwift = true,
                    SupportsSepa = SepaCountries.Contains(countryCode)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BIC validation failed");
                return new BicValidationResponse
                {
                    IsValid = false,
                    Error = $"Validation error: {ex.Message}"
                };
            }
        }

        public async Task<IbanTransferResponse> PrepareIbanParcelAsync(IbanTransferRequest request)
        {
            try
            {
                var ibanValidation = await ValidateIbanAsync(request.BeneficiaryIban);
                if (!ibanValidation.IsValid)
                {
                    return new IbanTransferResponse
                    {
                        Success = false,
                        Error = $"Invalid IBAN: {ibanValidation.Error}"
                    };
                }

                var bicValidation = await ValidateBicAsync(request.BeneficiaryBic);
                if (!bicValidation.IsValid)
                {
                    return new IbanTransferResponse
                    {
                        Success = false,
                        Error = $"Invalid BIC: {bicValidation.Error}"
                    };
                }

                await Task.CompletedTask;

                var transferId = _koreIdService.GenerateTransactionKoreId();
                var uetr = GenerateUetr();
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var settlementRail = await DetermineSettlementRailAsync(
                    request.BeneficiaryIban,
                    request.BeneficiaryBic,
                    request.Currency,
                    request.UrgentPayment
                );

                var estimatedSettlement = CalculateEstimatedSettlement(settlementRail, request.UrgentPayment);

                string? mt103Reference = null;
                if (request.GenerateMt103)
                {
                    mt103Reference = await GenerateMt103MessageAsync(request, transferId, uetr);
                }

                string? pain001Reference = null;
                if (request.GeneratePain001)
                {
                    pain001Reference = await GeneratePain001MessageAsync(request, messageId);
                }

                await _auditTrail.LogAsync("IbanParcelPrepared", new
                {
                    transferId,
                    uetr,
                    messageId,
                    fromVaultId = request.FromVaultId,
                    beneficiaryIban = MaskIban(request.BeneficiaryIban),
                    beneficiaryBic = request.BeneficiaryBic,
                    amount = request.Amount,
                    currency = request.Currency,
                    settlementRail,
                    signers = request.Signers,
                    timestamp = DateTime.UtcNow
                });

                return new IbanTransferResponse
                {
                    Success = true,
                    TransferId = transferId,
                    Uetr = uetr,
                    MessageId = messageId,
                    InstructionId = instructionId,
                    EndToEndId = endToEndId,
                    Mt103Reference = mt103Reference,
                    Pain001Reference = pain001Reference,
                    Status = "PREPARED",
                    Message = "IBAN parcel prepared successfully for S2S transfer",
                    EstimatedSettlement = estimatedSettlement,
                    SettlementRail = settlementRail,
                    ComplianceChecks = new Dictionary<string, object>
                    {
                        { "IbanValid", ibanValidation.IsValid },
                        { "BicValid", bicValidation.IsValid },
                        { "ComplianceStatus", true },
                        { "SepaEligible", ibanValidation.SupportsSepa },
                        { "InstantPaymentSupported", ibanValidation.SupportsInstantPayments }
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to prepare IBAN parcel");
                return new IbanTransferResponse
                {
                    Success = false,
                    Error = $"Parcel preparation failed: {ex.Message}"
                };
            }
        }

        public async Task<string> GenerateMt103MessageAsync(IbanTransferRequest request, string transferId, string uetr)
        {
            var mt103 = new StringBuilder();
            mt103.AppendLine("{1:F01KORENETVAXXX0000000000}");
            mt103.AppendLine("{2:I103KORENETVXXXXN}");
            mt103.AppendLine("{3:{108:MT103}}");
            mt103.AppendLine("{4:");
            mt103.AppendLine($":20:{transferId}");
            mt103.AppendLine($":23B:CRED");
            mt103.AppendLine($":32A:{DateTime.UtcNow:yyMMdd}{request.Currency}{request.Amount:F2}".Replace(".", ","));
            mt103.AppendLine($":50K:/{request.FromVaultId}");
            mt103.AppendLine($"KoreNet Settlement Node");
            mt103.AppendLine($":59:/{request.BeneficiaryIban}");
            mt103.AppendLine($"{request.BeneficiaryName}");
            if (!string.IsNullOrWhiteSpace(request.BeneficiaryAddress))
            {
                mt103.AppendLine(request.BeneficiaryAddress);
            }
            mt103.AppendLine($":70:{request.Reference}");
            mt103.AppendLine($":71A:OUR");
            mt103.AppendLine($":72:/ACC/REQUEST ACKNOWLEDGMENT");
            mt103.AppendLine($"/UETR/{uetr}");
            mt103.AppendLine("-}");

            var mt103Message = mt103.ToString();

            await _auditTrail.LogAsync("Mt103Generated", new
            {
                transferId,
                uetr,
                messageType = "MT103",
                timestamp = DateTime.UtcNow
            });

            return mt103Message;
        }

        public async Task<string> GeneratePain001MessageAsync(IbanTransferRequest request, string messageId)
        {
            var pain001 = new StringBuilder();
            pain001.AppendLine("<?xml version=\"1.0\" encoding=\"UTF-8\"?>");
            pain001.AppendLine("<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pain.001.001.03\">");
            pain001.AppendLine("  <CstmrCdtTrfInitn>");
            pain001.AppendLine("    <GrpHdr>");
            pain001.AppendLine($"      <MsgId>{messageId}</MsgId>");
            pain001.AppendLine($"      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss}</CreDtTm>");
            pain001.AppendLine("      <NbOfTxs>1</NbOfTxs>");
            pain001.AppendLine($"      <CtrlSum>{request.Amount}</CtrlSum>");
            pain001.AppendLine("      <InitgPty>");
            pain001.AppendLine("        <Nm>KoreNet Settlement Node</Nm>");
            pain001.AppendLine("      </InitgPty>");
            pain001.AppendLine("    </GrpHdr>");
            pain001.AppendLine("    <PmtInf>");
            pain001.AppendLine($"      <PmtInfId>{messageId}-PMT</PmtInfId>");
            pain001.AppendLine("      <PmtMtd>TRF</PmtMtd>");
            pain001.AppendLine($"      <ReqdExctnDt>{DateTime.UtcNow:yyyy-MM-dd}</ReqdExctnDt>");
            pain001.AppendLine("      <Dbtr>");
            pain001.AppendLine("        <Nm>KoreNet Settlement Node</Nm>");
            pain001.AppendLine("      </Dbtr>");
            pain001.AppendLine("      <DbtrAcct>");
            pain001.AppendLine($"        <Id><Othr><Id>{request.FromVaultId}</Id></Othr></Id>");
            pain001.AppendLine("      </DbtrAcct>");
            pain001.AppendLine("      <DbtrAgt>");
            pain001.AppendLine("        <FinInstnId><BIC>KORENETVXXX</BIC></FinInstnId>");
            pain001.AppendLine("      </DbtrAgt>");
            pain001.AppendLine("      <CdtTrfTxInf>");
            pain001.AppendLine("        <PmtId>");
            pain001.AppendLine($"          <EndToEndId>{request.EndToEndId ?? messageId}</EndToEndId>");
            pain001.AppendLine("        </PmtId>");
            pain001.AppendLine("        <Amt>");
            pain001.AppendLine($"          <InstdAmt Ccy=\"{request.Currency}\">{request.Amount}</InstdAmt>");
            pain001.AppendLine("        </Amt>");
            pain001.AppendLine("        <CdtrAgt>");
            pain001.AppendLine($"          <FinInstnId><BIC>{request.BeneficiaryBic}</BIC></FinInstnId>");
            pain001.AppendLine("        </CdtrAgt>");
            pain001.AppendLine("        <Cdtr>");
            pain001.AppendLine($"          <Nm>{request.BeneficiaryName}</Nm>");
            pain001.AppendLine("        </Cdtr>");
            pain001.AppendLine("        <CdtrAcct>");
            pain001.AppendLine($"          <Id><IBAN>{request.BeneficiaryIban}</IBAN></Id>");
            pain001.AppendLine("        </CdtrAcct>");
            pain001.AppendLine("        <RmtInf>");
            pain001.AppendLine($"          <Ustrd>{request.Reference}</Ustrd>");
            pain001.AppendLine("        </RmtInf>");
            pain001.AppendLine("      </CdtTrfTxInf>");
            pain001.AppendLine("    </PmtInf>");
            pain001.AppendLine("  </CstmrCdtTrfInitn>");
            pain001.AppendLine("</Document>");

            var pain001Message = pain001.ToString();

            await _auditTrail.LogAsync("Pain001Generated", new
            {
                messageId,
                messageType = "pain.001.001.03",
                timestamp = DateTime.UtcNow
            });

            return pain001Message;
        }

        public async Task<bool> ValidateSepaEligibilityAsync(string iban, string bic, string currency)
        {
            var ibanValidation = await ValidateIbanAsync(iban);
            var bicValidation = await ValidateBicAsync(bic);

            return ibanValidation.SupportsSepa &&
                   bicValidation.SupportsSepa &&
                   currency == "EUR";
        }

        public async Task<string> DetermineSettlementRailAsync(string iban, string bic, string currency, bool urgent)
        {
            var isSepaEligible = await ValidateSepaEligibilityAsync(iban, bic, currency);

            if (isSepaEligible)
            {
                return urgent ? "SEPA_INSTANT" : "SEPA_CREDIT_TRANSFER";
            }

            if (currency == "EUR" || currency == "USD" || currency == "GBP")
            {
                return "SWIFT_MT103";
            }

            return "CORRESPONDENT_BANKING";
        }

        private static int Mod97(string numericString)
        {
            var remainder = 0;
            foreach (var digit in numericString)
            {
                remainder = (remainder * 10 + (digit - '0')) % 97;
            }
            return remainder;
        }

        private static string MaskIban(string iban)
        {
            if (iban.Length <= 8) return iban;
            return iban.Substring(0, 4) + new string('*', iban.Length - 8) + iban.Substring(iban.Length - 4);
        }

        private static string GenerateUetr()
        {
            return $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".ToLower();
        }

        private static DateTime CalculateEstimatedSettlement(string rail, bool urgent)
        {
            return rail switch
            {
                "SEPA_INSTANT" => DateTime.UtcNow.AddSeconds(10),
                "SEPA_CREDIT_TRANSFER" => DateTime.UtcNow.AddHours(urgent ? 2 : 24),
                "SWIFT_MT103" => DateTime.UtcNow.AddHours(urgent ? 4 : 48),
                "CORRESPONDENT_BANKING" => DateTime.UtcNow.AddDays(urgent ? 2 : 5),
                _ => DateTime.UtcNow.AddDays(3)
            };
        }
    }
}
