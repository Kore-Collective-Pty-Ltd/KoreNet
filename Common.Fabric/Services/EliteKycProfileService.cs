using System;
using System.Linq;
using Common.Fabric.Models;
using Microsoft.AspNetCore.Http;

namespace Common.Fabric.Services
{
    public interface IEliteKycProfileService
    {
        bool IsEliteContext(HttpContext httpContext);
        CorporateInformationSheet GetEliteCISData();
        string CompanyName { get; }
        string CompanyRegistration { get; }
        string CompanyCountryCode { get; }
        string CompanyCountry { get; }
        string CertificateOrganization { get; }
        string BankName { get; }
        string SwiftCode { get; }
        string Iban { get; }
    }

    public class EliteKycProfileService : IEliteKycProfileService
    {
        private readonly ICISVerificationService _cisVerificationService;

        public string CompanyName => "MATECHPOWER UK Ltd";
        public string CompanyRegistration => "UK-08883501";
        public string CompanyCountryCode => "GB";
        public string CompanyCountry => "United Kingdom";
        public string CertificateOrganization => "MATECHPOWER UK Ltd";
        public string BankName => "HSBC Bank";
        public string SwiftCode => "HBUKGB4BXXX";
        public string Iban => "GB91HBUK40362872831125";

        public EliteKycProfileService(ICISVerificationService cisVerificationService)
        {
            _cisVerificationService = cisVerificationService;
        }

        public bool IsEliteContext(HttpContext httpContext)
        {
            if (httpContext == null)
                return false;

            var host = httpContext.Request.Host.Host?.ToLowerInvariant() ?? "";
            if (host.Contains("elite.korenet.cloud"))
                return true;

            var user = httpContext.User;
            if (user?.Identity?.IsAuthenticated == true)
            {
                var emailClaim = user.FindFirst("email")?.Value ?? "";
                if (emailClaim.Equals("elite@korenet.vip", StringComparison.OrdinalIgnoreCase))
                    return true;

                var usernameClaim = user.FindFirst("username")?.Value ?? "";
                if (usernameClaim.Equals("elite", StringComparison.OrdinalIgnoreCase))
                    return true;

                var permissionsClaim = user.FindFirst("permissions")?.Value ?? "";
                if (permissionsClaim.Contains("hsbc_uk_vault") || permissionsClaim.Contains("rail_integration"))
                    return true;

                var certAuth = user.FindFirst("client_cert_auth")?.Value ?? "";
                if (!string.IsNullOrEmpty(certAuth))
                {
                    var subjectClaim = user.FindFirst("client_cert_subject")?.Value ?? "";
                    if (subjectClaim.Contains("MATECHPOWER", StringComparison.OrdinalIgnoreCase) ||
                        subjectClaim.Contains("elite", StringComparison.OrdinalIgnoreCase))
                        return true;
                }
            }

            if (httpContext.Request.Headers.TryGetValue("X-Elite-Context", out var eliteHeader))
            {
                if (eliteHeader.ToString().Equals("true", StringComparison.OrdinalIgnoreCase))
                    return true;
            }

            return false;
        }

        public CorporateInformationSheet GetEliteCISData()
        {
            return new CorporateInformationSheet
            {
                CorporationName = CompanyName,
                RegistrationNumber = CompanyRegistration,
                DateOfIncorporation = new DateTime(2014, 2, 10),
                IncorporatedCity = "Plymouth",
                IncorporatedState = "Devon",
                IncorporatedCountry = CompanyCountry,
                CertificationDate = new DateTime(2026, 2, 13),
                CertifyingOfficer = "Sandor Felber",
                RegisteredAddress = new CorporateAddress
                {
                    StreetAddress = "1 Eagle Road, Langage Industrial Park",
                    City = "Plympton, Plymouth",
                    State = "Devon",
                    Country = CompanyCountry,
                    PostalCode = "PL7 5JY"
                },
                MailingAddress = new CorporateAddress
                {
                    StreetAddress = "1 Eagle Road, Langage Industrial Park",
                    City = "Plympton, Plymouth",
                    State = "Devon",
                    Country = CompanyCountry,
                    PostalCode = "PL7 5JY"
                },
                AppointedPaymaster = new BankingInformation
                {
                    BankName = BankName,
                    BankAddress = CompanyCountry,
                    SwiftCode = SwiftCode,
                    AccountName = CompanyName,
                    Notes = $"IBAN: {Iban}"
                },
                BoardOfDirectors = new System.Collections.Generic.List<CorporateOfficer>
                {
                    new CorporateOfficer
                    {
                        FirstName = "Sandor",
                        LastName = "Felber",
                        Title = "Director",
                        CountryOfCitizenship = CompanyCountry,
                        Gender = "Male"
                    }
                },
                NonExecutiveDirectors = new System.Collections.Generic.List<CorporateOfficer>()
            };
        }
    }
}
