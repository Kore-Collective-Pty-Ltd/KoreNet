using System;
using System.Collections.Generic;

namespace Common.Fabric.Models
{
    public class CorporateInformationSheet
    {
        public string CorporationName { get; set; }
        public string RegistrationNumber { get; set; }
        public DateTime DateOfIncorporation { get; set; }
        public string IncorporatedCity { get; set; }
        public string IncorporatedState { get; set; }
        public string IncorporatedCountry { get; set; }
        public List<CorporateOfficer> BoardOfDirectors { get; set; }
        public List<CorporateOfficer> NonExecutiveDirectors { get; set; }
        public CorporateAddress RegisteredAddress { get; set; }
        public CorporateAddress MailingAddress { get; set; }
        public BankingInformation AppointedPaymaster { get; set; }
        public DateTime CertificationDate { get; set; }
        public string CertifyingOfficer { get; set; }
        public string TaxNumber { get; set; }
        
        public CorporateInformationSheet()
        {
            BoardOfDirectors = new List<CorporateOfficer>();
            NonExecutiveDirectors = new List<CorporateOfficer>();
            RegisteredAddress = new CorporateAddress();
            MailingAddress = new CorporateAddress();
            AppointedPaymaster = new BankingInformation();
        }
    }
    
    public class CorporateOfficer
    {
        public string FirstName { get; set; }
        public string MiddleName { get; set; }
        public string LastName { get; set; }
        public string Title { get; set; }
        public string Gender { get; set; }
        public DateTime? DateOfBirth { get; set; }
        public string SocialSecurityNumber { get; set; }
        public string CountryOfCitizenship { get; set; }
        public List<string> Languages { get; set; }
        public string PassportNumber { get; set; }
        public DateTime? PassportDateOfIssue { get; set; }
        public DateTime? PassportDateOfExpiry { get; set; }
        public string PassportIssuingAuthority { get; set; }
        public CorporateAddress HomeAddress { get; set; }
        
        public string FullName => $"{FirstName} {MiddleName} {LastName}".Replace("  ", " ").Trim();
    }
    
    public class CorporateAddress
    {
        public string StreetAddress { get; set; }
        public string City { get; set; }
        public string State { get; set; }
        public string Country { get; set; }
        public string PostalCode { get; set; }
        
        public string FormattedAddress => $"{StreetAddress}, {City}, {State}, {Country} {PostalCode}";
    }
    
    public class BankingInformation
    {
        public string BankName { get; set; }
        public string BankAddress { get; set; }
        public string SwiftCode { get; set; }
        public string AccountName { get; set; }
        public string LocalBankId { get; set; }
        public string BankOfficer { get; set; }
        public string Notes { get; set; }
    }
    
    public class KYCVerificationResult
    {
        public bool IsVerified { get; set; }
        public string VerificationStatus { get; set; }
        public DateTime VerificationDate { get; set; }
        public string VerificationOfficer { get; set; }
        public List<string> VerificationNotes { get; set; }
        public CorporateInformationSheet CISData { get; set; }
        
        public KYCVerificationResult()
        {
            VerificationNotes = new List<string>();
        }
    }
    
    public class AMLScreeningResult
    {
        public bool Passed { get; set; }
        public string ScreeningStatus { get; set; }
        public DateTime ScreeningDate { get; set; }
        public string ScreeningOfficer { get; set; }
        public List<string> Flags { get; set; }
        public List<string> Sanctions { get; set; }
        public string RiskLevel { get; set; }
        public CorporateInformationSheet CISData { get; set; }
        
        public AMLScreeningResult()
        {
            Flags = new List<string>();
            Sanctions = new List<string>();
        }
    }
}
