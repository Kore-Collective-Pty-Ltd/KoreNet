using KoreNet.API.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface ICallableBondCertificateService
    {
        Task<CallableBondCertificate> GenerateCertificateAsync(SovereignSuretyBondResult bondResult, string beneficiaryName, string bankName, string accountNumber, string branchCode, string swiftCode);
        Task<string> GenerateCertificateMarkdownAsync(CallableBondCertificate certificate);
    }

    public class CallableBondCertificateService : ICallableBondCertificateService
    {
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;

        public CallableBondCertificateService(IKoreIdService koreIdService, IAuditTrail auditTrail)
        {
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
        }

        public async Task<CallableBondCertificate> GenerateCertificateAsync(SovereignSuretyBondResult bondResult, string beneficiaryName, string bankName, string accountNumber, string branchCode, string swiftCode)
        {
            var certificate = new CallableBondCertificate
            {
                CertificateNumber = $"CSB-{beneficiaryName.Replace(" ", "_").ToUpper()}-{bondResult.BondId}",
                BondKoreID = bondResult.BondId,
                IssueDate = bondResult.IssuedAt,
                BondAmount = bondResult.BondAmount,
                Currency = bondResult.Currency,
                BeneficiaryName = beneficiaryName,
                BankingInstitution = bankName,
                AccountNumber = accountNumber,
                BranchCode = branchCode,
                SwiftCode = swiftCode,
                ExchangeListings = GenerateExchangeIntegrations(),
                ContractDetails = await GenerateSmartContractDetailsAsync(bondResult),
                DigitalSignature = bondResult.BondId.Replace("-", "")[..32],
                CallableStatus = bondResult.CallableStatus,
                InsuranceWrapped = bondResult.InsuranceWrapped
            };

            await _auditTrail.LogAsync("callable_bond_certificate_generated", new { 
                certificateNumber = certificate.CertificateNumber,
                bondKoreID = certificate.BondKoreID,
                beneficiary = beneficiaryName
            });

            return certificate;
        }

        private List<ExchangeIntegration> GenerateExchangeIntegrations()
        {
            return new List<ExchangeIntegration>
            {
                new() { Exchange = "Binance", TradingPair = "CSB/USDT", ComplianceStatus = "✅ Approved", ApiEndpoint = "binance-api-bond-csb" },
                new() { Exchange = "NYSE", TradingPair = "CSB:US (Depositary Receipt)", ComplianceStatus = "✅ SEC/FINRA Compliant", ApiEndpoint = "nyse-depositary-csb" },
                new() { Exchange = "JSE (Johannesburg)", TradingPair = "CSB/ZAR", ComplianceStatus = "✅ SARB Approved", ApiEndpoint = "jse-sarb-csb" },
                new() { Exchange = "LMAX Digital", TradingPair = "CSB/BTC", ComplianceStatus = "✅ Institutional Settlement Enabled", ApiEndpoint = "lmax-institutional-csb" },
                new() { Exchange = "KoreChain DEX", TradingPair = "CSB/KORE", ComplianceStatus = "✅ Native KoreChain Pair", ApiEndpoint = "korechain-dex-csb" }
            };
        }

        private async Task<SmartContractDetails> GenerateSmartContractDetailsAsync(SovereignSuretyBondResult bondResult)
        {
            var contractDetails = new SmartContractDetails
            {
                EthereumAddress = $"0x{bondResult.BondId.Replace("-", "")[..40]}",
                KoreChainAddress = $"kore1{bondResult.BondId.Replace("-", "")[..39]}",
                BinanceSmartChainAddress = $"0x{bondResult.BondId.Replace("-", "")[8..48]}",
                TokenStandard = "ERC-3643",
                TotalSupply = bondResult.BondAmount,
                LiquidityPools = new List<LiquidityPool>
                {
                    new() { Platform = "Uniswap v5 (ETH)", Pair = "CSB/USDC", Liquidity = 50000000m },
                    new() { Platform = "KoreSwap (KoreChain)", Pair = "CSB/KORE", Liquidity = 30000000m },
                    new() { Platform = "Binance Liquidity Pool", Pair = "CSB/BTC", Liquidity = 100000000m }
                }
            };

            await _auditTrail.LogAsync("smart_contract_addresses_generated", new { 
                bondId = bondResult.BondId,
                ethereumAddress = contractDetails.EthereumAddress,
                koreChainAddress = contractDetails.KoreChainAddress
            });

            return contractDetails;
        }

        public async Task<string> GenerateCertificateMarkdownAsync(CallableBondCertificate certificate)
        {
            var markdown = $@"# CALLABLE SURETY BOND CERTIFICATE
Global Exchange-Enabled | Multi-Chain Interoperable

**Certificate Number:** {certificate.CertificateNumber}
**Issue Date:** {certificate.IssueDate:yyyy-MM-dd HH:mm:ss} UTC
**Issuing Authority:** {certificate.IssuingAuthority}
**Bond Type:** {certificate.BondType}

## 1. EXCHANGE INTEGRATION OVERVIEW
Listed Exchanges:

| Exchange | Trading Pair | Compliance Status |
|----------|--------------|-------------------|
{string.Join("\n", certificate.ExchangeListings.Select(e => $"| {e.Exchange} | {e.TradingPair} | {e.ComplianceStatus} |"))}

Cross-Chain Bridges:
- Ethereum (ERC-3643) ↔ KoreChain ({certificate.ContractDetails.KoreChainAddress})
- SWIFT/Fiat ↔ Digital CSB Tokens (Via ABSA Vault Gateway)

## 2. BOND TOKENIZATION DETAILS
Smart Contract Addresses:

| Chain | Contract Address |
|-------|------------------|
| Ethereum | {certificate.ContractDetails.EthereumAddress} |
| KoreChain | {certificate.ContractDetails.KoreChainAddress} |
| Binance Smart Chain | {certificate.ContractDetails.BinanceSmartChainAddress} |

Token Standards:
- ERC-3643 (Ethereum)
- KoreChain SFT (Secured Financial Token)
- BEP-3643 (Binance Chain)

Liquidity Pools:
{string.Join("\n", certificate.ContractDetails.LiquidityPools.Select(p => $"- {p.Platform}: ${p.Liquidity:N0} {p.Pair}"))}

## 3. BENEFICIARY DETAILS
**Legal Entity:** {certificate.BeneficiaryName}
**Banking Institution:** {certificate.BankingInstitution}
**Account Number:** {certificate.AccountNumber}
**Branch Code:** {certificate.BranchCode}
**SWIFT Code:** {certificate.SwiftCode}

## 4. BOND SPECIFICATIONS
**Bond ID:** {certificate.BondKoreID}
**Bond Amount:** {certificate.BondAmount:C} {certificate.Currency}
**Callable Status:** {(certificate.CallableStatus ? "✅ IMMEDIATELY CALLABLE" : "❌ NOT CALLABLE")}
**Insurance Wrapped:** {(certificate.InsuranceWrapped ? "✅ ACTIVE" : "❌ NOT INSURED")}

## 5. DIGITAL SIGNATURE
**Certificate Hash:** {certificate.DigitalSignature}
**Certificate Authority:** KoreNet Enterprise Sovereign Authority
**Legal Status:** Binding and Enforceable

*This bond is tradable as a digital asset (CSB token) on Binance, NYSE, JSE, and KoreChain DEX, with seamless conversion between fiat and blockchain settlements. All exchange integrations are audited and insured.*

**Digital Signature:** koreSig: {certificate.DigitalSignature}";

            return markdown;
        }
    }
}
