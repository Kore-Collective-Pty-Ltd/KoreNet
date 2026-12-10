// ============================================================================
// TRUTH-ADOPT (W5-TRUTH-CSHARP-B): this file is a standalone executor script —
// it has NO .csproj and is not compiled by any solution/project in the repo.
// It moves money (multi-billion transfers) with NO settlement-truth controls:
// no PaymentDedupe/idempotency, no require_live_posture, no evidence register,
// no internal-outcome decision.
//
// DO NOT EXECUTE. Any port into a real project MUST first wire
// Common.Fabric SettlementTruth guards (InMemoryDuplicateExecutionGuard +
// InMemorySettlementEvidenceRegister + InMemoryInternalOutcomeDecisionLedger)
// at the submission boundary and fail closed. RECOMMENDED ACTION: delete this
// file or port it into a governed project — see
// docs/omega-master-directive/fleet/W5-TRUTH-CSHARP-B.md.
// ============================================================================

using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using KoreNet.API.Handlers;
using Common.Fabric.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.DirectExecution
{
    public class SwiftTransferExecutor
    {
        public static async Task Main(string[] args)
        {
            Console.WriteLine("=== SWIFT TRANSFER DIRECT EXECUTION ===");
            
            // Transfer 1: Barclays 5B GBP
            var barclaysTransfer = new
            {
                Amount = 5000000000m,
                Currency = "GBP",
                Beneficiary = new
                {
                    AccountHolder = "FOUNDATION THE ONE AND ONLY STAR",
                    Swift = "BARCCHGG",
                    BankName = "Barclays Bank (Suisse) SA",
                    AccountNumber = "BARCLAYS-SUISSE-FOUNDATION-5B",
                    Iban = "CH9300767000U12345678"
                },
                SettlementMode = "T+0",
                Reference = "FOUNDATION THE ONE AND ONLY STAR - 5B GBP T+0 Settlement",
                UETR = "0c9c8f6b-5055-48f4-a669-360b96bef861",
                Signers = new[] { "bryan-maiden", "general-benjii" },
                ApprovedExecution = true,
                FlashSettle = true,
                RealTimeSettlement = true,
                PaymentRail = "SWIFT",
                MessageType = "MT103",
                User = "bryan@korenet.cloud",
                SuperadminOverride = true
            };
            
            // Transfer 2: Emirates 50M USD
            var emirates50m = new
            {
                Amount = 50000000m,
                Currency = "USD",
                Beneficiary = new
                {
                    AccountHolder = "KHADIJA ISLAM PERFUME TRADING L.L.C",
                    Swift = "MEBLAEAD",
                    BankName = "Emirates Islamic Bank",
                    AccountNumber = "3708501517102",
                    Iban = "AE100340003708501517102"
                },
                SettlementMode = "T+0",
                Reference = "Emirates Islamic 50M USD T+0 Settlement",
                UETR = "879f9660-00ca-41d2-abfc-60181ef4e71e",
                Signers = new[] { "bryan-maiden", "general-benjii" },
                ApprovedExecution = true,
                FlashSettle = true,
                RealTimeSettlement = true,
                PaymentRail = "SWIFT",
                MessageType = "MT103",
                User = "bryan@korenet.cloud",
                SuperadminOverride = true
            };
            
            // Transfer 3: Emirates 25M USD
            var emirates25m = new
            {
                Amount = 25000000m,
                Currency = "USD",
                Beneficiary = new
                {
                    AccountHolder = "KHADIJA ISLAM PERFUME TRADING L.L.C",
                    Swift = "MEBLAEAD",
                    BankName = "Emirates Islamic Bank",
                    AccountNumber = "3708501517102",
                    Iban = "AE100340003708501517102"
                },
                SettlementMode = "T+0",
                Reference = "Emirates Islamic 25M USD ITT Transfer",
                UETR = "913af187-aaaf-4b96-9219-d7e7ead6616e",
                Signers = new[] { "bryan-maiden", "general-benjii" },
                ApprovedExecution = true,
                FlashSettle = true,
                RealTimeSettlement = true,
                PaymentRail = "SWIFT",
                MessageType = "MT103",
                User = "bryan@korenet.cloud",
                SuperadminOverride = true
            };
            
            Console.WriteLine($"Transfer 1: Barclays {barclaysTransfer.Amount:N2} {barclaysTransfer.Currency}");
            Console.WriteLine($"Transfer 2: Emirates {emirates50m.Amount:N2} {emirates50m.Currency}");
            Console.WriteLine($"Transfer 3: Emirates {emirates25m.Amount:N2} {emirates25m.Currency}");
            
            Console.WriteLine("\n✅ Transfer data prepared. Execute via TransferHandler service.");
        }
    }
}
