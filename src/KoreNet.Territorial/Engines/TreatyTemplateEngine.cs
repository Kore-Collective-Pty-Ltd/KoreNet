using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Territorial.Models;

namespace KoreNet.Territorial.Engines
{
    public interface ITreatyTemplateEngine
    {
        Task<TreatyTemplate> GenerateTemplateAsync(
            TreatyType treatyType,
            string counterpartyPlaceholder,
            CancellationToken ct = default);

        Task<TreatyTemplate?> GetTemplateAsync(
            string templateId,
            CancellationToken ct = default);

        Task<List<TreatyTemplate>> GetTemplatesByTypeAsync(
            TreatyType treatyType,
            CancellationToken ct = default);

        Task<List<TreatyTemplate>> GetAllTemplatesAsync(
            CancellationToken ct = default);
    }

    public class TreatyTemplateEngine : ITreatyTemplateEngine
    {
        private readonly ILogger<TreatyTemplateEngine> _logger;
        private readonly ConcurrentDictionary<string, TreatyTemplate> _templates;

        public TreatyTemplateEngine(ILogger<TreatyTemplateEngine> logger)
        {
            _logger = logger;
            _templates = new ConcurrentDictionary<string, TreatyTemplate>();

            _logger.LogInformation("TreatyTemplateEngine initialized - Version 7777.7.7");
        }

        public Task<TreatyTemplate> GenerateTemplateAsync(
            TreatyType treatyType,
            string counterpartyPlaceholder,
            CancellationToken ct = default)
        {
            var templateId = $"TREATY-{treatyType.ToString()[..4].ToUpper()}-{DateTime.UtcNow:yyyyMMddHHmmss}";

            var template = treatyType switch
            {
                TreatyType.BilateralRecognition => GenerateBilateralRecognitionTemplate(templateId, counterpartyPlaceholder),
                TreatyType.TradeAgreement => GenerateTradeAgreementTemplate(templateId, counterpartyPlaceholder),
                TreatyType.TaxTreaty => GenerateTaxTreatyTemplate(templateId, counterpartyPlaceholder),
                TreatyType.InvestmentProtection => GenerateInvestmentProtectionTemplate(templateId, counterpartyPlaceholder),
                TreatyType.DigitalGovernance => GenerateDigitalGovernanceTemplate(templateId, counterpartyPlaceholder),
                TreatyType.JurisdictionalCooperation => GenerateJurisdictionalCooperationTemplate(templateId, counterpartyPlaceholder),
                TreatyType.MutualLegalAssistance => GenerateMutualLegalAssistanceTemplate(templateId, counterpartyPlaceholder),
                TreatyType.TerritorialConcession => GenerateTerritorialConcessionTemplate(templateId, counterpartyPlaceholder),
                TreatyType.SpecialStatusAgreement => GenerateSpecialStatusTemplate(templateId, counterpartyPlaceholder),
                _ => GenerateGenericTemplate(templateId, treatyType, counterpartyPlaceholder)
            };

            _templates[templateId] = template;

            _logger.LogInformation(
                "Generated treaty template {TemplateId} of type {TreatyType}",
                templateId, treatyType);

            return Task.FromResult(template);
        }

        public Task<TreatyTemplate?> GetTemplateAsync(
            string templateId,
            CancellationToken ct = default)
        {
            _templates.TryGetValue(templateId, out var template);
            return Task.FromResult(template);
        }

        public Task<List<TreatyTemplate>> GetTemplatesByTypeAsync(
            TreatyType treatyType,
            CancellationToken ct = default)
        {
            var results = _templates.Values
                .Where(t => t.TreatyType == treatyType)
                .OrderByDescending(t => t.CreatedAt)
                .ToList();

            return Task.FromResult(results);
        }

        public Task<List<TreatyTemplate>> GetAllTemplatesAsync(
            CancellationToken ct = default)
        {
            return Task.FromResult(_templates.Values.OrderBy(t => t.TreatyType).ToList());
        }

        private TreatyTemplate GenerateBilateralRecognitionTemplate(string templateId, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = TreatyType.BilateralRecognition,
                Title = $"Bilateral Recognition Agreement between Kore Nation and {counterparty}",
                Preamble = $"The Parties, Kore Nation and {counterparty}, desiring to establish mutual recognition and cooperation on the basis of sovereign equality, peaceful coexistence, and mutual benefit, have agreed as follows:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "International law with reference to host jurisdiction law where applicable",
                DisputeResolution = "International arbitration under UNCITRAL rules, seated in a mutually agreed neutral jurisdiction",
                TerminationClause = "Either Party may terminate this Agreement by providing twelve (12) months written notice",
                DurationYears = 10,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Definitions and Scope", Content = "For the purposes of this Agreement, the Parties define and delimit the scope of mutual recognition, acknowledging that Kore Nation operates as a digital governance entity without territorial claims over the territory of the Counterparty.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Mutual Recognition", Content = "The Parties agree to recognize each other's legal personality and governance structures for the purposes of this Agreement, without prejudice to existing international law obligations.", IsMandatory = true },
                    new() { ArticleNumber = 3, Title = "Non-Militarization", Content = "Kore Nation affirms its commitment to non-militarization and peaceful engagement. No provision of this Agreement shall be construed as authorizing military or paramilitary activities.", IsMandatory = true },
                    new() { ArticleNumber = 4, Title = "Host Law Supremacy", Content = "Where Kore Nation operates within the territory of the Counterparty, the laws and regulations of the Counterparty shall prevail in all matters of direct conflict.", IsMandatory = true },
                    new() { ArticleNumber = 5, Title = "Digital Citizenship Clarification", Content = "Kore Nation digital citizenship is voluntary, non-exclusive, and does not confer nationality or territorial citizenship rights within the Counterparty's jurisdiction.", IsMandatory = true },
                    new() { ArticleNumber = 6, Title = "Economic Cooperation", Content = "The Parties agree to explore and facilitate economic cooperation, including trade, investment, and technology transfer, subject to applicable regulations.", IsMandatory = false },
                    new() { ArticleNumber = 7, Title = "Dispute Resolution", Content = "Any dispute arising out of or relating to this Agreement shall be resolved through diplomatic consultation in the first instance, and if unresolved, through international arbitration.", IsMandatory = true },
                    new() { ArticleNumber = 8, Title = "Duration and Termination", Content = "This Agreement shall enter into force upon signature by both Parties and remain in force for a period of ten (10) years, renewable by mutual written consent.", IsMandatory = true }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, "BilateralRecognition"),
                CreatedAt = DateTime.UtcNow
            };
        }

        private TreatyTemplate GenerateTradeAgreementTemplate(string templateId, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = TreatyType.TradeAgreement,
                Title = $"Trade Cooperation Agreement between Kore Nation and {counterparty}",
                Preamble = $"The Parties, seeking to promote trade and economic relations on the basis of mutual benefit and non-discrimination, agree as follows:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "Applicable WTO principles and host jurisdiction trade law",
                DisputeResolution = "Consultation and mediation, with arbitration as final resort",
                TerminationClause = "Six (6) months written notice required for termination",
                DurationYears = 5,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Scope of Trade", Content = "This Agreement covers digital services, technology, and financial technology products, subject to the Counterparty's import/export regulations.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Non-Discrimination", Content = "The Parties agree to accord each other most-favored treatment within the scope of this Agreement, consistent with their international obligations.", IsMandatory = true },
                    new() { ArticleNumber = 3, Title = "Regulatory Compliance", Content = "All trade activities under this Agreement shall comply with the regulatory framework of the Counterparty's jurisdiction.", IsMandatory = true },
                    new() { ArticleNumber = 4, Title = "Intellectual Property", Content = "The Parties agree to respect and protect intellectual property rights in accordance with international standards.", IsMandatory = true },
                    new() { ArticleNumber = 5, Title = "Monetary Delimitation", Content = "Nothing in this Agreement shall be construed as authorizing Kore Nation to issue fiat currency, claim legal tender status, or act as a banking institution within the Counterparty's jurisdiction.", IsMandatory = true }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, "TradeAgreement"),
                CreatedAt = DateTime.UtcNow
            };
        }

        private TreatyTemplate GenerateTaxTreatyTemplate(string templateId, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = TreatyType.TaxTreaty,
                Title = $"Tax Cooperation Agreement between Kore Nation and {counterparty}",
                Preamble = $"The Parties, desiring to promote transparent tax cooperation and prevent double taxation, agree as follows:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "OECD Model Tax Convention principles and host jurisdiction tax law",
                DisputeResolution = "Mutual agreement procedure with competent authority consultation",
                TerminationClause = "Twelve (12) months written notice; provisions survive for ongoing obligations",
                DurationYears = 10,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Tax Transparency", Content = "Kore Nation commits to full tax transparency and information exchange with the Counterparty's tax authority upon lawful request.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Prevention of Double Taxation", Content = "The Parties agree to mechanisms preventing double taxation of income earned by residents of one Party in the territory of the other.", IsMandatory = true },
                    new() { ArticleNumber = 3, Title = "Compliance with Host Tax Law", Content = "All entities and individuals operating under Kore Nation governance within the Counterparty's territory shall comply with the Counterparty's tax laws.", IsMandatory = true }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, "TaxTreaty"),
                CreatedAt = DateTime.UtcNow
            };
        }

        private TreatyTemplate GenerateInvestmentProtectionTemplate(string templateId, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = TreatyType.InvestmentProtection,
                Title = $"Investment Protection Agreement between Kore Nation and {counterparty}",
                Preamble = $"The Parties, seeking to create favorable conditions for investment, agree as follows:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "International investment law and host jurisdiction regulations",
                DisputeResolution = "ICSID arbitration or UNCITRAL ad hoc arbitration at the investor's election",
                TerminationClause = "Twelve (12) months notice; surviving protections for existing investments for five years post-termination",
                DurationYears = 15,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Fair and Equitable Treatment", Content = "Each Party shall accord fair and equitable treatment to investments of investors of the other Party.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Expropriation", Content = "Neither Party shall expropriate investments except for public purpose, under due process, on a non-discriminatory basis, and against prompt, adequate, and effective compensation.", IsMandatory = true },
                    new() { ArticleNumber = 3, Title = "Transfer of Funds", Content = "Each Party shall permit the free transfer of funds related to covered investments, subject to applicable financial regulations and anti-money laundering requirements.", IsMandatory = true }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, "InvestmentProtection"),
                CreatedAt = DateTime.UtcNow
            };
        }

        private TreatyTemplate GenerateDigitalGovernanceTemplate(string templateId, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = TreatyType.DigitalGovernance,
                Title = $"Digital Governance Cooperation Agreement between Kore Nation and {counterparty}",
                Preamble = $"The Parties, recognizing the growing importance of digital governance and technology cooperation, agree as follows:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "Host jurisdiction digital regulations and applicable international standards",
                DisputeResolution = "Technical mediation by a mutually agreed panel of experts",
                TerminationClause = "Six (6) months written notice",
                DurationYears = 5,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Digital Identity Cooperation", Content = "The Parties agree to explore interoperability between their digital identity systems, subject to privacy and data protection regulations.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Data Protection", Content = "All data processing under this Agreement shall comply with the data protection regulations of both Parties, with the higher standard prevailing in case of conflict.", IsMandatory = true },
                    new() { ArticleNumber = 3, Title = "Technology Transfer", Content = "The Parties agree to facilitate technology transfer and knowledge sharing in digital governance, fintech, and cybersecurity.", IsMandatory = false },
                    new() { ArticleNumber = 4, Title = "Regulatory Sandbox", Content = "The Parties may establish regulatory sandbox frameworks to facilitate innovation while maintaining consumer protection and financial stability.", IsMandatory = false }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, "DigitalGovernance"),
                CreatedAt = DateTime.UtcNow
            };
        }

        private TreatyTemplate GenerateJurisdictionalCooperationTemplate(string templateId, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = TreatyType.JurisdictionalCooperation,
                Title = $"Jurisdictional Cooperation Agreement between Kore Nation and {counterparty}",
                Preamble = $"The Parties, desiring to establish clear jurisdictional boundaries and cooperative enforcement mechanisms, agree as follows:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "Host jurisdiction law as primary; international law as supplementary",
                DisputeResolution = "Joint commission review followed by international arbitration if unresolved",
                TerminationClause = "Twelve (12) months written notice",
                DurationYears = 10,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Jurisdictional Boundaries", Content = "The Parties agree to clearly delineate the scope of their respective jurisdictional authorities, with the Counterparty's territorial jurisdiction being supreme within its borders.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Conflict of Law Resolution", Content = "In cases of jurisdictional conflict, the Parties agree to resolve matters through consultation, with the host jurisdiction's law prevailing in case of irreconcilable conflict.", IsMandatory = true },
                    new() { ArticleNumber = 3, Title = "Enforcement Cooperation", Content = "The Parties agree to cooperate in the enforcement of judicial and regulatory decisions within the scope of this Agreement.", IsMandatory = true }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, "JurisdictionalCooperation"),
                CreatedAt = DateTime.UtcNow
            };
        }

        private TreatyTemplate GenerateMutualLegalAssistanceTemplate(string templateId, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = TreatyType.MutualLegalAssistance,
                Title = $"Mutual Legal Assistance Treaty between Kore Nation and {counterparty}",
                Preamble = $"The Parties, desiring to improve the effectiveness of cooperation in investigation and prosecution of crimes, agree as follows:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "International law and applicable domestic legal frameworks",
                DisputeResolution = "Diplomatic channels with recourse to international arbitration",
                TerminationClause = "Twelve (12) months written notice; surviving obligations for pending cases",
                DurationYears = 10,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Scope of Assistance", Content = "The Parties agree to provide mutual legal assistance in criminal and regulatory matters, including evidence gathering, document production, and witness facilitation.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Transparency Commitment", Content = "Kore Nation commits to full transparency and cooperation with the Counterparty's law enforcement and regulatory authorities upon lawful request.", IsMandatory = true },
                    new() { ArticleNumber = 3, Title = "Anti-Money Laundering", Content = "The Parties agree to cooperate in preventing money laundering, terrorist financing, and other financial crimes in accordance with FATF recommendations.", IsMandatory = true }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, "MutualLegalAssistance"),
                CreatedAt = DateTime.UtcNow
            };
        }

        private TreatyTemplate GenerateTerritorialConcessionTemplate(string templateId, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = TreatyType.TerritorialConcession,
                Title = $"Territorial Concession Agreement between Kore Nation and {counterparty}",
                Preamble = $"The Parties, on the basis of mutual benefit and voluntary consent, have negotiated terms for a territorial concession within the sovereign territory of the Counterparty:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "Host jurisdiction law with special administrative provisions as agreed",
                DisputeResolution = "Joint administrative commission with appellate recourse to international arbitration",
                TerminationClause = "As specified in the concession schedule; minimum five (5) years notice for early termination",
                DurationYears = 50,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Concession Scope", Content = "The Counterparty grants a defined territorial concession for specific purposes as detailed in the Annex, subject to the Counterparty's sovereign rights and laws.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Sovereignty Acknowledgment", Content = "Kore Nation explicitly acknowledges the Counterparty's sovereignty over the concession territory and agrees that this Agreement does not transfer sovereignty.", IsMandatory = true },
                    new() { ArticleNumber = 3, Title = "Governing Framework", Content = "The concession area shall be governed by the Counterparty's laws, with limited administrative autonomy as specifically agreed in the Annex.", IsMandatory = true },
                    new() { ArticleNumber = 4, Title = "Economic Obligations", Content = "Kore Nation agrees to specified economic contributions including revenue sharing, employment targets, and infrastructure investment within the concession area.", IsMandatory = true },
                    new() { ArticleNumber = 5, Title = "Reversion", Content = "Upon termination or expiry, all territorial rights revert fully to the Counterparty with orderly transition provisions.", IsMandatory = true }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, "TerritorialConcession"),
                CreatedAt = DateTime.UtcNow
            };
        }

        private TreatyTemplate GenerateSpecialStatusTemplate(string templateId, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = TreatyType.SpecialStatusAgreement,
                Title = $"Special Status Agreement between Kore Nation and {counterparty}",
                Preamble = $"The Parties, recognizing mutual interests in innovative governance arrangements, agree to the following special status provisions:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "Host jurisdiction law with special provisions as agreed",
                DisputeResolution = "Joint commission review and international mediation",
                TerminationClause = "Twelve (12) months written notice with orderly wind-down provisions",
                DurationYears = 25,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Special Administrative Status", Content = "The Counterparty may grant Kore Nation special administrative status within a designated area, subject to the Counterparty's sovereign authority.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Regulatory Framework", Content = "The designated area shall operate under a regulatory framework agreed between the Parties, with the Counterparty retaining ultimate regulatory authority.", IsMandatory = true },
                    new() { ArticleNumber = 3, Title = "Non-Militarization", Content = "The designated area shall remain demilitarized. No military or paramilitary activities shall be conducted within or from the area.", IsMandatory = true }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, "SpecialStatus"),
                CreatedAt = DateTime.UtcNow
            };
        }

        private TreatyTemplate GenerateGenericTemplate(string templateId, TreatyType treatyType, string counterparty)
        {
            return new TreatyTemplate
            {
                TemplateId = templateId,
                TreatyType = treatyType,
                Title = $"{treatyType} Agreement between Kore Nation and {counterparty}",
                Preamble = $"The Parties agree to cooperate on the basis of mutual benefit and good faith:",
                CounterpartyPlaceholder = counterparty,
                GoverningLaw = "Applicable international law and host jurisdiction regulations",
                DisputeResolution = "Consultation and mediation, with arbitration as final resort",
                TerminationClause = "Six (6) months written notice",
                DurationYears = 5,
                Articles = new List<TreatyArticle>
                {
                    new() { ArticleNumber = 1, Title = "Scope", Content = "This Agreement establishes a framework for cooperation between the Parties in the area specified.", IsMandatory = true },
                    new() { ArticleNumber = 2, Title = "Host Law Compliance", Content = "All activities under this Agreement shall comply with the Counterparty's applicable laws and regulations.", IsMandatory = true }
                },
                GenesisAnchorHash = ComputeAnchorHash(templateId, treatyType.ToString()),
                CreatedAt = DateTime.UtcNow
            };
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|KORENET_TREATY_V7";
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }
    }
}
