using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading.Tasks;

namespace MLG.AnomalyHunt.Module.Tests
{
    /// <summary>
    /// Synthetic test fixtures for each bank format
    /// Generates sample data for testing ingestion adapters
    /// </summary>
    public static class SyntheticFixtures
    {
        public static string GenerateABSACSVStatement()
        {
            var sb = new StringBuilder();
            sb.AppendLine("Date,Description,Amount,Balance,Reference");
            sb.AppendLine("2025-12-01,IOLTA TRUST DEPOSIT,100000.00,500000.00,UETR:550e8400-e29b-41d4-a716-446655440001");
            sb.AppendLine("2025-12-02,WIRE TRANSFER IN,250000.00,750000.00,MT103:REF123456789");
            sb.AppendLine("2025-12-03,SETTLEMENT FUNDS,-50000.00,700000.00,TXN:ABSA-2025-001");
            sb.AppendLine("2025-12-04,CLIENT ESCROW DEPOSIT,75000.00,775000.00,UETR:550e8400-e29b-41d4-a716-446655440002");
            sb.AppendLine("2025-12-05,RETURN - INSUFFICIENT FUNDS,-100000.00,675000.00,RTN:R01");
            return sb.ToString();
        }

        public static string GenerateFNBCSVStatement()
        {
            var sb = new StringBuilder();
            sb.AppendLine("Transaction Date,Value Date,Description,Debit,Credit,Balance,Reference Number");
            sb.AppendLine("01/12/2025,01/12/2025,TRUST ACCOUNT CREDIT,,150000.00,650000.00,FNB-TXN-001");
            sb.AppendLine("02/12/2025,02/12/2025,SWIFT TRANSFER IN,,500000.00,1150000.00,UETR:550e8400-e29b-41d4-a716-446655440003");
            sb.AppendLine("03/12/2025,03/12/2025,ATTORNEY FEES,25000.00,,1125000.00,FNB-TXN-002");
            sb.AppendLine("04/12/2025,04/12/2025,SETTLEMENT PAYMENT,,200000.00,1325000.00,MT103:REF987654321");
            sb.AppendLine("05/12/2025,05/12/2025,REVERSAL - COMPLIANCE HOLD,200000.00,,1125000.00,REV:COMPLIANCE");
            return sb.ToString();
        }

        public static string GenerateCapitecCSVStatement()
        {
            var sb = new StringBuilder();
            sb.AppendLine("Date,Type,Amount,Description,Reference,Status");
            sb.AppendLine("2025-12-01,Credit,80000.00,IOLTA DEPOSIT,CAP-001,POSTED");
            sb.AppendLine("2025-12-02,Credit,120000.00,WIRE TRANSFER,UETR:550e8400-e29b-41d4-a716-446655440004,POSTED");
            sb.AppendLine("2025-12-03,Debit,30000.00,DISBURSEMENT,CAP-002,POSTED");
            sb.AppendLine("2025-12-04,Credit,95000.00,CLIENT FUNDS,CAP-003,PENDING");
            sb.AppendLine("2025-12-05,Reversal,95000.00,RETURN - ACCOUNT CLOSED,RTN:R02,RETURNED");
            return sb.ToString();
        }

        public static string GenerateBOACSVStatement()
        {
            var sb = new StringBuilder();
            sb.AppendLine("Posted Date,Effective Date,Description,Amount,Running Balance,Check Number,Reference");
            sb.AppendLine("12/01/2025,12/01/2025,WIRE TRANSFER CREDIT,500000.00,2500000.00,,IMAD:20251201BOA1234567890");
            sb.AppendLine("12/02/2025,12/02/2025,ACH CREDIT,75000.00,2575000.00,,TRACE:123456789012345");
            sb.AppendLine("12/03/2025,12/03/2025,TRUST ACCOUNT DEPOSIT,250000.00,2825000.00,,UETR:550e8400-e29b-41d4-a716-446655440005");
            sb.AppendLine("12/04/2025,12/04/2025,WIRE TRANSFER DEBIT,-100000.00,2725000.00,,OMAD:20251204BOA0987654321");
            sb.AppendLine("12/05/2025,12/05/2025,ACH RETURN,-75000.00,2650000.00,,RTN:R03");
            return sb.ToString();
        }

        public static string GenerateCircleOneCSVStatement()
        {
            var sb = new StringBuilder();
            sb.AppendLine("Trans Date,Post Date,Description,Withdrawals,Deposits,Balance,Ref#");
            sb.AppendLine("12/01/25,12/01/25,INCOMING WIRE,,100000.00,350000.00,WIRE-001");
            sb.AppendLine("12/02/25,12/02/25,ACH DEPOSIT,,45000.00,395000.00,ACH:987654321098765");
            sb.AppendLine("12/03/25,12/03/25,TRUST DEPOSIT,,80000.00,475000.00,TRUST-001");
            sb.AppendLine("12/04/25,12/04/25,WIRE OUT,50000.00,,425000.00,WIRE-002");
            sb.AppendLine("12/05/25,12/05/25,ACH RETURN,45000.00,,380000.00,RTN:R04");
            return sb.ToString();
        }

        public static string GenerateSwiftGpiJsonEvents()
        {
            return @"[
  {
    ""uetr"": ""550e8400-e29b-41d4-a716-446655440001"",
    ""status"": ""ACCC"",
    ""timestamp"": ""2025-12-01T10:30:00Z"",
    ""amount"": 100000.00,
    ""currency"": ""ZAR"",
    ""sender_bic"": ""ABSAZAJJ"",
    ""receiver_bic"": ""FIRNZAJJ"",
    ""message_type"": ""MT103""
  },
  {
    ""uetr"": ""550e8400-e29b-41d4-a716-446655440002"",
    ""status"": ""ACSP"",
    ""timestamp"": ""2025-12-02T14:45:00Z"",
    ""amount"": 250000.00,
    ""currency"": ""ZAR"",
    ""sender_bic"": ""FIRNZAJJ"",
    ""receiver_bic"": ""CABORWRW"",
    ""message_type"": ""MT103""
  },
  {
    ""uetr"": ""550e8400-e29b-41d4-a716-446655440003"",
    ""status"": ""RJCT"",
    ""timestamp"": ""2025-12-03T09:15:00Z"",
    ""amount"": 75000.00,
    ""currency"": ""ZAR"",
    ""sender_bic"": ""ABSAZAJJ"",
    ""receiver_bic"": ""FIRNZAJJ"",
    ""reject_code"": ""AC04"",
    ""reject_reason"": ""Account closed"",
    ""message_type"": ""MT103""
  },
  {
    ""uetr"": ""550e8400-e29b-41d4-a716-446655440004"",
    ""status"": ""ACCC"",
    ""timestamp"": ""2025-12-04T11:00:00Z"",
    ""amount"": 500000.00,
    ""currency"": ""USD"",
    ""sender_bic"": ""BABORWRW"",
    ""receiver_bic"": ""BOFAUS3N"",
    ""message_type"": ""MT103""
  },
  {
    ""uetr"": ""550e8400-e29b-41d4-a716-446655440004"",
    ""status"": ""RJCT"",
    ""timestamp"": ""2025-12-05T16:30:00Z"",
    ""amount"": 500000.00,
    ""currency"": ""USD"",
    ""sender_bic"": ""BABORWRW"",
    ""receiver_bic"": ""BOFAUS3N"",
    ""reject_code"": ""NARR"",
    ""reject_reason"": ""Beneficiary details incorrect"",
    ""message_type"": ""MT103""
  }
]";
        }

        public static string GenerateFedwireJsonEvents()
        {
            return @"[
  {
    ""imad"": ""20251201BOA1234567890"",
    ""omad"": ""20251201CIR0987654321"",
    ""timestamp"": ""2025-12-01T15:00:00Z"",
    ""amount"": 500000.00,
    ""status"": ""COMPLETED"",
    ""sender_routing"": ""026009593"",
    ""receiver_routing"": ""021000021"",
    ""beneficiary_name"": ""MEDIA LAW GROUP"",
    ""beneficiary_account"": ""****1234""
  },
  {
    ""imad"": ""20251202BOA2345678901"",
    ""omad"": ""20251202CIR1098765432"",
    ""timestamp"": ""2025-12-02T10:30:00Z"",
    ""amount"": 250000.00,
    ""status"": ""CREDITED"",
    ""sender_routing"": ""021000021"",
    ""receiver_routing"": ""026009593"",
    ""beneficiary_name"": ""MLG TRUST ACCOUNT"",
    ""beneficiary_account"": ""****5678""
  },
  {
    ""imad"": ""20251203BOA3456789012"",
    ""omad"": ""20251203CIR2109876543"",
    ""timestamp"": ""2025-12-03T14:15:00Z"",
    ""amount"": 100000.00,
    ""status"": ""REJECTED"",
    ""sender_routing"": ""026009593"",
    ""receiver_routing"": ""021000021"",
    ""reject_code"": ""E01"",
    ""reject_reason"": ""Invalid account number""
  }
]";
        }

        public static string GenerateACHJsonReturns()
        {
            return @"{
  ""returns"": [
    {
      ""original_trace_number"": ""123456789012345"",
      ""return_code"": ""R01"",
      ""return_reason"": ""Insufficient Funds"",
      ""return_date"": ""2025-12-05T00:00:00Z"",
      ""original_amount"": 75000.00,
      ""original_effective_date"": ""2025-12-02T00:00:00Z""
    },
    {
      ""original_trace_number"": ""234567890123456"",
      ""return_code"": ""R02"",
      ""return_reason"": ""Account Closed"",
      ""return_date"": ""2025-12-06T00:00:00Z"",
      ""original_amount"": 45000.00,
      ""original_effective_date"": ""2025-12-03T00:00:00Z""
    },
    {
      ""original_trace_number"": ""345678901234567"",
      ""return_code"": ""R03"",
      ""return_reason"": ""No Account/Unable to Locate Account"",
      ""return_date"": ""2025-12-07T00:00:00Z"",
      ""original_amount"": 30000.00,
      ""original_effective_date"": ""2025-12-04T00:00:00Z""
    }
  ]
}";
        }

        public static string GenerateNACHAFile()
        {
            var sb = new StringBuilder();
            sb.AppendLine("101 026009593 0210000211912011200A094101BANK OF AMERICA        CIRCLE ONE CU          ");
            sb.AppendLine("5200MEDIA LAW GROUP                     1234567890PPDPAYROLL   251201251201   1026009590000001");
            sb.AppendLine("622021000021123456789012345670000750000123456789      JOHN DOE                0026009590000001");
            sb.AppendLine("622021000021234567890123456780000450000234567890      JANE SMITH              0026009590000002");
            sb.AppendLine("799R01021000021123456789012345670000750000123456789      JOHN DOE                0026009590000003");
            sb.AppendLine("820000000300063000063000001200000000000000001234567890                         026009590000001");
            sb.AppendLine("9000001000001000000030006300006300000120000000000000                                          ");
            return sb.ToString();
        }

        public static string GenerateKoreNetEventsJson()
        {
            return @"{
  ""events"": [
    {
      ""event_type"": ""KOREPULSE_CREDIT_RECEIVED"",
      ""kore_id"": ""KORE-TXN-120125S/1234-5678"",
      ""uetr"": ""550e8400-e29b-41d4-a716-446655440001"",
      ""vault_id"": ""VAULT-MLG-001"",
      ""timestamp"": ""2025-12-01T10:35:00Z"",
      ""amount"": 100000.00,
      ""currency"": ""ZAR""
    },
    {
      ""event_type"": ""KORETREASURY_SETTLEMENT_POSTED"",
      ""kore_id"": ""KORE-TXN-120225S/2345-6789"",
      ""vault_id"": ""VAULT-MLG-002"",
      ""timestamp"": ""2025-12-02T14:50:00Z"",
      ""amount"": 250000.00,
      ""currency"": ""ZAR""
    },
    {
      ""event_type"": ""KORELEDGER_REJECTION_RECORDED"",
      ""kore_id"": ""KORE-TXN-120325S/3456-7890"",
      ""uetr"": ""550e8400-e29b-41d4-a716-446655440003"",
      ""vault_id"": ""VAULT-MLG-001"",
      ""timestamp"": ""2025-12-03T09:20:00Z"",
      ""amount"": 75000.00,
      ""currency"": ""ZAR"",
      ""reject_code"": ""AC04"",
      ""reject_reason"": ""Account closed""
    },
    {
      ""event_type"": ""KOREPULSE_NOTIFICATION_SENT"",
      ""kore_id"": ""KORE-TXN-120125S/1234-5678"",
      ""timestamp"": ""2025-12-01T10:40:00Z"",
      ""channel"": ""EMAIL"",
      ""notify_type"": ""CREDIT""
    }
  ]
}";
        }

        public static async Task WriteFixturesToDirectoryAsync(string basePath)
        {
            Directory.CreateDirectory(basePath);

            var absaPath = Path.Combine(basePath, "absa");
            Directory.CreateDirectory(absaPath);
            await File.WriteAllTextAsync(Path.Combine(absaPath, "statement_202512.csv"), GenerateABSACSVStatement());

            var fnbPath = Path.Combine(basePath, "fnb");
            Directory.CreateDirectory(fnbPath);
            await File.WriteAllTextAsync(Path.Combine(fnbPath, "statement_202512.csv"), GenerateFNBCSVStatement());

            var capitecPath = Path.Combine(basePath, "capitec");
            Directory.CreateDirectory(capitecPath);
            await File.WriteAllTextAsync(Path.Combine(capitecPath, "statement_202512.csv"), GenerateCapitecCSVStatement());

            var boaPath = Path.Combine(basePath, "boa");
            Directory.CreateDirectory(boaPath);
            await File.WriteAllTextAsync(Path.Combine(boaPath, "statement_202512.csv"), GenerateBOACSVStatement());

            var circleOnePath = Path.Combine(basePath, "circle_one");
            Directory.CreateDirectory(circleOnePath);
            await File.WriteAllTextAsync(Path.Combine(circleOnePath, "statement_202512.csv"), GenerateCircleOneCSVStatement());

            var swiftPath = Path.Combine(basePath, "swift_gpi");
            Directory.CreateDirectory(swiftPath);
            await File.WriteAllTextAsync(Path.Combine(swiftPath, "gpi_events_202512.json"), GenerateSwiftGpiJsonEvents());

            var fedwirePath = Path.Combine(basePath, "fedwire");
            Directory.CreateDirectory(fedwirePath);
            await File.WriteAllTextAsync(Path.Combine(fedwirePath, "fedwire_events_202512.json"), GenerateFedwireJsonEvents());

            var achPath = Path.Combine(basePath, "ach");
            Directory.CreateDirectory(achPath);
            await File.WriteAllTextAsync(Path.Combine(achPath, "ach_returns_202512.json"), GenerateACHJsonReturns());
            await File.WriteAllTextAsync(Path.Combine(achPath, "nacha_file_202512.ach"), GenerateNACHAFile());

            var korenetPath = Path.Combine(basePath, "korenet");
            Directory.CreateDirectory(korenetPath);
            await File.WriteAllTextAsync(Path.Combine(korenetPath, "korenet_events_202512.json"), GenerateKoreNetEventsJson());
        }
    }
}
