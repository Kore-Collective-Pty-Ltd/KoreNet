using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public class BeneficiaryLookupService : IBeneficiaryLookupService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly Dictionary<string, BeneficiaryDetails> _beneficiaryMappings;

        public BeneficiaryLookupService(
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _auditTrail = auditTrail;
            _configuration = configuration;
            _beneficiaryMappings = LoadBeneficiaryMappingsFromConfiguration();
        }

        private Dictionary<string, BeneficiaryDetails> LoadBeneficiaryMappingsFromConfiguration()
        {
            var mappings = new Dictionary<string, BeneficiaryDetails>();

            var beneficiarySection = _configuration.GetSection("BeneficiaryMappings");
            var beneficiaries = beneficiarySection.GetChildren();

            foreach (var beneficiary in beneficiaries)
            {
                var email = beneficiary["Email"];
                if (string.IsNullOrEmpty(email))
                    continue;

                var details = new BeneficiaryDetails
                {
                    VaultId = beneficiary["VaultId"] ?? "",
                    AccountNumber = beneficiary["AccountNumber"] ?? "",
                    BranchCode = beneficiary["BranchCode"] ?? "",
                    SwiftCode = beneficiary["SwiftCode"] ?? "",
                    AccountHolderName = beneficiary["AccountHolderName"] ?? "",
                    BankName = beneficiary["BankName"] ?? "",
                    Currency = beneficiary["Currency"] ?? "USD"
                };

                mappings[email.ToLowerInvariant()] = details;

                var stripeCustomerId = beneficiary["StripeCustomerId"];
                if (!string.IsNullOrEmpty(stripeCustomerId))
                {
                    mappings[stripeCustomerId] = details;
                }
            }

            return mappings;
        }

        public async Task<BeneficiaryDetails?> GetBeneficiaryDetailsAsync(string customerEmail)
        {
            await _auditTrail.LogAsync("BeneficiaryLookup", new { customerEmail });

            if (string.IsNullOrWhiteSpace(customerEmail))
            {
                await _auditTrail.LogAsync("BeneficiaryLookupFailed", new { customerEmail, reason = "Empty email" });
                return null;
            }

            if (_beneficiaryMappings.TryGetValue(customerEmail.ToLowerInvariant(), out var beneficiary))
            {
                await _auditTrail.LogAsync("BeneficiaryLookupSuccess", new 
                { 
                    customerEmail, 
                    vaultId = beneficiary.VaultId,
                    accountNumber = beneficiary.AccountNumber,
                    bankName = beneficiary.BankName
                });
                return beneficiary;
            }

            await _auditTrail.LogAsync("BeneficiaryLookupNotFound", new { customerEmail });
            return null;
        }
    }
}
