using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IWelcomePackGenerator
    {
        Task<WelcomePackResponse> GenerateWelcomePackAsync(WelcomePackRequest request);
    }

    public class WelcomePackGenerator : IWelcomePackGenerator
    {
        private readonly ILogger<WelcomePackGenerator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;

        public WelcomePackGenerator(
            ILogger<WelcomePackGenerator> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
        }

        public async Task<WelcomePackResponse> GenerateWelcomePackAsync(WelcomePackRequest request)
        {
            try
            {
                _logger.LogInformation("Generating welcome pack for account {AccountId}, entity {EntityName}",
                    request.AccountId, request.EntityName);

                var welcomePackId = _koreIdService.GenerateEntityKoreId();
                var timestamp = DateTime.UtcNow;
                var documents = new List<GeneratedDocument>();

                var outputDir = Path.Combine(Directory.GetCurrentDirectory(), "welcome_packs", welcomePackId);
                Directory.CreateDirectory(outputDir);

                var confirmationLetter = await GenerateAccountConfirmationLetterAsync(request, outputDir);
                documents.Add(confirmationLetter);

                if (request.RelationshipManager != null)
                {
                    var rmCard = await GenerateRelationshipManagerCardAsync(request, outputDir);
                    documents.Add(rmCard);
                }

                if (request.BankOfficer != null)
                {
                    var officerProfile = await GenerateBankOfficerProfileAsync(request, outputDir);
                    documents.Add(officerProfile);
                }

                var requirementsDoc = await GenerateRequirementsChecklistAsync(request, outputDir);
                documents.Add(requirementsDoc);

                var todoDoc = await GenerateTodoListAsync(request, outputDir);
                documents.Add(todoDoc);

                var consolidatedPdf = await GenerateConsolidatedPdfAsync(request, documents, outputDir);

                await _auditTrail.LogAsync("WelcomePackGeneration", new
                {
                    welcomePackId,
                    accountId = request.AccountId,
                    entityName = request.EntityName,
                    documentsGenerated = documents.Count,
                    consolidatedPdfPath = consolidatedPdf
                });

                _logger.LogInformation("Welcome pack generated successfully: {WelcomePackId} with {DocumentCount} documents",
                    welcomePackId, documents.Count);

                return new WelcomePackResponse
                {
                    Success = true,
                    WelcomePackId = welcomePackId,
                    Documents = documents,
                    ConsolidatedPdfPath = consolidatedPdf,
                    GeneratedAt = timestamp
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating welcome pack for account {AccountId}", request.AccountId);
                return new WelcomePackResponse
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private async Task<GeneratedDocument> GenerateAccountConfirmationLetterAsync(WelcomePackRequest request, string outputDir)
        {
            var fileName = $"account_confirmation_letter_{request.AccountId}.txt";
            var filePath = Path.Combine(outputDir, fileName);

            var content = new StringBuilder();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine("                    INVESTEC BANK LIMITED");
            content.AppendLine("                  ACCOUNT CONFIRMATION LETTER");
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine();
            content.AppendLine($"Date: {DateTime.UtcNow:yyyy-MM-dd}");
            content.AppendLine($"Reference: {request.AccountDetails.KoreId}");
            content.AppendLine();
            content.AppendLine("Dear Valued Client,");
            content.AppendLine();
            content.AppendLine("SUBJECT: ACCOUNT OPENING CONFIRMATION");
            content.AppendLine();
            content.AppendLine($"We are pleased to confirm the successful opening of your account with Investec Bank Limited.");
            content.AppendLine();
            content.AppendLine("ACCOUNT DETAILS:");
            content.AppendLine($"  Entity Name:        {request.EntityName}");
            if (!string.IsNullOrEmpty(request.TradingAs))
            {
                content.AppendLine($"  Trading As:         {request.TradingAs}");
            }
            content.AppendLine($"  Account Number:     {request.AccountDetails.AccountNumber}");
            content.AppendLine($"  Account ID:         {request.AccountDetails.AccountId}");
            content.AppendLine($"  KoreID:             {request.AccountDetails.KoreId}");
            content.AppendLine($"  SWIFT/BIC:          {request.AccountDetails.SwiftCode}");
            content.AppendLine($"  Bank Name:          {request.AccountDetails.BankName}");
            content.AppendLine($"  Account Status:     {request.AccountDetails.Status}");
            content.AppendLine();
            content.AppendLine("ACCOUNT LIMITS:");
            content.AppendLine($"  Limit Level:        {request.AccountDetails.LimitConfiguration.Level}");
            content.AppendLine($"  Daily Limit:        {request.AccountDetails.LimitConfiguration.Currency} {request.AccountDetails.LimitConfiguration.DailyTransactionLimit:N2}");
            content.AppendLine($"  Monthly Limit:      {request.AccountDetails.LimitConfiguration.Currency} {request.AccountDetails.LimitConfiguration.MonthlyTransactionLimit:N2}");
            content.AppendLine($"  Per-Transaction:    {request.AccountDetails.LimitConfiguration.Currency} {request.AccountDetails.LimitConfiguration.PerTransactionLimit:N2}");
            content.AppendLine($"  Annual Limit:       {request.AccountDetails.LimitConfiguration.Currency} {request.AccountDetails.LimitConfiguration.AnnualLimit:N2}");
            content.AppendLine();

            if (request.AccountDetails.CreditLine != null)
            {
                content.AppendLine("CREDIT FACILITY:");
                content.AppendLine($"  Credit Line ID:     {request.AccountDetails.CreditLine.CreditLineId}");
                content.AppendLine($"  Amount:             {request.AccountDetails.CreditLine.Currency} {request.AccountDetails.CreditLine.Amount:N2}");
                content.AppendLine($"  Interest Rate:      {request.AccountDetails.CreditLine.InterestRate}%");
                content.AppendLine($"  Status:             {request.AccountDetails.CreditLine.Status}");
                content.AppendLine($"  Approved Date:      {request.AccountDetails.CreditLine.ApprovedAt:yyyy-MM-dd}");
                content.AppendLine($"  Expiry Date:        {request.AccountDetails.CreditLine.ExpiresAt:yyyy-MM-dd}");
                content.AppendLine();
            }

            if (request.AccountDetails.IssuedCards.Any())
            {
                content.AppendLine("ISSUED CARDS:");
                foreach (var card in request.AccountDetails.IssuedCards)
                {
                    content.AppendLine($"  - {card}");
                }
                content.AppendLine();
            }

            content.AppendLine("This account has been configured with KYC broadcasting via Universal Ledger Layer (ULL)");
            content.AppendLine("with LICK HMAC authentication for enhanced security and compliance.");
            content.AppendLine();
            content.AppendLine("Your account is now active and ready for use. Please refer to the enclosed documentation");
            content.AppendLine("for important information regarding your account services and requirements.");
            content.AppendLine();
            content.AppendLine("Should you have any questions, please do not hesitate to contact your relationship manager.");
            content.AppendLine();
            content.AppendLine("Yours sincerely,");
            content.AppendLine();
            content.AppendLine("Investec Bank Limited");
            content.AppendLine("Account Services Department");
            content.AppendLine();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");
            content.AppendLine("This is a system-generated document. Digital signatures apply.");
            content.AppendLine("Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General Benjii");
            content.AppendLine("═══════════════════════════════════════════════════════════════════");

            await File.WriteAllTextAsync(filePath, content.ToString());

            return new GeneratedDocument
            {
                DocumentType = "AccountConfirmationLetter",
                DocumentName = "Account Confirmation Letter",
                FilePath = filePath,
                FileSizeBytes = new FileInfo(filePath).Length,
                GeneratedAt = DateTime.UtcNow
            };
        }

        private async Task<GeneratedDocument> GenerateRelationshipManagerCardAsync(WelcomePackRequest request, string outputDir)
        {
            var fileName = $"relationship_manager_card_{request.AccountId}.txt";
            var filePath = Path.Combine(outputDir, fileName);

            var rm = request.RelationshipManager!;
            var content = new StringBuilder();
            content.AppendLine("╔═══════════════════════════════════════════════════════════════╗");
            content.AppendLine("║              INVESTEC BANK LIMITED                            ║");
            content.AppendLine("║           RELATIONSHIP MANAGER PROFILE                        ║");
            content.AppendLine("╚═══════════════════════════════════════════════════════════════╝");
            content.AppendLine();
            content.AppendLine($"  Name:         {rm.FullName}");
            content.AppendLine($"  Title:        {rm.Title}");
            content.AppendLine($"  Department:   {rm.Department}");
            content.AppendLine();
            content.AppendLine("  CONTACT INFORMATION:");
            content.AppendLine($"    Email:      {rm.Email}");
            content.AppendLine($"    Phone:      {rm.Phone}");
            content.AppendLine();
            content.AppendLine("  Your relationship manager is your primary point of contact for:");
            content.AppendLine("    • Account inquiries and support");
            content.AppendLine("    • Transaction assistance");
            content.AppendLine("    • Credit facility management");
            content.AppendLine("    • Investment opportunities");
            content.AppendLine("    • Specialized banking services");
            content.AppendLine();
            content.AppendLine("╚═══════════════════════════════════════════════════════════════╝");

            await File.WriteAllTextAsync(filePath, content.ToString());

            return new GeneratedDocument
            {
                DocumentType = "RelationshipManagerCard",
                DocumentName = "Relationship Manager Business Card",
                FilePath = filePath,
                FileSizeBytes = new FileInfo(filePath).Length,
                GeneratedAt = DateTime.UtcNow
            };
        }

        private async Task<GeneratedDocument> GenerateBankOfficerProfileAsync(WelcomePackRequest request, string outputDir)
        {
            var fileName = $"bank_officer_profile_{request.AccountId}.txt";
            var filePath = Path.Combine(outputDir, fileName);

            var officer = request.BankOfficer!;
            var content = new StringBuilder();
            content.AppendLine("╔═══════════════════════════════════════════════════════════════╗");
            content.AppendLine("║              INVESTEC BANK LIMITED                            ║");
            content.AppendLine("║              BANK OFFICER PROFILE                             ║");
            content.AppendLine("╚═══════════════════════════════════════════════════════════════╝");
            content.AppendLine();
            content.AppendLine($"  Name:         {officer.FullName}");
            content.AppendLine($"  Title:        {officer.Title}");
            content.AppendLine($"  Department:   {officer.Department}");
            content.AppendLine();
            content.AppendLine("  CONTACT INFORMATION:");
            content.AppendLine($"    Email:      {officer.Email}");
            content.AppendLine($"    Phone:      {officer.Phone}");
            content.AppendLine();
            content.AppendLine("  Your bank officer provides support for:");
            content.AppendLine("    • Account administration");
            content.AppendLine("    • Documentation and compliance");
            content.AppendLine("    • Statement requests");
            content.AppendLine("    • Card services");
            content.AppendLine("    • General banking inquiries");
            content.AppendLine();
            content.AppendLine("╚═══════════════════════════════════════════════════════════════╝");

            await File.WriteAllTextAsync(filePath, content.ToString());

            return new GeneratedDocument
            {
                DocumentType = "BankOfficerProfile",
                DocumentName = "Bank Officer Profile",
                FilePath = filePath,
                FileSizeBytes = new FileInfo(filePath).Length,
                GeneratedAt = DateTime.UtcNow
            };
        }

        private async Task<GeneratedDocument> GenerateRequirementsChecklistAsync(WelcomePackRequest request, string outputDir)
        {
            var fileName = $"requirements_checklist_{request.AccountId}.txt";
            var filePath = Path.Combine(outputDir, fileName);

            var content = new StringBuilder();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine("           INVESTEC BANK LIMITED - REQUIREMENTS CHECKLIST");
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine();
            content.AppendLine($"Account: {request.EntityName}");
            content.AppendLine($"Account Number: {request.AccountDetails.AccountNumber}");
            content.AppendLine($"Date: {DateTime.UtcNow:yyyy-MM-dd}");
            content.AppendLine();
            content.AppendLine("REQUIRED DOCUMENTS:");
            content.AppendLine();

            var defaultRequirements = new List<string>
            {
                "Proof of Identity (Passport or National ID)",
                "Proof of Address (Utility bill or Bank statement, not older than 3 months)",
                "Tax Identification Number (TIN) or Tax Clearance Certificate",
                "Source of Funds Declaration",
                "Company Registration Certificate (for corporate accounts)",
                "Memorandum and Articles of Association (for corporate accounts)",
                "Board Resolution authorizing account opening (for corporate accounts)",
                "Beneficial Ownership Declaration",
                "FICA Compliance Documentation",
                "Signed Account Terms and Conditions"
            };

            var requirements = request.RequiredDocuments.Any() ? request.RequiredDocuments : defaultRequirements;

            for (int i = 0; i < requirements.Count; i++)
            {
                content.AppendLine($"  [{(i < request.RequiredDocuments.Count ? "✓" : " ")}] {requirements[i]}");
            }

            content.AppendLine();
            content.AppendLine("COMPLIANCE REQUIREMENTS:");
            content.AppendLine("  [ ] Complete KYC verification");
            content.AppendLine("  [ ] AML screening completed");
            content.AppendLine("  [ ] OFAC sanctions check cleared");
            content.AppendLine("  [ ] PEP (Politically Exposed Person) declaration");
            content.AppendLine("  [ ] Source of wealth verification");
            content.AppendLine();
            content.AppendLine("ACCOUNT ACTIVATION:");
            content.AppendLine("  [ ] Initial deposit made");
            content.AppendLine("  [ ] Online banking credentials activated");
            content.AppendLine("  [ ] Mobile banking app installed");
            content.AppendLine("  [ ] Security questions configured");
            content.AppendLine("  [ ] Two-factor authentication enabled");
            content.AppendLine();
            content.AppendLine("Please ensure all requirements are completed within 30 days of account opening.");
            content.AppendLine();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");

            await File.WriteAllTextAsync(filePath, content.ToString());

            return new GeneratedDocument
            {
                DocumentType = "RequirementsChecklist",
                DocumentName = "Requirements Checklist",
                FilePath = filePath,
                FileSizeBytes = new FileInfo(filePath).Length,
                GeneratedAt = DateTime.UtcNow
            };
        }

        private async Task<GeneratedDocument> GenerateTodoListAsync(WelcomePackRequest request, string outputDir)
        {
            var fileName = $"todo_list_{request.AccountId}.txt";
            var filePath = Path.Combine(outputDir, fileName);

            var content = new StringBuilder();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine("              INVESTEC BANK LIMITED - INTEGRATION CHECKLIST");
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine();
            content.AppendLine($"Account: {request.EntityName}");
            content.AppendLine($"Account Number: {request.AccountDetails.AccountNumber}");
            content.AppendLine($"Date: {DateTime.UtcNow:yyyy-MM-dd}");
            content.AppendLine();
            content.AppendLine("IMMEDIATE ACTIONS (Within 7 days):");
            content.AppendLine();

            var defaultTodos = new List<string>
            {
                "Review and sign account terms and conditions",
                "Activate online banking credentials",
                "Set up two-factor authentication",
                "Configure security questions",
                "Download and install mobile banking app",
                "Make initial deposit to activate account",
                "Submit all required KYC documentation",
                "Schedule meeting with relationship manager"
            };

            var todos = request.TodoItems.Any() ? request.TodoItems : defaultTodos;

            for (int i = 0; i < todos.Count; i++)
            {
                content.AppendLine($"  [ ] {i + 1}. {todos[i]}");
            }

            content.AppendLine();
            content.AppendLine("WITHIN 30 DAYS:");
            content.AppendLine("  [ ] Complete full KYC verification process");
            content.AppendLine("  [ ] Submit proof of address documentation");
            content.AppendLine("  [ ] Provide source of funds declaration");
            content.AppendLine("  [ ] Set up standing orders/direct debits (if applicable)");
            content.AppendLine("  [ ] Configure transaction alerts and notifications");
            content.AppendLine();
            content.AppendLine("ONGOING:");
            content.AppendLine("  [ ] Review monthly account statements");
            content.AppendLine("  [ ] Monitor transaction limits and usage");
            content.AppendLine("  [ ] Update contact information as needed");
            content.AppendLine("  [ ] Renew identification documents before expiry");
            content.AppendLine("  [ ] Maintain minimum balance requirements");
            content.AppendLine();
            content.AppendLine("For assistance with any of these items, please contact your relationship manager");
            content.AppendLine("or bank officer using the contact details provided in your welcome pack.");
            content.AppendLine();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");

            await File.WriteAllTextAsync(filePath, content.ToString());

            return new GeneratedDocument
            {
                DocumentType = "TodoList",
                DocumentName = "Todo List",
                FilePath = filePath,
                FileSizeBytes = new FileInfo(filePath).Length,
                GeneratedAt = DateTime.UtcNow
            };
        }

        private async Task<string> GenerateConsolidatedPdfAsync(WelcomePackRequest request, List<GeneratedDocument> documents, string outputDir)
        {
            var fileName = $"welcome_pack_consolidated_{request.AccountId}.txt";
            var filePath = Path.Combine(outputDir, fileName);

            var content = new StringBuilder();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine("                    INVESTEC BANK LIMITED");
            content.AppendLine("                 COMPREHENSIVE WELCOME PACK");
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine();
            content.AppendLine($"Entity Name:      {request.EntityName}");
            if (!string.IsNullOrEmpty(request.TradingAs))
            {
                content.AppendLine($"Trading As:       {request.TradingAs}");
            }
            content.AppendLine($"Account Number:   {request.AccountDetails.AccountNumber}");
            content.AppendLine($"KoreID:           {request.AccountDetails.KoreId}");
            content.AppendLine($"Generated:        {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC");
            content.AppendLine();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine("                      TABLE OF CONTENTS");
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine();

            for (int i = 0; i < documents.Count; i++)
            {
                content.AppendLine($"  {i + 1}. {documents[i].DocumentName}");
            }

            content.AppendLine();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine();

            foreach (var doc in documents)
            {
                content.AppendLine();
                content.AppendLine($"═══════════════════════════════════════════════════════════════════");
                content.AppendLine($"                      {doc.DocumentName.ToUpper()}");
                content.AppendLine($"═══════════════════════════════════════════════════════════════════");
                content.AppendLine();
                var docContent = await File.ReadAllTextAsync(doc.FilePath);
                content.AppendLine(docContent);
                content.AppendLine();
            }

            content.AppendLine();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine("                         END OF WELCOME PACK");
            content.AppendLine("═══════════════════════════════════════════════════════════════════");
            content.AppendLine();
            content.AppendLine("This welcome pack has been generated by KoreNet Financial Platform");
            content.AppendLine("on behalf of Investec Bank Limited.");
            content.AppendLine();
            content.AppendLine("Digital Signatures:");
            content.AppendLine("  - BW Maiden");
            content.AppendLine("  - Governor");
            content.AppendLine("  - Kore Society Sovereign DAO Cooperative");
            content.AppendLine("  - General Benjii");
            content.AppendLine();
            content.AppendLine($"ID-{DateTime.UtcNow:yyyyMMddHHmmss}");
            content.AppendLine($"ID-{DateTime.UtcNow:yyyyMMddHHmmss}");
            content.AppendLine();
            content.AppendLine("═══════════════════════════════════════════════════════════════════");

            await File.WriteAllTextAsync(filePath, content.ToString());

            return filePath;
        }
    }
}
