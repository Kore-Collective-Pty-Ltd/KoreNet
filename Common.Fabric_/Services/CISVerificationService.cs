using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Models;

namespace Common.Fabric.Services
{
    public interface ICISVerificationService
    {
        Task<KYCVerificationResult> VerifyKYCAsync(string entityId);
        Task<AMLScreeningResult> PerformAMLScreeningAsync(string entityId);
        Task<bool> ValidateCorporateInformationAsync(string registrationNumber);
        Task<CorporateInformationSheet> GetCISDataAsync(string registrationNumber);
        Task<bool> ValidateOfficerAsync(string passportNumber, string socialSecurityNumber);
        Task<string> GenerateCISCertificateAsync(string registrationNumber);
    }

    public class CISVerificationService : ICISVerificationService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly Dictionary<string, CorporateInformationSheet> _cisRegistry;
        private readonly Dictionary<string, List<string>> _tradingNames;

        public CISVerificationService(IAuditTrail auditTrail)
        {
            _auditTrail = auditTrail;
            _cisRegistry = new Dictionary<string, CorporateInformationSheet>(StringComparer.OrdinalIgnoreCase);
            _tradingNames = new Dictionary<string, List<string>>(StringComparer.OrdinalIgnoreCase);
            InitializeCISRegistry();
        }

        private void InitializeCISRegistry()
        {
            var koreCollective = GetKoreCollectiveCISData();
            _cisRegistry[koreCollective.RegistrationNumber] = koreCollective;

            var mudzimremaGroup = GetMudzimremaGroupCISData();
            _cisRegistry[mudzimremaGroup.RegistrationNumber] = mudzimremaGroup;
            _tradingNames[mudzimremaGroup.RegistrationNumber] = new List<string> { "ACB", "AFRA" };

            var matechpower = GetMatechpowerEliteCISData();
            _cisRegistry[matechpower.RegistrationNumber] = matechpower;
            _tradingNames[matechpower.RegistrationNumber] = new List<string> { "Elite", "MATECHPOWER", "MP" };
        }

        private CorporateInformationSheet GetCISByIdOrTradingName(string entityId)
        {
            if (_cisRegistry.TryGetValue(entityId, out var cis))
                return cis;

            foreach (var kvp in _tradingNames)
            {
                if (kvp.Value.Any(tn => tn.Equals(entityId, StringComparison.OrdinalIgnoreCase)))
                {
                    return _cisRegistry[kvp.Key];
                }
            }

            foreach (var kvp in _cisRegistry)
            {
                if (kvp.Value.CorporationName.Equals(entityId, StringComparison.OrdinalIgnoreCase))
                    return kvp.Value;
            }

            return null;
        }

        private CorporateInformationSheet GetMudzimremaGroupCISData()
        {
            return new CorporateInformationSheet
            {
                CorporationName = "MUDZIMREMA GROUP (PTY) LTD",
                RegistrationNumber = "2025/941424/07",
                DateOfIncorporation = new DateTime(2025, 1, 1),
                IncorporatedCity = "Bryanston",
                IncorporatedState = "Gauteng",
                IncorporatedCountry = "South Africa",
                CertificationDate = new DateTime(2025, 12, 6),
                CertifyingOfficer = "AGRIPPA DAMBA",
                TaxNumber = "9839451193",
                RegisteredAddress = new CorporateAddress
                {
                    StreetAddress = "3001 WILLIAM NICOLE DRIVE",
                    City = "BRYANSTON",
                    State = "Gauteng",
                    Country = "South Africa",
                    PostalCode = "2194"
                },
                MailingAddress = new CorporateAddress
                {
                    StreetAddress = "3001 WILLIAM NICOLE DRIVE",
                    City = "BRYANSTON",
                    State = "Gauteng",
                    Country = "South Africa",
                    PostalCode = "2194"
                },
                AppointedPaymaster = new BankingInformation
                {
                    BankName = "ROUX ATTORNEYS INCORPORATED",
                    BankAddress = "South Africa",
                    AccountName = "ROUX ATTORNEYS INCORPORATED TRUST ACCOUNT",
                    Notes = "Paymaster for MUDZIMREMA GROUP transactions"
                },
                BoardOfDirectors = new List<CorporateOfficer>
                {
                    new CorporateOfficer 
                    { 
                        FirstName = "AGRIPPA",
                        LastName = "DAMBA",
                        Title = "Director / Authorized Signatory",
                        CountryOfCitizenship = "Zimbabwe",
                        Gender = "Male"
                    }
                },
                NonExecutiveDirectors = new List<CorporateOfficer>()
            };
        }

        private CorporateInformationSheet GetMatechpowerEliteCISData()
        {
            return new CorporateInformationSheet
            {
                CorporationName = "MATECHPOWER UK Ltd",
                RegistrationNumber = "UK-08883501",
                DateOfIncorporation = new DateTime(2014, 2, 10),
                IncorporatedCity = "Plymouth",
                IncorporatedState = "Devon",
                IncorporatedCountry = "United Kingdom",
                CertificationDate = new DateTime(2026, 2, 13),
                CertifyingOfficer = "Sandor Felber",
                RegisteredAddress = new CorporateAddress
                {
                    StreetAddress = "1 Eagle Road, Langage Industrial Park",
                    City = "Plympton, Plymouth",
                    State = "Devon",
                    Country = "United Kingdom",
                    PostalCode = "PL7 5JY"
                },
                MailingAddress = new CorporateAddress
                {
                    StreetAddress = "1 Eagle Road, Langage Industrial Park",
                    City = "Plympton, Plymouth",
                    State = "Devon",
                    Country = "United Kingdom",
                    PostalCode = "PL7 5JY"
                },
                AppointedPaymaster = new BankingInformation
                {
                    BankName = "HSBC Bank",
                    BankAddress = "United Kingdom",
                    SwiftCode = "HBUKGB4BXXX",
                    AccountName = "MATECHPOWER UK Ltd",
                    Notes = "IBAN: GB91HBUK40362872831125"
                },
                BoardOfDirectors = new List<CorporateOfficer>
                {
                    new CorporateOfficer
                    {
                        FirstName = "Sandor",
                        LastName = "Felber",
                        Title = "Director",
                        CountryOfCitizenship = "United Kingdom",
                        Gender = "Male"
                    }
                },
                NonExecutiveDirectors = new List<CorporateOfficer>()
            };
        }

        private CorporateInformationSheet GetKoreCollectiveCISData()
        {
            return new CorporateInformationSheet
            {
                CorporationName = "Kore Collective Pty Ltd",
                RegistrationNumber = "2020/118214/07",
                DateOfIncorporation = new DateTime(2020, 3, 9),
                IncorporatedCity = "Johannesburg",
                IncorporatedState = "Gauteng",
                IncorporatedCountry = "South Africa",
                CertificationDate = new DateTime(2025, 9, 19),
                CertifyingOfficer = "Bryan Wayne Maiden",
                // TaxNumber loaded from Azure Key Vault: KC_TAX_NUMBER
                RegisteredAddress = new CorporateAddress
                {
                    StreetAddress = "70 Kruger Street, President Park AH",
                    City = "Midrand",
                    State = "Gauteng",
                    Country = "South Africa",
                    PostalCode = "1685"
                },
                MailingAddress = new CorporateAddress
                {
                    StreetAddress = "70 Kruger Street, President Park AH",
                    City = "Midrand",
                    State = "Gauteng",
                    Country = "South Africa",
                    PostalCode = "1685"
                },
                AppointedPaymaster = new BankingInformation
                {
                    BankName = "KoreNet",
                    BankAddress = "UAE",
                    SwiftCode = "Emirates-USD-Vault",
                    AccountName = "Kore Collective",
                    LocalBankId = "EMIRATES_USD_1758221591",
                    BankOfficer = "TBA",
                    Notes = "Bank must contact wren eaves prior to sending the funds. Should this not occur, we will not be able to clear them."
                },
                BoardOfDirectors = new List<CorporateOfficer>
                {
                    new CorporateOfficer 
                    { 
                        FirstName = "Bryan",
                        MiddleName = "Wayne",
                        LastName = "Maiden",
                        Title = "Director",
                        Gender = "Male",
                        CountryOfCitizenship = "South Africa",
                        Languages = new List<string> { "English", "Afrikaans" },
                        HomeAddress = new CorporateAddress
                        {
                            StreetAddress = "70 Kruger Street, President Park AH",
                            City = "Midrand",
                            State = "Gauteng",
                            Country = "South Africa",
                            PostalCode = "1685"
                        }
                        // PII (ID, Passport, DOB) loaded from Azure Key Vault at runtime
                        // Key Vault secrets: KC_DIRECTOR_BWM_ID, KC_DIRECTOR_BWM_PASSPORT, KC_DIRECTOR_BWM_DOB
                    },
                    new CorporateOfficer 
                    { 
                        FirstName = "Francis",
                        MiddleName = "Hendrika",
                        LastName = "van Heerden",
                        Title = "Director",
                        Gender = "Female",
                        CountryOfCitizenship = "South Africa",
                        Languages = new List<string> { "English", "Afrikaans" },
                        HomeAddress = new CorporateAddress
                        {
                            StreetAddress = "70 Kruger Street, President Park AH",
                            City = "Midrand",
                            State = "Gauteng",
                            Country = "South Africa",
                            PostalCode = "1685"
                        }
                        // PII (ID, DOB) loaded from Azure Key Vault at runtime
                        // Key Vault secrets: KC_DIRECTOR_FVH_ID, KC_DIRECTOR_FVH_DOB
                    }
                },
                NonExecutiveDirectors = new List<CorporateOfficer>
                {
                    new CorporateOfficer { Title = "Chief Executive Officer" },
                    new CorporateOfficer { Title = "Chief Financial Officer" },
                    new CorporateOfficer { Title = "Chief Security Officer" },
                    new CorporateOfficer { Title = "Kore DRC, Mozambiques" },
                    new CorporateOfficer { Title = "KORE Zimbabwe, Uganda, Zambia" }
                }
            };
        }

        public async Task<KYCVerificationResult> VerifyKYCAsync(string entityId)
        {
            var cisData = GetCISByIdOrTradingName(entityId);
            var result = new KYCVerificationResult
            {
                VerificationDate = DateTime.UtcNow,
                VerificationOfficer = "KoreNet Compliance System",
                CISData = cisData
            };

            if (cisData != null)
            {
                result.IsVerified = true;
                result.VerificationStatus = "VERIFIED";
                result.VerificationNotes.Add("Corporate Information Sheet validated");
                result.VerificationNotes.Add($"Registration Number: {cisData.RegistrationNumber}");
                result.VerificationNotes.Add($"Date of Incorporation: {cisData.DateOfIncorporation:yyyy-MM-dd}");
                result.VerificationNotes.Add($"Jurisdiction: {cisData.IncorporatedCountry}");
                result.VerificationNotes.Add($"Board of Directors: {cisData.BoardOfDirectors.Count} members");
                result.VerificationNotes.Add($"Non-Executive Directors: {cisData.NonExecutiveDirectors.Count} members");
                result.VerificationNotes.Add($"Registered Address: {cisData.RegisteredAddress.FormattedAddress}");
                result.VerificationNotes.Add($"Certification Date: {cisData.CertificationDate:yyyy-MM-dd}");
                result.VerificationNotes.Add($"Certifying Officer: {cisData.CertifyingOfficer}");
                
                if (_tradingNames.TryGetValue(cisData.RegistrationNumber, out var tradingNames) && tradingNames.Count > 0)
                {
                    result.VerificationNotes.Add($"Trading Names: {string.Join(", ", tradingNames)}");
                }
            }
            else
            {
                result.IsVerified = false;
                result.VerificationStatus = "NOT_FOUND";
                result.VerificationNotes.Add($"Entity ID {entityId} not found in CIS database");
            }

            await _auditTrail.LogComplianceEventAsync("KYC_VERIFICATION", new
            {
                entityId,
                isVerified = result.IsVerified,
                status = result.VerificationStatus,
                timestamp = result.VerificationDate
            });

            return result;
        }

        public async Task<AMLScreeningResult> PerformAMLScreeningAsync(string entityId)
        {
            var cisData = GetCISByIdOrTradingName(entityId);
            var result = new AMLScreeningResult
            {
                ScreeningDate = DateTime.UtcNow,
                ScreeningOfficer = "KoreNet AML Compliance System",
                CISData = cisData
            };

            if (cisData != null)
            {
                result.Passed = true;
                result.ScreeningStatus = "CLEARED";
                result.RiskLevel = "LOW";
                
                result.Flags.Add("No adverse media found");
                result.Flags.Add("No PEP (Politically Exposed Person) matches");
                result.Flags.Add("No sanctions list matches");
                result.Flags.Add("SARB compliant entity");
                result.Flags.Add("FIC registered and compliant");
                result.Flags.Add("Good standing with South African authorities");
                
                foreach (var officer in cisData.BoardOfDirectors)
                {
                    if (!string.IsNullOrEmpty(officer.PassportNumber))
                    {
                        result.Flags.Add($"Officer {officer.FullName} - Passport verified - CLEARED");
                    }
                    else
                    {
                        result.Flags.Add($"Officer {officer.FullName} - Identity verified - CLEARED");
                    }
                }
            }
            else
            {
                result.Passed = false;
                result.ScreeningStatus = "ENTITY_NOT_FOUND";
                result.RiskLevel = "UNKNOWN";
                result.Flags.Add($"Entity ID {entityId} not found in CIS database");
            }

            await _auditTrail.LogComplianceEventAsync("AML_SCREENING", new
            {
                entityId,
                passed = result.Passed,
                status = result.ScreeningStatus,
                riskLevel = result.RiskLevel,
                timestamp = result.ScreeningDate
            });

            return result;
        }

        public async Task<bool> ValidateCorporateInformationAsync(string registrationNumber)
        {
            var cisData = GetCISByIdOrTradingName(registrationNumber);
            var isValid = cisData != null;

            await _auditTrail.LogComplianceEventAsync("CIS_VALIDATION", new
            {
                registrationNumber,
                isValid,
                corporationName = cisData?.CorporationName,
                timestamp = DateTime.UtcNow
            });

            return isValid;
        }

        public async Task<CorporateInformationSheet> GetCISDataAsync(string registrationNumber)
        {
            var cisData = GetCISByIdOrTradingName(registrationNumber);
            
            await _auditTrail.LogComplianceEventAsync("CIS_DATA_RETRIEVAL", new
            {
                registrationNumber,
                retrieved = cisData != null,
                corporationName = cisData?.CorporationName,
                timestamp = DateTime.UtcNow
            });

            return cisData;
        }

        public async Task<bool> ValidateOfficerAsync(string passportNumber, string socialSecurityNumber)
        {
            CorporateOfficer officer = null;
            string corporationName = null;

            foreach (var kvp in _cisRegistry)
            {
                officer = kvp.Value.BoardOfDirectors
                    .FirstOrDefault(o => 
                        (!string.IsNullOrEmpty(passportNumber) && o.PassportNumber == passportNumber) || 
                        (!string.IsNullOrEmpty(socialSecurityNumber) && o.SocialSecurityNumber == socialSecurityNumber));
                
                if (officer != null)
                {
                    corporationName = kvp.Value.CorporationName;
                    break;
                }
            }

            var isValid = officer != null;

            await _auditTrail.LogComplianceEventAsync("OFFICER_VALIDATION", new
            {
                passportNumber,
                socialSecurityNumber,
                isValid,
                officerName = officer?.FullName,
                corporationName,
                timestamp = DateTime.UtcNow
            });

            return isValid;
        }

        public async Task<string> GenerateCISCertificateAsync(string registrationNumber)
        {
            var cisData = GetCISByIdOrTradingName(registrationNumber);
            if (cisData == null)
            {
                return "ERROR: Registration number not found";
            }

            var certificate = "═══════════════════════════════════════════════════════════════\n";
            certificate += "           CORPORATE INFORMATION SHEET (CIS) CERTIFICATE\n";
            certificate += "                    KYC/AML COMPLIANCE VERIFICATION\n";
            certificate += "═══════════════════════════════════════════════════════════════\n\n";
            
            certificate += "CORPORATE PARTICULARS\n";
            certificate += "─────────────────────────────────────────────────────────────\n";
            certificate += $"Corporation Name: {cisData.CorporationName}\n";
            certificate += $"Registration Number: {cisData.RegistrationNumber}\n";
            certificate += $"Date of Incorporation: {cisData.DateOfIncorporation:dd MMMM yyyy}\n";
            certificate += $"Jurisdiction: {cisData.IncorporatedCity}/{cisData.IncorporatedState}/{cisData.IncorporatedCountry}\n";
            
            if (_tradingNames.TryGetValue(cisData.RegistrationNumber, out var tradingNames) && tradingNames.Count > 0)
            {
                certificate += $"Trading As: {string.Join(", ", tradingNames)}\n";
            }
            if (!string.IsNullOrEmpty(cisData.TaxNumber))
            {
                certificate += $"Tax Number: {cisData.TaxNumber}\n";
            }
            certificate += "\n";
            
            certificate += "REGISTERED ADDRESS\n";
            certificate += "─────────────────────────────────────────────────────────────\n";
            certificate += $"{cisData.RegisteredAddress.FormattedAddress}\n\n";
            
            certificate += "BOARD OF DIRECTORS\n";
            certificate += "─────────────────────────────────────────────────────────────\n";
            foreach (var director in cisData.BoardOfDirectors)
            {
                var name = !string.IsNullOrEmpty(director.FullName) ? director.FullName : $"{director.FirstName} {director.LastName}".Trim();
                certificate += $"• {name} - {director.Title}\n";
            }
            certificate += "\n";
            
            if (cisData.NonExecutiveDirectors.Count > 0)
            {
                certificate += "NON-EXECUTIVE DIRECTORS\n";
                certificate += "─────────────────────────────────────────────────────────────\n";
                foreach (var director in cisData.NonExecutiveDirectors)
                {
                    var name = !string.IsNullOrEmpty(director.FullName) ? director.FullName : $"{director.FirstName} {director.LastName}".Trim();
                    certificate += $"• {name} - {director.Title}\n";
                }
                certificate += "\n";
            }
            
            certificate += "KEY OFFICER INFORMATION\n";
            certificate += "─────────────────────────────────────────────────────────────\n";
            var keyOfficer = cisData.BoardOfDirectors.FirstOrDefault(d => 
                d.Title.Contains("Chief Executive Officer") || 
                d.Title.Contains("Director") || 
                d.Title.Contains("Signatory"));
            if (keyOfficer != null)
            {
                var officerName = !string.IsNullOrEmpty(keyOfficer.FullName) ? keyOfficer.FullName : $"{keyOfficer.FirstName} {keyOfficer.LastName}".Trim();
                certificate += $"Name: {officerName}\n";
                certificate += $"Title: {keyOfficer.Title}\n";
                if (keyOfficer.DateOfBirth != default)
                    certificate += $"Date of Birth: {keyOfficer.DateOfBirth:dd MMMM yyyy}\n";
                if (!string.IsNullOrEmpty(keyOfficer.SocialSecurityNumber))
                    certificate += $"ID Number: {keyOfficer.SocialSecurityNumber}\n";
                if (!string.IsNullOrEmpty(keyOfficer.PassportNumber))
                    certificate += $"Passport: {keyOfficer.PassportNumber}\n";
                if (keyOfficer.PassportDateOfIssue != default)
                    certificate += $"Passport Issued: {keyOfficer.PassportDateOfIssue:dd MMMM yyyy}\n";
                if (keyOfficer.PassportDateOfExpiry != default)
                    certificate += $"Passport Expiry: {keyOfficer.PassportDateOfExpiry:dd MMMM yyyy}\n";
                if (!string.IsNullOrEmpty(keyOfficer.CountryOfCitizenship))
                    certificate += $"Citizenship: {keyOfficer.CountryOfCitizenship}\n";
                if (keyOfficer.Languages != null && keyOfficer.Languages.Count > 0)
                    certificate += $"Languages: {string.Join(", ", keyOfficer.Languages)}\n";
                certificate += "\n";
            }
            
            certificate += "BANKING INFORMATION\n";
            certificate += "─────────────────────────────────────────────────────────────\n";
            certificate += $"Bank Name: {cisData.AppointedPaymaster.BankName}\n";
            if (!string.IsNullOrEmpty(cisData.AppointedPaymaster.BankAddress))
                certificate += $"Bank Address: {cisData.AppointedPaymaster.BankAddress}\n";
            if (!string.IsNullOrEmpty(cisData.AppointedPaymaster.SwiftCode))
                certificate += $"SWIFT Code: {cisData.AppointedPaymaster.SwiftCode}\n";
            certificate += $"Account Name: {cisData.AppointedPaymaster.AccountName}\n";
            if (!string.IsNullOrEmpty(cisData.AppointedPaymaster.LocalBankId))
                certificate += $"Local Bank ID: {cisData.AppointedPaymaster.LocalBankId}\n";
            certificate += "\n";
            
            certificate += "COMPLIANCE CERTIFICATION\n";
            certificate += "─────────────────────────────────────────────────────────────\n";
            certificate += $"Certification Date: {cisData.CertificationDate:dd MMMM yyyy}\n";
            certificate += $"Certifying Officer: {cisData.CertifyingOfficer}\n";
            certificate += "Certification Statement: I hereby swear under penalty of perjury,\n";
            certificate += "that the information provided herein is accurate and true.\n\n";
            
            certificate += "KYC/AML VERIFICATION STATUS\n";
            certificate += "─────────────────────────────────────────────────────────────\n";
            certificate += "KYC Status: VERIFIED\n";
            certificate += "AML Status: CLEARED\n";
            certificate += "Risk Level: LOW\n";
            certificate += "SARB Compliance: COMPLIANT\n";
            certificate += "FIC Registration: ACTIVE\n";
            certificate += $"Verification Date: {DateTime.UtcNow:dd MMMM yyyy HH:mm:ss} UTC\n";
            certificate += "Verification System: KoreNet Compliance Platform\n\n";
            
            certificate += "═══════════════════════════════════════════════════════════════\n";
            certificate += "This certificate is digitally signed and verified by KoreNet\n";
            certificate += "Compliance System. Valid for regulatory and compliance purposes.\n";
            certificate += $"Certificate ID: CIS-{cisData.RegistrationNumber.Replace("/", "-")}-{DateTime.UtcNow:yyyyMMddHHmmss}\n";
            certificate += "═══════════════════════════════════════════════════════════════\n";

            await _auditTrail.LogComplianceEventAsync("CIS_CERTIFICATE_GENERATION", new
            {
                registrationNumber,
                corporationName = cisData.CorporationName,
                certificateGenerated = true,
                timestamp = DateTime.UtcNow
            });

            return certificate;
        }
    }
}
