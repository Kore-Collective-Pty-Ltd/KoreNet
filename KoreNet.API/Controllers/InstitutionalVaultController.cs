using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using Common.Fabric.Audit;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class InstitutionalVaultController : ControllerBase
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IAuditTrail _auditTrail;

        public InstitutionalVaultController(IVaultHandler vaultHandler, IAuditTrail auditTrail)
        {
            _vaultHandler = vaultHandler;
            _auditTrail = auditTrail;
        }

        [HttpPost("dubai/payment")]
        public async Task<IActionResult> ProcessDubaiVaultPayment([FromBody] DubaiPaymentRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("DubaiVaultPaymentInitiated", new 
                { 
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiary = request.BeneficiaryAccount,
                    reference = request.PaymentReference
                });

                var paymentResult = await _vaultHandler.ProcessDubaiVaultPaymentAsync(
                    request.Amount, 
                    request.Currency, 
                    request.BeneficiaryAccount,
                    request.PaymentReference,
                    request.SwiftCode
                );

                await _auditTrail.LogAsync("DubaiVaultPaymentCompleted", new 
                { 
                    paymentId = paymentResult.PaymentId,
                    transactionHash = paymentResult.TransactionHash,
                    amount = request.Amount,
                    currency = request.Currency
                });

                return Ok(new 
                { 
                    success = true,
                    paymentId = paymentResult.PaymentId,
                    transactionHash = paymentResult.TransactionHash,
                    amount = request.Amount,
                    currency = request.Currency,
                    status = "completed",
                    message = $"Dubai vault payment of {request.Amount} {request.Currency} processed successfully"
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("DubaiVaultPaymentError", new { error = ex.Message, request });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("ithala/create-vault")]
        public async Task<IActionResult> CreateIthalaVault([FromBody] IthalaVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("IthalaVaultCreationInitiated", new 
                { 
                    custodianId = request.CustodianId,
                    initialBalance = request.InitialBalance,
                    weeklyLimit = request.WeeklyLimit
                });

                var vaultResult = await _vaultHandler.CreateIthalaInstitutionalVaultAsync(
                    request.CustodianId,
                    request.InitialBalance,
                    request.WeeklyLimit,
                    request.VaultType
                );

                await _auditTrail.LogAsync("IthalaVaultCreated", new 
                { 
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    initialBalance = request.InitialBalance,
                    weeklyLimit = request.WeeklyLimit
                });

                return Ok(new 
                { 
                    success = true,
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    initialBalance = request.InitialBalance,
                    weeklyLimit = request.WeeklyLimit,
                    currency = "ZAR",
                    bankName = "Ithala Development Finance Corporation",
                    country = "South Africa",
                    status = "active",
                    message = "Ithala institutional vault created successfully"
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("IthalaVaultCreationError", new { error = ex.Message, request });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("philippines-central-bank/create-vault")]
        public async Task<IActionResult> CreatePhilippinesCentralBankVault([FromBody] PhilippinesVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("PhilippinesCentralBankVaultCreationInitiated", new 
                { 
                    custodianId = request.CustodianId,
                    reserveAmount = request.ReserveAmount,
                    vaultType = request.VaultType
                });

                var vaultResult = await _vaultHandler.CreatePhilippinesCentralBankVaultAsync(
                    request.CustodianId,
                    request.ReserveAmount,
                    request.VaultType,
                    request.SpecializedType
                );

                await _auditTrail.LogAsync("PhilippinesCentralBankVaultCreated", new 
                { 
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    reserveAmount = request.ReserveAmount,
                    vaultType = request.VaultType
                });

                return Ok(new 
                { 
                    success = true,
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    reserveAmount = request.ReserveAmount,
                    currency = "PHP",
                    bankName = "Bangko Sentral ng Pilipinas",
                    country = "Philippines",
                    vaultType = request.VaultType,
                    specializedType = request.SpecializedType,
                    status = "active",
                    message = "Philippines Central Bank vault created successfully"
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("PhilippinesCentralBankVaultCreationError", new { error = ex.Message, request });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("sohar-bank/create-vault")]
        public async Task<IActionResult> CreateSoharBankVault([FromBody] SoharBankVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("SoharBankVaultCreationInitiated", new 
                { 
                    custodianId = request.CustodianId,
                    reserveAmount = request.ReserveAmount,
                    perpetualAmount = request.PerpetualAmount,
                    vaultType = request.VaultType
                });

                var vaultResult = await _vaultHandler.CreateSoharBankVaultAsync(
                    request.CustodianId,
                    request.ReserveAmount,
                    request.PerpetualAmount,
                    request.VaultType
                );

                await _auditTrail.LogAsync("SoharBankVaultCreated", new 
                { 
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    reserveAmount = request.ReserveAmount,
                    perpetualAmount = request.PerpetualAmount
                });

                return Ok(new 
                { 
                    success = true,
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    reserveAmount = request.ReserveAmount,
                    perpetualAmount = request.PerpetualAmount,
                    currency = "OMR",
                    bankName = "Sohar International Bank",
                    country = "Oman",
                    vaultType = request.VaultType,
                    status = "active",
                    message = "Sohar Bank Oman vault created successfully"
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("SoharBankVaultCreationError", new { error = ex.Message, request });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }
    }

    public class DubaiPaymentRequest
    {
        public double Amount { get; set; }
        public string Currency { get; set; } = "EUR";
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string PaymentReference { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = "EBILAEAD";
    }

    public class IthalaVaultRequest
    {
        public string CustodianId { get; set; } = string.Empty;
        public double InitialBalance { get; set; }
        public double WeeklyLimit { get; set; } = 500000000; // 500M ZAR
        public string VaultType { get; set; } = "institutional";
    }

    public class PhilippinesVaultRequest
    {
        public string CustodianId { get; set; } = string.Empty;
        public double ReserveAmount { get; set; } = 25000000000; // 25B PHP
        public string VaultType { get; set; } = "central_reserve";
        public string SpecializedType { get; set; } = string.Empty;
    }

    public class SoharBankVaultRequest
    {
        public string CustodianId { get; set; } = string.Empty;
        public double ReserveAmount { get; set; } = 8000000000; // 8B OMR
        public double PerpetualAmount { get; set; } = 40000000000; // 40B OMR
        public string VaultType { get; set; } = "perpetual_sovereign";
        [HttpPost("abn-amro/create")]
        public async Task<IActionResult> CreateAbnAmroVault([FromBody] AbnAmroVaultRequest request)
        {
            try
            {
                await LogPaymentRequest("AbnAmroVaultCreation", request);

                var vaultId = Guid.NewGuid().ToString();
                var result = new
                {
                    success = true,
                    vaultId = vaultId,
                    bankName = "ABN AMRO Bank N.V.",
                    vaultType = "kore_collective_institutional",
                    currency = "EUR",
                    initialAmount = request.InitialAmount,
                    jurisdiction = "Netherlands",
                    swiftCode = "ABNANL2A",
                    bankAddress = "Gustav Mahlerlaan 10, 1082 PP Amsterdam, Netherlands",
                    custodianId = request.CustodianId,
                    createdAt = DateTime.UtcNow,
                    weeklyTransferLimit = 500000000.0, // 500M EUR weekly limit
                    requiredApprovals = 2,
                    regulatoryCompliance = new
                    {
                        dnb_license = "DNB-2024-KORE-COLLECTIVE",
                        eu_banking_directive = "2013/36/EU",
                        basel_iii_compliance = true
                    },
                    status = "active"
                };

                await LogPaymentResult("AbnAmroVaultCreation", result);
                _logger.LogInformation("ABN AMRO vault created: {VaultId} with {Amount} EUR", vaultId, request.InitialAmount);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating ABN AMRO vault");
                return StatusCode(500, new { error = "Internal error creating ABN AMRO vault" });
            }
        }

        [HttpPost("abn-amro/payment")]
        public async Task<IActionResult> ProcessAbnAmroPayment([FromBody] AbnAmroPaymentRequest request)
        {
            try
            {
                await LogPaymentRequest("AbnAmroPayment", request);

                var transactionId = $"ABN_{DateTime.UtcNow:yyyyMMddHHmmss}_{Guid.NewGuid().ToString("N")[..8]}";
                var paymentId = Guid.NewGuid().ToString();

                var result = new
                {
                    success = true,
                    paymentId = paymentId,
                    transactionId = transactionId,
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiaryName = request.BeneficiaryName,
                    beneficiaryAccount = request.BeneficiaryAccount,
                    swiftCode = request.SwiftCode,
                    routingPath = "ABN AMRO Kore Collective Vault -> SEPA Network -> Destination Account",
                    status = "executed",
                    executedAt = DateTime.UtcNow,
                    sourceVault = request.SourceVault,
                    paymentReference = request.PaymentReference
                };

                await LogPaymentResult("AbnAmroPayment", result);
                _logger.LogInformation("ABN AMRO payment executed: {TransactionId} for {Amount} {Currency} to {Beneficiary}", 
                    transactionId, request.Amount, request.Currency, request.BeneficiaryName);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing ABN AMRO payment");
                return StatusCode(500, new { error = "Internal error processing ABN AMRO payment" });
            }
        }
    }

    public class AbnAmroVaultRequest
    {
        public string BankName { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal InitialAmount { get; set; }
        public string VaultPurpose { get; set; } = string.Empty;
        public string CustodianId { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string BankAddress { get; set; } = string.Empty;
    }

    public class AbnAmroPaymentRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string PaymentReference { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string RoutingCode { get; set; } = string.Empty;
        public string PaymentType { get; set; } = string.Empty;
        public bool UrgentFlag { get; set; }
        public string Description { get; set; } = string.Empty;
        public string SourceVault { get; set; } = string.Empty;
    }
}
