using System;
using System.Collections.Generic;
using System.Linq;
using Common.Fabric.DLT.Models;

namespace Common.Fabric.DLT
{
    public interface ISABankRegistry
    {
        SABankConfig? GetBankBySwiftCode(string swiftCode);
        SABankConfig? GetBankById(string bankId);
        SABankConfig? GetBankByName(string bankName);
        IReadOnlyList<SABankConfig> GetAllBanks();
        IReadOnlyList<SABankConfig> GetActiveBanks();
        IReadOnlyList<SABankConfig> GetBanksSupportingRail(SASettlementRail rail);
        bool IsBankSupported(string swiftCode);
        bool IsSouthAfricanBank(string swiftCode);
    }

    public class SABankRegistry : ISABankRegistry
    {
        private readonly Dictionary<string, SABankConfig> _banksBySwiftCode;
        private readonly Dictionary<string, SABankConfig> _banksById;

        public SABankRegistry()
        {
            var banks = InitializeSABanks();
            _banksBySwiftCode = banks.ToDictionary(b => b.SwiftCode.ToUpperInvariant(), b => b);
            _banksById = banks.ToDictionary(b => b.BankId.ToUpperInvariant(), b => b);
        }

        private static List<SABankConfig> InitializeSABanks()
        {
            return new List<SABankConfig>
            {
                new SABankConfig
                {
                    BankId = "ABSA",
                    BankName = "ABSA Bank Limited",
                    SwiftCode = "ABSAZAJJ",
                    BranchCode = "632005",
                    BranchName = "ABSA Corporate Banking Centre",
                    BranchAddress = "15 Troye Street, Johannesburg, 2001, South Africa",
                    AccountType = "CORPORATE_TREASURY",
                    RegistrationNumber = "1986/004794/06",
                    SASWITCHParticipantId = "ABSA001",
                    PrimaryColorHex = "#E4002B",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 1000000000.00m,
                    SingleTransactionLimit = 500000000.00m
                },
                new SABankConfig
                {
                    BankId = "FNB",
                    BankName = "First National Bank",
                    SwiftCode = "FIRNZAJJ",
                    BranchCode = "250655",
                    BranchName = "FNB Corporate Banking",
                    BranchAddress = "FNB Towers, Johannesburg, South Africa",
                    AccountType = "GOLD_BUSINESS",
                    RegistrationNumber = "1929/001225/06",
                    SASWITCHParticipantId = "FNB001",
                    PrimaryColorHex = "#003D7A",
                    SecondaryColorHex = "#FDB913",
                    DailyTransferLimit = 1000000000.00m,
                    SingleTransactionLimit = 500000000.00m
                },
                new SABankConfig
                {
                    BankId = "CAPITEC",
                    BankName = "Capitec Bank Limited",
                    SwiftCode = "CABLZAJJ",
                    BranchCode = "470010",
                    BranchName = "Capitec Business Bank",
                    BranchAddress = "Stellenbosch, South Africa",
                    AccountType = "BUSINESS_BANK",
                    RegistrationNumber = "1980/003695/06",
                    SASWITCHParticipantId = "CAP001",
                    PrimaryColorHex = "#00AEEF",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 500000000.00m,
                    SingleTransactionLimit = 150000000.00m
                },
                new SABankConfig
                {
                    BankId = "STANDARDBANK",
                    BankName = "Standard Bank of South Africa",
                    SwiftCode = "SBZAZAJJ",
                    BranchCode = "051001",
                    BranchName = "Standard Bank Corporate",
                    BranchAddress = "Johannesburg, South Africa",
                    AccountType = "CORPORATE_ACCOUNT",
                    RegistrationNumber = "1962/000738/06",
                    SASWITCHParticipantId = "STD001",
                    PrimaryColorHex = "#003E7E",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 1000000000.00m,
                    SingleTransactionLimit = 500000000.00m
                },
                new SABankConfig
                {
                    BankId = "NEDBANK",
                    BankName = "Nedbank Limited",
                    SwiftCode = "NEDSZAJJ",
                    BranchCode = "198765",
                    BranchName = "Nedbank Corporate",
                    BranchAddress = "Sandton, Johannesburg, South Africa",
                    AccountType = "CORPORATE_ACCOUNT",
                    RegistrationNumber = "1966/010630/06",
                    SASWITCHParticipantId = "NED001",
                    PrimaryColorHex = "#007A3D",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 1000000000.00m,
                    SingleTransactionLimit = 500000000.00m
                },
                new SABankConfig
                {
                    BankId = "INVESTEC",
                    BankName = "Investec Bank Limited",
                    SwiftCode = "IVESZAJJ",
                    BranchCode = "580105",
                    BranchName = "Investec Corporate Banking",
                    BranchAddress = "Sandton, Johannesburg, South Africa",
                    AccountType = "CORPORATE_TREASURY",
                    RegistrationNumber = "1969/004763/06",
                    SASWITCHParticipantId = "INV001",
                    PrimaryColorHex = "#C8102E",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 2000000000.00m,
                    SingleTransactionLimit = 1000000000.00m
                },
                new SABankConfig
                {
                    BankId = "AFRICANBANK",
                    BankName = "African Bank",
                    SwiftCode = "AFRCZAJJ",
                    BranchCode = "430000",
                    BranchName = "African Bank Corporate",
                    BranchAddress = "Midrand, South Africa",
                    AccountType = "BUSINESS_ACCOUNT",
                    RegistrationNumber = "1975/002027/06",
                    SASWITCHParticipantId = "AFR001",
                    PrimaryColorHex = "#FF6600",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 200000000.00m,
                    SingleTransactionLimit = 50000000.00m
                },
                new SABankConfig
                {
                    BankId = "SASFIN",
                    BankName = "Sasfin Bank",
                    SwiftCode = "SASFZAJJ",
                    BranchCode = "683000",
                    BranchName = "Sasfin Corporate Banking",
                    BranchAddress = "Johannesburg, South Africa",
                    AccountType = "CORPORATE_ACCOUNT",
                    RegistrationNumber = "1951/002280/06",
                    SASWITCHParticipantId = "SAS001",
                    PrimaryColorHex = "#003D7A",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 500000000.00m,
                    SingleTransactionLimit = 150000000.00m
                },
                new SABankConfig
                {
                    BankId = "ITHALA",
                    BankName = "Ithala Development Finance Corporation",
                    SwiftCode = "ITHLZAJJ",
                    BranchCode = "950000",
                    BranchName = "Ithala Corporate",
                    BranchAddress = "Durban, South Africa",
                    AccountType = "DEVELOPMENT_FINANCE",
                    RegistrationNumber = "1999/025107/30",
                    SASWITCHParticipantId = "ITH001",
                    PrimaryColorHex = "#006837",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 500000000.00m,
                    SingleTransactionLimit = 150000000.00m
                },
                new SABankConfig
                {
                    BankId = "BIDVEST",
                    BankName = "Bidvest Bank",
                    SwiftCode = "BIDVZAJJ",
                    BranchCode = "462005",
                    BranchName = "Bidvest Corporate Banking",
                    BranchAddress = "Johannesburg, South Africa",
                    AccountType = "CORPORATE_ACCOUNT",
                    RegistrationNumber = "2000/006478/06",
                    SASWITCHParticipantId = "BID001",
                    PrimaryColorHex = "#E30613",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 300000000.00m,
                    SingleTransactionLimit = 100000000.00m
                },
                new SABankConfig
                {
                    BankId = "ACCESSBANK",
                    BankName = "Access Bank South Africa",
                    SwiftCode = "ABNGZAJJ",
                    BranchCode = "410506",
                    BranchName = "Access Bank Corporate",
                    BranchAddress = "Johannesburg, South Africa",
                    AccountType = "CORPORATE_ACCOUNT",
                    RegistrationNumber = "1947/025414/06",
                    SASWITCHParticipantId = "ACC001",
                    PrimaryColorHex = "#F37021",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 300000000.00m,
                    SingleTransactionLimit = 100000000.00m
                },
                new SABankConfig
                {
                    BankId = "RMB",
                    BankName = "Rand Merchant Bank",
                    SwiftCode = "RMBKZAJJ",
                    BranchCode = "261251",
                    BranchName = "RMB Corporate Banking",
                    BranchAddress = "Sandton, Johannesburg, South Africa",
                    AccountType = "CORPORATE_TREASURY",
                    RegistrationNumber = "1929/001225/06",
                    SASWITCHParticipantId = "RMB001",
                    PrimaryColorHex = "#003D7A",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 2000000000.00m,
                    SingleTransactionLimit = 1000000000.00m
                },
                new SABankConfig
                {
                    BankId = "DISCOVERY",
                    BankName = "Discovery Bank",
                    SwiftCode = "DISCZA22",
                    BranchCode = "679000",
                    BranchName = "Discovery Bank Corporate",
                    BranchAddress = "Sandton, Johannesburg, South Africa",
                    AccountType = "BUSINESS_ACCOUNT",
                    RegistrationNumber = "2015/408745/06",
                    SASWITCHParticipantId = "DIS001",
                    PrimaryColorHex = "#0033A0",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 500000000.00m,
                    SingleTransactionLimit = 150000000.00m
                },
                new SABankConfig
                {
                    BankId = "TYMEBANK",
                    BankName = "TymeBank",
                    SwiftCode = "TYMEZAJJ",
                    BranchCode = "678910",
                    BranchName = "TymeBank Digital",
                    BranchAddress = "Johannesburg, South Africa",
                    AccountType = "DIGITAL_BANK",
                    RegistrationNumber = "2015/190754/06",
                    SASWITCHParticipantId = "TYM001",
                    PrimaryColorHex = "#FF0066",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 200000000.00m,
                    SingleTransactionLimit = 50000000.00m
                },
                new SABankConfig
                {
                    BankId = "BANKZERO",
                    BankName = "Bank Zero",
                    SwiftCode = "BZROZAJJ",
                    BranchCode = "888000",
                    BranchName = "Bank Zero Digital",
                    BranchAddress = "Johannesburg, South Africa",
                    AccountType = "DIGITAL_BANK",
                    RegistrationNumber = "2017/654321/06",
                    SASWITCHParticipantId = "BZR001",
                    PrimaryColorHex = "#000000",
                    SecondaryColorHex = "#00FF00",
                    DailyTransferLimit = 200000000.00m,
                    SingleTransactionLimit = 50000000.00m
                },
                new SABankConfig
                {
                    BankId = "GRINDROD",
                    BankName = "Grindrod Bank",
                    SwiftCode = "GRDZAJJ",
                    BranchCode = "223626",
                    BranchName = "Grindrod Corporate Banking",
                    BranchAddress = "Durban, South Africa",
                    AccountType = "CORPORATE_ACCOUNT",
                    RegistrationNumber = "1994/007994/06",
                    SASWITCHParticipantId = "GRD001",
                    PrimaryColorHex = "#003366",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 500000000.00m,
                    SingleTransactionLimit = 150000000.00m
                },
                new SABankConfig
                {
                    BankId = "POSTBANK",
                    BankName = "Postbank (South African Post Office)",
                    SwiftCode = "SAPOZAJJ",
                    BranchCode = "460005",
                    BranchName = "Postbank Corporate",
                    BranchAddress = "Pretoria, South Africa",
                    AccountType = "GOVERNMENT_BANK",
                    RegistrationNumber = "2010/014920/06",
                    SASWITCHParticipantId = "PST001",
                    PrimaryColorHex = "#FF0000",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 100000000.00m,
                    SingleTransactionLimit = 25000000.00m
                },
                new SABankConfig
                {
                    BankId = "UBANK",
                    BankName = "Ubank (formerly Teba Bank)",
                    SwiftCode = "UBANZAJJ",
                    BranchCode = "431010",
                    BranchName = "Ubank Corporate",
                    BranchAddress = "Johannesburg, South Africa",
                    AccountType = "CORPORATE_ACCOUNT",
                    RegistrationNumber = "2000/014920/06",
                    SASWITCHParticipantId = "UBK001",
                    PrimaryColorHex = "#0066CC",
                    SecondaryColorHex = "#FFFFFF",
                    DailyTransferLimit = 100000000.00m,
                    SingleTransactionLimit = 25000000.00m
                }
            };
        }

        public SABankConfig? GetBankBySwiftCode(string swiftCode)
        {
            if (string.IsNullOrWhiteSpace(swiftCode))
                return null;
            
            _banksBySwiftCode.TryGetValue(swiftCode.ToUpperInvariant(), out var bank);
            return bank;
        }

        public SABankConfig? GetBankById(string bankId)
        {
            if (string.IsNullOrWhiteSpace(bankId))
                return null;
            
            _banksById.TryGetValue(bankId.ToUpperInvariant(), out var bank);
            return bank;
        }

        public SABankConfig? GetBankByName(string bankName)
        {
            if (string.IsNullOrWhiteSpace(bankName))
                return null;
            
            return _banksBySwiftCode.Values.FirstOrDefault(b => 
                b.BankName.Contains(bankName, StringComparison.OrdinalIgnoreCase));
        }

        public IReadOnlyList<SABankConfig> GetAllBanks()
        {
            return _banksBySwiftCode.Values.ToList().AsReadOnly();
        }

        public IReadOnlyList<SABankConfig> GetActiveBanks()
        {
            return _banksBySwiftCode.Values.Where(b => b.IsActive).ToList().AsReadOnly();
        }

        public IReadOnlyList<SABankConfig> GetBanksSupportingRail(SASettlementRail rail)
        {
            return rail switch
            {
                SASettlementRail.RTGS => _banksBySwiftCode.Values.Where(b => b.SupportsRTGS && b.IsActive).ToList().AsReadOnly(),
                SASettlementRail.SAMOS => _banksBySwiftCode.Values.Where(b => b.SupportsSAMOS && b.IsActive).ToList().AsReadOnly(),
                SASettlementRail.SASWITCH => _banksBySwiftCode.Values.Where(b => b.SupportsSASWITCH && b.IsActive).ToList().AsReadOnly(),
                SASettlementRail.EFT => _banksBySwiftCode.Values.Where(b => b.SupportsEFT && b.IsActive).ToList().AsReadOnly(),
                _ => _banksBySwiftCode.Values.Where(b => b.IsActive).ToList().AsReadOnly()
            };
        }

        public bool IsBankSupported(string swiftCode)
        {
            return !string.IsNullOrWhiteSpace(swiftCode) && 
                   _banksBySwiftCode.ContainsKey(swiftCode.ToUpperInvariant());
        }

        public bool IsSouthAfricanBank(string swiftCode)
        {
            if (string.IsNullOrWhiteSpace(swiftCode))
                return false;
            
            var upperSwift = swiftCode.ToUpperInvariant();
            return upperSwift.Contains("ZA") || _banksBySwiftCode.ContainsKey(upperSwift);
        }
    }
}
