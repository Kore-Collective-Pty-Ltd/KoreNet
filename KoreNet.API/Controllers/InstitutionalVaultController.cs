using global::Common.Fabric.Services;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System.Collections.Generic;
using System.Threading.Tasks;
using System;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class InstitutionalVaultController : ControllerBase
    {
    private readonly ILogger<InstitutionalVaultController> _logger;
    private readonly IUniversalLickService _lickService;
    private readonly IUniversalVisibilityService _visibilityService;

        private readonly IVaultHandler _vaultHandler;
        private readonly IAuditTrail _auditTrail;

        public InstitutionalVaultController(IVaultHandler vaultHandler, IAuditTrail auditTrail, ILogger<InstitutionalVaultController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

        _logger = logger;

            _vaultHandler = vaultHandler;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Process Dubai Vault Payment.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create Ithala Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create Philippines Central Bank Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create Sohar Bank Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create ABSA Sovereign Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("absa/create-sovereign-vault")]
        public async Task<IActionResult> CreateABSASovereignVault([FromBody] ABSASovereignVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("ABSASovereignVaultCreationInitiated", new
                {
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    kcsa_reference = "KCSA Vault (500B EUR Kore Collective SA)"
                });

                var vaultResult = await _vaultHandler.CreateABSASovereignVaultAsync(
                    request.CustodianId,
                    request.VaultAmount,
                    request.VaultType,
                    request.BondType,
                    request.InsuranceType
                );

                await _auditTrail.LogAsync("ABSASovereignVaultCreated", new
                {
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    bondType = request.BondType
                });

                return Ok(new
                {
                    success = true,
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    currency = "ZAR",
                    bankName = "ABSA Bank Limited",
                    swiftCode = "ABSAZAJJ",
                    country = "South Africa",
                    vaultType = request.VaultType,
                    bondType = request.BondType,
                    insuranceType = request.InsuranceType,
                    authorizedSigners = new[] { "General Benjii", "BW Maiden" },
                    multiSignatureThreshold = 2,
                    weeklyTransferLimit = 500000000000.0,
                    status = "active",
                    message = "ABSA sovereign vault created successfully with KCSA vault integration"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create Ecobank Ghana Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ecobank-ghana/create-vault")]
        public async Task<IActionResult> CreateEcobankGhanaVault([FromBody] EcobankGhanaVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("EcobankGhanaVaultCreationInitiated", new
                {
                    accountNumber = request.AccountNumber,
                    initialBalance = request.InitialBalance,
                    reserveAmount = request.ReserveAmount
                });

                var vaultResult = await _vaultHandler.CreateEcobankGhanaVaultAsync(
                    request.AccountNumber,
                    request.InitialBalance,
                    request.ReserveAmount
                );

                return Ok(new
                {
                    success = true,
                    vaultId = vaultResult.VaultId,
                    accountNumber = request.AccountNumber,
                    initialBalance = request.InitialBalance,
                    reserveAmount = request.ReserveAmount,
                    currency = "USD",
                    bankName = "Ecobank Ghana",
                    country = "Ghana",
                    status = "active",
                    message = "Ecobank Ghana vault created successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Execute FNB Bank Transfer.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("fnb/bank-transfer")]
        public async Task<IActionResult> ExecuteFNBBankTransfer([FromBody] FNBBankTransferRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("FNBBankTransferInitiated", new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiaryAccount = request.BeneficiaryAccount,
                    beneficiaryName = request.BeneficiaryName
                });

                var transferResult = await _vaultHandler.ExecuteFNBBankTransferAsync(
                    (decimal)request.Amount,
                    request.Currency,
                    request.BeneficiaryAccount,
                    request.BeneficiaryName,
                    request.BankName,
                    request.BranchCode,
                    request.SwiftCode
                );

                return Ok(new
                {
                    success = true,
                    transactionId = transferResult.TransactionId,
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiaryAccount = request.BeneficiaryAccount,
                    beneficiaryName = request.BeneficiaryName,
                    bankName = request.BankName,
                    swiftCode = request.SwiftCode,
                    status = "executed",
                    message = "FNB bank transfer executed successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create FNB Institutional Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("fnb/create-institutional-vault")]
        public async Task<IActionResult> CreateFNBInstitutionalVault([FromBody] FNBInstitutionalVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("FNBInstitutionalVaultCreationInitiated", new
                {
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit,
                    excludeInvestec = true
                });

                var vaultResult = await _vaultHandler.CreateFNBInstitutionalVaultAsync(
                    request.CustodianId,
                    request.VaultAmount,
                    request.VaultType,
                    request.WeeklyLimit,
                    request.AuthorizedSigners,
                    request.MultiSignatureThreshold,
                    request.ExcludeInvestec
                );

                await _auditTrail.LogAsync("FNBInstitutionalVaultCreated", new
                {
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit,
                    investecExcluded = true
                });

                return Ok(new
                {
                    success = true,
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    currency = "ZAR",
                    bankName = "First National Bank",
                    swiftCode = "FIRNZAJJ",
                    country = "South Africa",
                    vaultType = request.VaultType,
                    authorizedSigners = request.AuthorizedSigners,
                    multiSignatureThreshold = request.MultiSignatureThreshold,
                    weeklyTransferLimit = request.WeeklyLimit,
                    investecExcluded = true,
                    status = "active",
                    message = "FNB institutional vault created successfully with 50B ZAR capacity (Investec excluded)",
                    vaulted = "koreid"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create Nedbank Institutional Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("nedbank/create-institutional-vault")]
        public async Task<IActionResult> CreateNedbankInstitutionalVault([FromBody] NedbankInstitutionalVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("NedbankInstitutionalVaultCreationInitiated", new
                {
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit
                });

                var vaultResult = await _vaultHandler.CreateNedbankInstitutionalVaultAsync(
                    request.CustodianId,
                    request.VaultAmount,
                    request.VaultType,
                    request.WeeklyLimit,
                    request.AuthorizedSigners,
                    request.MultiSignatureThreshold
                );

                await _auditTrail.LogAsync("NedbankInstitutionalVaultCreated", new
                {
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit
                });

                return Ok(new
                {
                    success = true,
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    currency = "ZAR",
                    bankName = "Nedbank Limited",
                    swiftCode = "NEDSZAJJ",
                    country = "South Africa",
                    vaultType = request.VaultType,
                    authorizedSigners = request.AuthorizedSigners,
                    multiSignatureThreshold = request.MultiSignatureThreshold,
                    weeklyTransferLimit = request.WeeklyLimit,
                    status = "active",
                    message = "Nedbank institutional vault created successfully with 500M ZAR capacity",
                    vaulted = "koreid"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create Citibank Institutional Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("citibank/create-institutional-vault")]
        public async Task<IActionResult> CreateCitibankInstitutionalVault([FromBody] CitibankInstitutionalVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("CitibankInstitutionalVaultCreationInitiated", new
                {
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit
                });

                var vaultResult = await _vaultHandler.CreateCitibankInstitutionalVaultAsync(
                    request.CustodianId,
                    request.VaultAmount,
                    request.VaultType,
                    request.WeeklyLimit,
                    request.AuthorizedSigners,
                    request.MultiSignatureThreshold
                );

                await _auditTrail.LogAsync("CitibankInstitutionalVaultCreated", new
                {
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit
                });

                return Ok(new
                {
                    success = true,
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    currency = "USD",
                    bankName = "Citibank NA",
                    swiftCode = "CITIUS33XXX",
                    country = "United States",
                    vaultType = request.VaultType,
                    authorizedSigners = request.AuthorizedSigners,
                    multiSignatureThreshold = request.MultiSignatureThreshold,
                    weeklyTransferLimit = request.WeeklyLimit,
                    status = "active",
                    message = "Citibank institutional vault created successfully with 10B USD capacity",
                    vaulted = "koreid"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create Equity Uganda Institutional Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("equity-uganda/create-institutional-vault")]
        public async Task<IActionResult> CreateEquityUgandaInstitutionalVault([FromBody] EquityUgandaInstitutionalVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("EquityUgandaInstitutionalVaultCreationInitiated", new
                {
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit,
                    accountName = request.AccountName,
                    accountNumber = request.AccountNumber
                });

                var vaultResult = await _vaultHandler.CreateEquityUgandaInstitutionalVaultAsync(
                    request.CustodianId,
                    request.VaultAmount,
                    request.VaultType,
                    request.WeeklyLimit,
                    request.AuthorizedSigners,
                    request.MultiSignatureThreshold,
                    request.AccountName,
                    request.AccountNumber,
                    request.EnableEscrow,
                    request.EnableLedgerSync,
                    request.EnableSTP
                );

                await _auditTrail.LogAsync("EquityUgandaInstitutionalVaultCreated", new
                {
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit,
                    accountName = request.AccountName,
                    accountNumber = request.AccountNumber
                });

                return Ok(new
                {
                    success = true,
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    vaultAmount = request.VaultAmount,
                    currency = "USD",
                    bankName = "EQUITY BANK UGANDA",
                    swiftCode = "EQBLUKA",
                    country = "Uganda",
                    vaultType = request.VaultType,
                    authorizedSigners = request.AuthorizedSigners,
                    multiSignatureThreshold = request.MultiSignatureThreshold,
                    weeklyTransferLimit = request.WeeklyLimit,
                    accountName = request.AccountName,
                    accountNumber = request.AccountNumber,
                    escrowEnabled = request.EnableEscrow,
                    ledgerSyncEnabled = request.EnableLedgerSync,
                    stpEnabled = request.EnableSTP,
                    status = "active",
                    message = "Equity Bank Uganda institutional vault created successfully with 10B USD capacity and trust account facilities",
                    vaulted = "koreid"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Create JP Morgan Cologne Institutional Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("jpmorgan-cologne/create-institutional-vault")]
        public async Task<IActionResult> CreateJPMorganCologneInstitutionalVault([FromBody] JPMorganCologneInstitutionalVaultRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("JPMorganCologneInstitutionalVaultCreationInitiated", new
                {
                    custodianId = request.CustodianId,
                    callableAmount = request.CallableAmount,
                    reserveAmount = request.ReserveAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit,
                    enableSwiftNostro = request.EnableSwiftNostro,
                    enableEscrow = request.EnableEscrow,
                    enableSTP = request.EnableSTP,
                    enableLedgerSync = request.EnableLedgerSync
                });

                var vaultResult = await _vaultHandler.CreateJPMorganCologneInstitutionalVaultAsync(
                    request.CustodianId,
                    request.CallableAmount,
                    request.ReserveAmount,
                    request.VaultType,
                    request.WeeklyLimit,
                    request.AuthorizedSigners,
                    request.MultiSignatureThreshold,
                    request.EnableSwiftNostro,
                    request.EnableEscrow,
                    request.EnableSTP,
                    request.EnableLedgerSync
                );

                await _auditTrail.LogAsync("JPMorganCologneInstitutionalVaultCreated", new
                {
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    callableAmount = request.CallableAmount,
                    reserveAmount = request.ReserveAmount,
                    vaultType = request.VaultType,
                    weeklyLimit = request.WeeklyLimit
                });

                return Ok(new
                {
                    success = true,
                    vaultId = vaultResult.VaultId,
                    custodianId = request.CustodianId,
                    callableAmount = request.CallableAmount,
                    reserveAmount = request.ReserveAmount,
                    totalCapacity = request.CallableAmount + request.ReserveAmount,
                    currency = "USD",
                    bankName = "JP Morgan Chase Bank N.A., Cologne Branch",
                    swiftCode = "CHASDEFX",
                    country = "Germany",
                    vaultType = request.VaultType,
                    authorizedSigners = request.AuthorizedSigners,
                    multiSignatureThreshold = request.MultiSignatureThreshold,
                    weeklyTransferLimit = request.WeeklyLimit,
                    swiftNostroEnabled = request.EnableSwiftNostro,
                    escrowEnabled = request.EnableEscrow,
                    stpEnabled = request.EnableSTP,
                    ledgerSyncEnabled = request.EnableLedgerSync,
                    status = "active",
                    message = "JP Morgan Cologne perpetual institutional vault created successfully with 100B USD callable capacity and 10B USD reserve",
                    vaulted = "koreid",
                    features = new
                    {
                        swiftNostro = request.EnableSwiftNostro,
                        escrow = request.EnableEscrow,
                        stp = request.EnableSTP,
                        ledgerSync = request.EnableLedgerSync,
                        t0Settlement = true,
                        multiCurrency = true,
                        blockchainAnchoring = true
                    }
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
        return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
        return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
        return Ok(new
        {
        service = "InstitutionalVault",
        uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
        requestCount = 0,
        errorCount = 0,
        timestamp = DateTime.UtcNow.ToString("O")
        });
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "InstitutionalVault-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("InstitutionalVault", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "InstitutionalVault",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "InstitutionalVault",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
<<<<<<< HEAD
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
<<<<<<< HEAD
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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

    public class ABSASovereignVaultRequest
    {
        public string CustodianId { get; set; } = "kcsa-sovereign-custodian@korenet.vip";
        public double VaultAmount { get; set; } = 500000000000;
        public string VaultType { get; set; } = "perpetual_sovereign";
        public string BondType { get; set; } = "notarised_sovereign";
        public string InsuranceType { get; set; } = "sovereign_surety";
        public string KCSAReference { get; set; } = "KCSA Vault (500B EUR Kore Collective SA)";
        public string[] AuthorizedSigners { get; set; } = new[] { "General Benjii", "BW Maiden" };
        public int MultiSignatureThreshold { get; set; } = 2;
    }


    public class UBAGhanaVaultRequest
    {
        public string AccountNumber { get; set; } = "01122198602261";
        public double InitialBalance { get; set; } = 5000000000;
        public string VaultType { get; set; } = "institutional";
    }

    public class EcobankGhanaVaultRequest
    {
        public string AccountNumber { get; set; } = "2441000323545";
        public double InitialBalance { get; set; } = 5000000000;
        public double ReserveAmount { get; set; } = 5000000000;
    }

    public class FNBBankTransferRequest
    {
        public double Amount { get; set; } = 150000000;
        public string Currency { get; set; } = "ZAR";
        public string BeneficiaryAccount { get; set; } = "631-6226-7520";
        public string BeneficiaryName { get; set; } = "Ward Capital VC Pty Ltd";
        public string BankName { get; set; } = "FNB";
        public string BranchCode { get; set; } = "210835";
        public string SwiftCode { get; set; } = "FIRNZAJJ";
    }

    public class NedbankInstitutionalVaultRequest
    {
        public string CustodianId { get; set; } = "nedbank-institutional-custodian@korenet.vip";
        public double VaultAmount { get; set; } = 500000000;
        public string VaultType { get; set; } = "institutional";
        public double WeeklyLimit { get; set; } = 500000000;
        public string[] AuthorizedSigners { get; set; } = new[] { "Bryan Maiden", "General Benjii" };
        public int MultiSignatureThreshold { get; set; } = 2;
        public string SwiftCode { get; set; } = "NEDSZAJJ";
        public string BankName { get; set; } = "Nedbank Limited";
        public string Currency { get; set; } = "ZAR";
    }

    public class CitibankInstitutionalVaultRequest
    {
        public string CustodianId { get; set; } = "citibank-institutional-custodian@korenet.vip";
        public double VaultAmount { get; set; } = 10000000000; // 10B USD
        public string VaultType { get; set; } = "institutional";
        public double WeeklyLimit { get; set; } = 2000000000; // 2B USD weekly
        public string[] AuthorizedSigners { get; set; } = new[] { "Bryan Maiden", "General Benjii" };
        public int MultiSignatureThreshold { get; set; } = 2;
        public string SwiftCode { get; set; } = "CITIUS33XXX";
        public string BankName { get; set; } = "Citibank NA";
        public string Currency { get; set; } = "USD";
    }

    public class EquityUgandaInstitutionalVaultRequest
    {
        public string CustodianId { get; set; } = "equity-uganda-lens-advocates@korenet.vip";
        public double VaultAmount { get; set; } = 10000000000; // 10B USD
        public string VaultType { get; set; } = "institutional";
        public double WeeklyLimit { get; set; } = 2000000000; // 2B USD weekly
        public string[] AuthorizedSigners { get; set; } = new[] { "Bryan Maiden", "General Benjii", "LENS ADVOCATES" };
        public int MultiSignatureThreshold { get; set; } = 2;
        public string SwiftCode { get; set; } = "EQBLUKA";
        public string BankName { get; set; } = "EQUITY BANK UGANDA";
        public string Currency { get; set; } = "USD";
        public string AccountName { get; set; } = "LENS ADVOCATES - FIRM ACCOUNT";
        public string AccountNumber { get; set; } = "1036203201906";
        public bool EnableEscrow { get; set; } = true;
        public bool EnableLedgerSync { get; set; } = true;
        public bool EnableSTP { get; set; } = true;
        public bool EnableMoneyCreation { get; set; } = false;
        public bool EnableGoldCertificates { get; set; } = true;
        public bool EnableInfinityFeatures { get; set; } = true;
    }

    public class FNBInstitutionalVaultRequest
    {
        public string CustodianId { get; set; } = "fnb-institutional-custodian@korenet.vip";
        public double VaultAmount { get; set; } = 50000000000; // 50B ZAR
        public string VaultType { get; set; } = "institutional";
        public double WeeklyLimit { get; set; } = 5000000000; // 5B ZAR weekly
        public string[] AuthorizedSigners { get; set; } = new[] { "Bryan Maiden", "General Benjii" };
        public int MultiSignatureThreshold { get; set; } = 2;
        public string SwiftCode { get; set; } = "FIRNZAJJ";
        public string BankName { get; set; } = "First National Bank";
        public string Currency { get; set; } = "ZAR";
        public bool ExcludeInvestec { get; set; } = true;
    }

    public class JPMorganCologneInstitutionalVaultRequest
    {
        public string CustodianId { get; set; } = "jpmorgan-cologne-institutional-custodian@korenet.vip";
        public double CallableAmount { get; set; } = 100000000000; // 100B USD callable
        public double ReserveAmount { get; set; } = 10000000000; // 10B USD reserve
        public string VaultType { get; set; } = "perpetual_institutional";
        public double WeeklyLimit { get; set; } = 10000000000; // 10B USD weekly
        public string[] AuthorizedSigners { get; set; } = new[] { "BW Maiden", "Governor", "Kore Society Sovereign DAO Cooperative", "General Benjii" };
        public int MultiSignatureThreshold { get; set; } = 2;
        public string SwiftCode { get; set; } = "CHASDEFX";
        public string BankName { get; set; } = "JP Morgan Chase Bank N.A., Cologne Branch";
        public string Currency { get; set; } = "USD";
        public bool EnableSwiftNostro { get; set; } = true;
        public bool EnableEscrow { get; set; } = true;
        public bool EnableSTP { get; set; } = true;
        public bool EnableLedgerSync { get; set; } = true;
    }
}
