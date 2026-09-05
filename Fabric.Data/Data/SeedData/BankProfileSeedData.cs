using System;
using System.Collections.Generic;
using Fabric.Data.Entities.Ops;

namespace Fabric.Data.Data.SeedData;

public static class BankProfileSeedData
{
    public static List<BankProfileEntity> GetBankProfiles()
    {
        return new List<BankProfileEntity>
        {
            CreateFnbProfile(),
            CreateAbsaProfile(),
            CreateNedbankProfile(),
            CreateInvestecProfile()
        };
    }

    private static BankProfileEntity CreateFnbProfile()
    {
        return new BankProfileEntity
        {
            Id = Guid.Parse("11111111-1111-1111-1111-111111111111"),
            BankCode = "FNB",
            BankName = "First National Bank",
            SwiftBic = "FIRNZAJJ",
            CountryCode = "ZA",
            FeedType = BankFeedTypes.MT940,
            FeedSource = BankFeedSources.SFTP,
            FeedEndpoint = "sftp.fnb.co.za",
            FeedCredentialsKeyVaultRef = "fnb-sftp-credentials",
            FeedPollingIntervalMinutes = 15,
            FeedTimezone = "Africa/Johannesburg",
            IsActive = true,
            SlaProviderAckMinutes = 15,
            SlaBankCreditMinutes = 240,
            SlaStatementMinutes = 1440,
            SlaResolutionMinutes = 4320,
            CorrelationOrderJson = "[\"reference\", \"uetr\", \"endToEndId\"]",
            ParsingRegexJson = "{\"transactionRef\": \"^:61:(\\\\d{6})(\\\\d{4})?(C|D|RC|RD)([A-Z]{3})([\\\\d,]+)([A-Z]{4})(.*)$\", \"statementRef\": \"^:20:(.+)$\", \"accountId\": \"^:25:(.+)$\"}",
            EscalationMatrixJson = "{\"L1\": {\"role\": \"ops-fnb\", \"channels\": [\"teams\"], \"timeoutMinutes\": 60}, \"L2\": {\"role\": \"ops-senior\", \"channels\": [\"teams\", \"email\"], \"timeoutMinutes\": 120}, \"L3\": {\"role\": \"compliance\", \"channels\": [\"teams\", \"email\", \"sms\"], \"timeoutMinutes\": 240}, \"L4\": {\"role\": \"executive\", \"channels\": [\"teams\", \"email\", \"sms\", \"phone\"], \"timeoutMinutes\": null}}",
            CircuitBreakerEnabled = true,
            CircuitBreakerFailureThreshold = 5,
            CircuitBreakerRecoveryTimeoutSeconds = 60,
            CircuitBreakerState = "CLOSED",
            CircuitBreakerFailureCount = 0,
            MaxTransactionAmount = 100000000m,
            DailyLimit = 500000000m,
            SupportedCurrenciesJson = "[\"ZAR\", \"USD\", \"EUR\", \"GBP\"]",
            NotificationChannelsJson = "[\"teams\", \"email\"]",
            ContactEmail = "acbops@korenet.cloud",
            ContactPhone = "+27115551234",
            OperationsHoursJson = "{\"start\": \"08:00\", \"end\": \"17:00\", \"timezone\": \"Africa/Johannesburg\"}",
            HolidayCalendarJson = "{\"calendar\": \"ZA\", \"excludeWeekends\": true}",
            CreatedAt = DateTime.UtcNow,
            CreatedBy = "system"
        };
    }

    private static BankProfileEntity CreateAbsaProfile()
    {
        return new BankProfileEntity
        {
            Id = Guid.Parse("22222222-2222-2222-2222-222222222222"),
            BankCode = "ABSA",
            BankName = "Absa Bank",
            SwiftBic = "ABSAZAJJ",
            CountryCode = "ZA",
            FeedType = BankFeedTypes.MT940,
            FeedSource = BankFeedSources.SFTP,
            FeedEndpoint = "sftp.absa.co.za",
            FeedCredentialsKeyVaultRef = "absa-sftp-credentials",
            FeedPollingIntervalMinutes = 15,
            FeedTimezone = "Africa/Johannesburg",
            IsActive = true,
            SlaProviderAckMinutes = 15,
            SlaBankCreditMinutes = 240,
            SlaStatementMinutes = 1440,
            SlaResolutionMinutes = 4320,
            CorrelationOrderJson = "[\"uetr\", \"reference\", \"endToEndId\"]",
            ParsingRegexJson = "{\"transactionRef\": \"^:61:(\\\\d{6})(\\\\d{4})?(C|D|RC|RD)([A-Z]{3})([\\\\d,]+)([A-Z]{4})(.*)$\", \"statementRef\": \"^:20:(.+)$\", \"accountId\": \"^:25:(.+)$\"}",
            EscalationMatrixJson = "{\"L1\": {\"role\": \"ops-absa\", \"channels\": [\"teams\"], \"timeoutMinutes\": 60}, \"L2\": {\"role\": \"ops-senior\", \"channels\": [\"teams\", \"email\"], \"timeoutMinutes\": 120}, \"L3\": {\"role\": \"compliance\", \"channels\": [\"teams\", \"email\", \"sms\"], \"timeoutMinutes\": 240}, \"L4\": {\"role\": \"executive\", \"channels\": [\"teams\", \"email\", \"sms\", \"phone\"], \"timeoutMinutes\": null}}",
            CircuitBreakerEnabled = true,
            CircuitBreakerFailureThreshold = 5,
            CircuitBreakerRecoveryTimeoutSeconds = 60,
            CircuitBreakerState = "CLOSED",
            CircuitBreakerFailureCount = 0,
            MaxTransactionAmount = 100000000m,
            DailyLimit = 500000000m,
            SupportedCurrenciesJson = "[\"ZAR\", \"USD\", \"EUR\", \"GBP\"]",
            NotificationChannelsJson = "[\"teams\", \"email\"]",
            ContactEmail = "acbops@korenet.cloud",
            ContactPhone = "+27115552345",
            OperationsHoursJson = "{\"start\": \"08:00\", \"end\": \"17:00\", \"timezone\": \"Africa/Johannesburg\"}",
            HolidayCalendarJson = "{\"calendar\": \"ZA\", \"excludeWeekends\": true}",
            CreatedAt = DateTime.UtcNow,
            CreatedBy = "system"
        };
    }

    private static BankProfileEntity CreateNedbankProfile()
    {
        return new BankProfileEntity
        {
            Id = Guid.Parse("33333333-3333-3333-3333-333333333333"),
            BankCode = "NEDBANK",
            BankName = "Nedbank",
            SwiftBic = "NEDSZAJJ",
            CountryCode = "ZA",
            FeedType = BankFeedTypes.CAMT053,
            FeedSource = BankFeedSources.API,
            FeedEndpoint = "https://api.nedbank.co.za/v1/statements",
            FeedCredentialsKeyVaultRef = "nedbank-api-credentials",
            FeedPollingIntervalMinutes = 10,
            FeedTimezone = "Africa/Johannesburg",
            IsActive = true,
            SlaProviderAckMinutes = 10,
            SlaBankCreditMinutes = 180,
            SlaStatementMinutes = 720,
            SlaResolutionMinutes = 2880,
            CorrelationOrderJson = "[\"endToEndId\", \"uetr\", \"reference\"]",
            ParsingRegexJson = "{\"transactionRef\": \"//Ntry/NtryRef/text()\", \"statementRef\": \"//Stmt/Id/text()\", \"accountId\": \"//Acct/Id/IBAN/text()\"}",
            EscalationMatrixJson = "{\"L1\": {\"role\": \"ops-nedbank\", \"channels\": [\"teams\"], \"timeoutMinutes\": 45}, \"L2\": {\"role\": \"ops-senior\", \"channels\": [\"teams\", \"email\"], \"timeoutMinutes\": 90}, \"L3\": {\"role\": \"compliance\", \"channels\": [\"teams\", \"email\", \"sms\"], \"timeoutMinutes\": 180}, \"L4\": {\"role\": \"executive\", \"channels\": [\"teams\", \"email\", \"sms\", \"phone\"], \"timeoutMinutes\": null}}",
            CircuitBreakerEnabled = true,
            CircuitBreakerFailureThreshold = 3,
            CircuitBreakerRecoveryTimeoutSeconds = 45,
            CircuitBreakerState = "CLOSED",
            CircuitBreakerFailureCount = 0,
            MaxTransactionAmount = 150000000m,
            DailyLimit = 750000000m,
            SupportedCurrenciesJson = "[\"ZAR\", \"USD\", \"EUR\", \"GBP\", \"CHF\"]",
            NotificationChannelsJson = "[\"teams\", \"email\", \"sms\"]",
            ContactEmail = "acbops@korenet.cloud",
            ContactPhone = "+27115553456",
            OperationsHoursJson = "{\"start\": \"07:00\", \"end\": \"18:00\", \"timezone\": \"Africa/Johannesburg\"}",
            HolidayCalendarJson = "{\"calendar\": \"ZA\", \"excludeWeekends\": false}",
            CreatedAt = DateTime.UtcNow,
            CreatedBy = "system"
        };
    }

    private static BankProfileEntity CreateInvestecProfile()
    {
        return new BankProfileEntity
        {
            Id = Guid.Parse("44444444-4444-4444-4444-444444444444"),
            BankCode = "INVESTEC",
            BankName = "Investec Bank",
            SwiftBic = "IVESZAJJ",
            CountryCode = "ZA",
            FeedType = BankFeedTypes.CAMT052,
            FeedSource = BankFeedSources.API,
            FeedEndpoint = "https://api.investec.com/za/pb/v1/accounts/statements",
            FeedCredentialsKeyVaultRef = "investec-api-credentials",
            FeedPollingIntervalMinutes = 5,
            FeedTimezone = "Africa/Johannesburg",
            IsActive = true,
            SlaProviderAckMinutes = 5,
            SlaBankCreditMinutes = 120,
            SlaStatementMinutes = 360,
            SlaResolutionMinutes = 1440,
            CorrelationOrderJson = "[\"endToEndId\", \"reference\", \"uetr\"]",
            ParsingRegexJson = "{\"transactionRef\": \"//Rpt/Ntry/NtryRef/text()\", \"statementRef\": \"//Rpt/Id/text()\", \"accountId\": \"//Acct/Id/Othr/Id/text()\"}",
            EscalationMatrixJson = "{\"L1\": {\"role\": \"ops-investec\", \"channels\": [\"teams\", \"email\"], \"timeoutMinutes\": 30}, \"L2\": {\"role\": \"ops-senior\", \"channels\": [\"teams\", \"email\", \"sms\"], \"timeoutMinutes\": 60}, \"L3\": {\"role\": \"compliance\", \"channels\": [\"teams\", \"email\", \"sms\"], \"timeoutMinutes\": 120}, \"L4\": {\"role\": \"executive\", \"channels\": [\"teams\", \"email\", \"sms\", \"phone\"], \"timeoutMinutes\": null}}",
            CircuitBreakerEnabled = true,
            CircuitBreakerFailureThreshold = 3,
            CircuitBreakerRecoveryTimeoutSeconds = 30,
            CircuitBreakerState = "CLOSED",
            CircuitBreakerFailureCount = 0,
            MaxTransactionAmount = 200000000m,
            DailyLimit = 1000000000m,
            SupportedCurrenciesJson = "[\"ZAR\", \"USD\", \"EUR\", \"GBP\", \"CHF\", \"AUD\"]",
            NotificationChannelsJson = "[\"teams\", \"email\", \"sms\"]",
            ContactEmail = "acbops@korenet.cloud",
            ContactPhone = "+27115554567",
            OperationsHoursJson = "{\"start\": \"06:00\", \"end\": \"20:00\", \"timezone\": \"Africa/Johannesburg\"}",
            HolidayCalendarJson = "{\"calendar\": \"ZA\", \"excludeWeekends\": false}",
            CreatedAt = DateTime.UtcNow,
            CreatedBy = "system"
        };
    }
}
