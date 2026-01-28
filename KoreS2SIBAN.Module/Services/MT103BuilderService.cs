using Common.Fabric.Services;
using Common.Fabric.Compliance;
using Common.Fabric.Logging;
using KoreS2SIBAN.Module.Models;
using Microsoft.Extensions.Logging;
using System.Globalization;

namespace KoreS2SIBAN.Module.Services;

public interface IMT103BuilderService
{
    Task<MT103BuildResponse> BuildMT103MessageAsync(MT103BuildRequest request);
    Task<MT103BuildResponse> BuildMT103FromTransferAsync(IBANTransferRequest request, string koreId);
}

public class MT103BuilderService : IMT103BuilderService
{
    private readonly ILogger<MT103BuilderService> _logger;
    private readonly IKoreIdService _koreIdService;
    private readonly IRegulatoryComplianceService _complianceService;
    private readonly IStructuredLogger _structuredLogger;

    public MT103BuilderService(
        ILogger<MT103BuilderService> logger,
        IKoreIdService koreIdService,
        IRegulatoryComplianceService complianceService,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _koreIdService = koreIdService;
        _complianceService = complianceService;
        _structuredLogger = structuredLogger;
    }

    public async Task<MT103BuildResponse> BuildMT103MessageAsync(MT103BuildRequest request)
    {
        try
        {
            await _structuredLogger.LogInformationAsync("MT103Builder.Start", new
            {
                TransactionReference = request.TransactionReference,
                Amount = request.Amount,
                Currency = request.Currency
            });

            // PRODUCTION: ID generation requires real KoreID service integration
            // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            var valueDate = request.ValueDate.ToString("yyMMdd");
            var amount = request.Amount.ToString("F2", CultureInfo.InvariantCulture);
            
            var koreId = string.IsNullOrWhiteSpace(request.KoreId) 
                ? _koreIdService.GenerateKoreId(KoreIdType.Transaction)
                : request.KoreId;

            var certificateSection = _complianceService.GetMt103CertificateSection();

            var field20 = $":20:{request.TransactionReference}";
            var field23B = ":23B:CRED";
            var field32A = $":32A:{valueDate}{request.Currency}{amount}";
            var field50K = $":50K:KoreNet INF-01-SOV Vault Custody\nKoreNet Primary Settlement Node";
            var field52A = ":52A:KORENETVXXX";
            var field57A = $":57A:{request.AccountWithInstitution}";
            var field59 = $":59:/{request.BeneficiaryAccount}\n{request.BeneficiaryName}";
            var field70 = $":70:{request.ReferenceText}\nKoreID: {koreId}\nINTERNATIONAL";
            var field71A = $":71A:{request.ChargeDetails}";
            var field72 = ":72:/ACK/REQUEST ACKNOWLEDGMENT";
            var field77B = $":77B:{certificateSection}";

            var block3 = $"{{3:{{108:{uetr}}}}}";

            var mt103Message = string.Join("\n",
                block3,
                field20,
                field23B,
                field32A,
                field50K,
                field52A,
                field57A,
                field59,
                field70,
                field71A,
                field72,
                field77B
            );

            await _structuredLogger.LogInformationAsync("MT103Builder.Success", new
            {
                TransactionReference = request.TransactionReference,
                Uetr = uetr,
                MessageLength = mt103Message.Length
            });

            return new MT103BuildResponse
            {
                Success = true,
                Mt103Message = mt103Message,
                TransactionReference = request.TransactionReference,
                Uetr = uetr,
                Message = "MT103 message built successfully"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error building MT103 message");
            return new MT103BuildResponse
            {
                Success = false,
                Message = $"MT103 build failed: {ex.Message}"
            };
        }
    }

    public async Task<MT103BuildResponse> BuildMT103FromTransferAsync(IBANTransferRequest request, string koreId)
    {
        try
        {
            var transactionReference = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{koreId.Substring(0, Math.Min(8, koreId.Length))}";

            var mt103Request = new MT103BuildRequest
            {
                TransactionReference = transactionReference,
                ValueDate = DateTime.UtcNow,
                Currency = request.Currency,
                Amount = request.Amount,
                OrderingCustomer = "KoreNet INF-01-SOV Vault Custody",
                BeneficiaryAccount = request.BeneficiaryIban,
                BeneficiaryName = request.BeneficiaryName,
                AccountWithInstitution = request.BeneficiaryBankBic,
                ChargeDetails = "SHA",
                KoreId = koreId,
                ReferenceText = string.IsNullOrWhiteSpace(request.ReferenceText) 
                    ? "S2S IBAN Transfer" 
                    : request.ReferenceText
            };

            return await BuildMT103MessageAsync(mt103Request);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error building MT103 from transfer request");
            return new MT103BuildResponse
            {
                Success = false,
                Message = $"MT103 build failed: {ex.Message}"
            };
        }
    }
}
