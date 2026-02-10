using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Grpc.Core;
using Fabric.Data.Repositories;
using Fabric.Data.Data.Models;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;
using Common.Fabric.Services;
using Fabric.Data.Services;

namespace Fabric.Data.Services
{
    public class VaultGrpcService : FabricData.FabricDataBase
    {
        private readonly IVaultRepository _vaultRepository;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<VaultGrpcService> _logger;
        private readonly PayLockXClient _paylockxClient;
        private readonly IKoreIdService _koreIdService;
        private readonly IKoreGuidRegistryService _koreGuidRegistryService;

        public VaultGrpcService(
            IVaultRepository vaultRepository,
            IEncryptionService encryption,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IKoreGuidRegistryService koreGuidRegistryService,
            ILogger<VaultGrpcService> logger = null)
        {
            _vaultRepository = vaultRepository;
            _encryption = encryption;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _koreGuidRegistryService = koreGuidRegistryService;
            _logger = logger;
            _paylockxClient = new PayLockXClient(null, auditTrail);
        }

        public override async Task<GetVaultResponse> GetVault(GetVaultRequest request, ServerCallContext context)
        {
            try
            {
                var vault = await _vaultRepository.GetByIdOrNameAsync(request.VaultId);

                if (vault == null)
                {
                    return new GetVaultResponse { Found = false, Error = "Vault not found" };
                }

                string decryptedOwnerId;
                try
                {
                    if (string.IsNullOrWhiteSpace(vault.EncryptedOwnerId))
                    {
                        decryptedOwnerId = string.IsNullOrWhiteSpace(vault.OwnerId)
                            ? "system"
                            : vault.OwnerId;
                    }
                    else
                    {
                        decryptedOwnerId = await _encryption.DecryptAsync(vault.EncryptedOwnerId);
                    }
                }
                catch (Exception decryptEx)
                {
                    _logger?.LogWarning($"Failed to decrypt OwnerId for vault {request.VaultId}: {decryptEx.Message}. Using encrypted value as fallback.");
                    decryptedOwnerId = !string.IsNullOrWhiteSpace(vault.OwnerId)
                        ? vault.OwnerId
                        : (vault.EncryptedOwnerId ?? "system");
                }

                return new GetVaultResponse
                {
                    Found = true,
                    VaultId = vault.Id,
                    Balance = vault.Balance,
                    Currency = vault.Currency ?? "ZAR",
                    OwnerId = decryptedOwnerId,
                    IssuedCards = { vault.IssuedCards ?? Array.Empty<string>() },
                    PairedWallets = { vault.PairedWallets ?? Array.Empty<string>() }
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetVaultError", new { error = ex.Message, vaultId = request.VaultId });
                return new GetVaultResponse { Found = false, Error = ex.Message };
            }
        }

        public override async Task<UpdateVaultResponse> UpdateVault(UpdateVaultRequest request, ServerCallContext context)
        {
            try
            {
                var vault = await _vaultRepository.GetByIdAsync(request.VaultId);

                if (vault == null)
                {
                    return new UpdateVaultResponse { Success = false, Error = "Vault not found" };
                }

                vault.Balance += request.Delta;
                await _vaultRepository.UpdateAsync(vault);

                await _auditTrail.LogAsync("VaultBalanceUpdate", new { vaultId = vault.Id, delta = request.Delta, newBalance = vault.Balance });

                return new UpdateVaultResponse { Success = true };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("UpdateVaultError", new { error = ex.Message, vaultId = request.VaultId });
                return new UpdateVaultResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<CreatePayLockXVaultResponse> CreatePayLockXVault(CreatePayLockXVaultRequest request, ServerCallContext context)
        {
            try
            {
                var vaultId = _koreIdService.GenerateVaultKoreId();
                var encryptedOwnerId = await _encryption.EncryptAsync(request.OwnerId);

                var vault = new VaultRecord
                {
                    Id = vaultId,
                    OwnerId = request.OwnerId,
                    EncryptedOwnerId = encryptedOwnerId,

                    VaultType = VaultType.PayLockX,
                    IsPayLockXVault = true,
                    Balance = request.InitialBalance,
                    Currency = request.Currency,
                    VaultName = request.VaultName,
                    MultiSigThreshold = request.MultiSigThreshold,
                    AuthorizedSigners = request.AuthorizedSigners.ToArray(),
                    IssuedCards = new string[0],
                    PairedWallets = new string[0],
                    CreatedAt = DateTime.UtcNow,
                    IsLocked = false
                };

                await _vaultRepository.CreateAsync(vault);

                await _auditTrail.LogAsync("PayLockXVaultCreated", new { vaultId, ownerId = request.OwnerId, initialBalance = request.InitialBalance });

                return new CreatePayLockXVaultResponse { Success = true, VaultId = vaultId.ToString() };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreatePayLockXVaultError", new { error = ex.Message, ownerId = request.OwnerId });
                return new CreatePayLockXVaultResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<GetAllVaultsResponse> GetAllVaults(GetAllVaultsRequest request, ServerCallContext context)
        {
            try
            {
                var vaults = await _vaultRepository.GetAllAsync();
                var vaultSummaries = new List<VaultSummaryProto>();

                foreach (var vault in vaults)
                {
                    string decryptedOwnerId;
                    try
                    {
                        if (string.IsNullOrWhiteSpace(vault.EncryptedOwnerId))
                        {
                            decryptedOwnerId = string.IsNullOrWhiteSpace(vault.OwnerId)
                                ? "system"
                                : vault.OwnerId;
                        }
                        else
                        {
                            decryptedOwnerId = await _encryption.DecryptAsync(vault.EncryptedOwnerId);
                        }
                    }
                    catch (Exception decryptEx)
                    {
                        _logger?.LogWarning(
                            decryptEx,
                            "Failed to decrypt OwnerId for vault {VaultId}: {Message}. Using fallback owner id.",
                            vault.Id,
                            decryptEx.Message
                        );

                        decryptedOwnerId = !string.IsNullOrWhiteSpace(vault.OwnerId)
                            ? vault.OwnerId
                            : (vault.EncryptedOwnerId ?? "system");
                    }

                    vaultSummaries.Add(new VaultSummaryProto
                    {
                        VaultId = vault.Id,
                        VaultName = vault.VaultName ?? string.Empty,
                        Balance = vault.Balance,
                        Currency = vault.Currency ?? "ZAR",
                        OwnerId = decryptedOwnerId,
                        IssuedCards = { vault.IssuedCards ?? Array.Empty<string>() },
                        PairedWallets = { vault.PairedWallets ?? Array.Empty<string>() },
                        CreatedAt = vault.CreatedAt.ToString("yyyy-MM-ddTHH:mm:ssZ")
                    });
                }

                await _auditTrail.LogAsync("GetAllVaults", new { vaultCount = vaultSummaries.Count });

                return new GetAllVaultsResponse { Success = true, Vaults = { vaultSummaries } };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetAllVaultsError", new { error = ex.Message });
                return new GetAllVaultsResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<GetVaultBalanceResponse> GetVaultBalance(GetVaultBalanceRequest request, ServerCallContext context)
        {
            try
            {
                var vault = await _vaultRepository.GetByIdAsync(request.VaultId);

                if (vault == null)
                {
                    return new GetVaultBalanceResponse { Success = false, Error = "Vault not found" };
                }

                await _auditTrail.LogAsync("GetVaultBalance", new { vaultId = request.VaultId });

                return new GetVaultBalanceResponse
                {
                    Success = true,
                    Balance = vault.Balance,
                    Currency = vault.Currency
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetVaultBalanceError", new { error = ex.Message, vaultId = request.VaultId });
                return new GetVaultBalanceResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<GetPairedWalletBalancesResponse> GetPairedWalletBalances(GetPairedWalletBalancesRequest request, ServerCallContext context)
        {
            try
            {
                var vault = await _vaultRepository.GetByIdAsync(request.VaultId);

                if (vault == null)
                {
                    return new GetPairedWalletBalancesResponse { Success = false, Error = "Vault not found" };
                }

                var walletBalances = new Dictionary<string, WalletBalanceInfo>();
                double totalPairedBalanceUsd = 0;

                try
                {
                    var paylockxResponse = await _paylockxClient.GetPairedWalletBalancesAsync(new PayLockXPairedWalletBalanceRequest
                    {
                        VaultId = request.VaultId,
                        WalletAddresses = request.WalletAddresses.ToList()
                    });

                    if (paylockxResponse.Success)
                    {
                        foreach (var walletBalance in paylockxResponse.WalletBalances)
                        {
                            walletBalances[walletBalance.Key] = new WalletBalanceInfo
                            {
                                WalletAddress = walletBalance.Value.WalletAddress,
                                WalletType = walletBalance.Value.WalletType,
                                Balance = walletBalance.Value.Balance,
                                Currency = walletBalance.Value.Currency,
                                UsdValue = walletBalance.Value.UsdValue,
                                IsAvailable = walletBalance.Value.IsAvailable,
                                ErrorMessage = walletBalance.Value.ErrorMessage
                            };
                        }

                        totalPairedBalanceUsd = paylockxResponse.TotalPairedBalanceUsd;
                    }
                    else
                    {
                        await _auditTrail.LogAsync("GetPairedWalletBalancesPayLockXError", new { error = paylockxResponse.Error, vaultId = request.VaultId });
                    }
                }
                catch (Exception paylockxEx)
                {
                    _logger?.LogError(paylockxEx, "Error calling PayLockX GetPairedWalletBalances: {Message}", paylockxEx.Message);
                    await _auditTrail.LogAsync("GetPairedWalletBalancesPayLockXException", new { error = paylockxEx.Message, vaultId = request.VaultId });
                }

                await _auditTrail.LogAsync("GetPairedWalletBalances", new { vaultId = request.VaultId, walletCount = walletBalances.Count });

                return new GetPairedWalletBalancesResponse
                {
                    Success = true,
                    VaultId = request.VaultId,
                    WalletBalances = { walletBalances },
                    TotalPairedBalanceUsd = totalPairedBalanceUsd,
                    LastUpdateTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetPairedWalletBalancesError", new { error = ex.Message, vaultId = request.VaultId });
                return new GetPairedWalletBalancesResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<GetAggregatedVaultBalanceResponse> GetAggregatedVaultBalance(GetAggregatedVaultBalanceRequest request, ServerCallContext context)
        {
            try
            {
                var vault = await _vaultRepository.GetByIdAsync(request.VaultId);

                if (vault == null)
                {
                    return new GetAggregatedVaultBalanceResponse { Success = false, Error = "Vault not found" };
                }

                var vaultBalances = new Dictionary<string, double>
                {
                    { vault.Currency, vault.Balance }
                };

                var pendingBalances = new Dictionary<string, double>();
                var pairedWalletBalances = new Dictionary<string, WalletBalanceInfo>();
                double totalVaultBalanceUsd = vault.Balance; // Assuming USD for simplicity, would need currency conversion in production
                double totalPairedWalletBalanceUsd = 0;

                if (request.IncludePairedWallets && vault.PairedWallets.Length > 0)
                {
                    try
                    {
                        var pairedWalletRequest = new GetPairedWalletBalancesRequest
                        {
                            VaultId = request.VaultId
                        };
                        pairedWalletRequest.WalletAddresses.AddRange(vault.PairedWallets);

                        var pairedWalletResponse = await GetPairedWalletBalances(pairedWalletRequest, context);

                        if (pairedWalletResponse.Success)
                        {
                            pairedWalletBalances = pairedWalletResponse.WalletBalances.ToDictionary(kvp => kvp.Key, kvp => kvp.Value);
                            totalPairedWalletBalanceUsd = pairedWalletResponse.TotalPairedBalanceUsd;
                        }
                    }
                    catch (Exception walletEx)
                    {
                        _logger?.LogError(walletEx, "Error getting paired wallet balances: {Message}", walletEx.Message);
                        await _auditTrail.LogAsync("GetAggregatedVaultBalanceWalletError", new { error = walletEx.Message, vaultId = request.VaultId });
                    }
                }

                var balanceData = System.Text.Json.JsonSerializer.Serialize(new
                {
                    VaultBalances = vaultBalances,
                    PairedWalletBalances = pairedWalletBalances
                });
                var balanceHash = await _encryption.GenerateHashAsync(balanceData);

                await _auditTrail.LogAsync("GetAggregatedVaultBalance", new { vaultId = request.VaultId });

                return new GetAggregatedVaultBalanceResponse
                {
                    Success = true,
                    VaultId = request.VaultId,
                    VaultBalances = { vaultBalances },
                    PendingBalances = { pendingBalances },
                    PairedWalletBalances = { pairedWalletBalances },
                    TotalVaultBalanceUsd = totalVaultBalanceUsd,
                    TotalPairedWalletBalanceUsd = totalPairedWalletBalanceUsd,
                    TotalAggregatedBalanceUsd = totalVaultBalanceUsd + totalPairedWalletBalanceUsd,
                    LastUpdateTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                    BalanceHash = balanceHash
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetAggregatedVaultBalanceError", new { error = ex.Message, vaultId = request.VaultId });
                return new GetAggregatedVaultBalanceResponse { Success = false, Error = ex.Message };
            }
        }

        private async Task<long> GetKoreChainBlockHeightAsync()
        {
            try
            {
                var currentTime = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var baseHeight = 1250000; // Current KoreChain height from documentation
                var blocksPerSecond = 1000.0 / 3.0; // 1000 TPS, ~3 second blocks
                var additionalBlocks = (long)((currentTime - 1735516800) * blocksPerSecond / 86400); // Since Jan 1, 2025

                await _auditTrail.LogAsync("KoreChainBlockHeight", new
                {
                    height = baseHeight + additionalBlocks,
                    note = "KoreChain block height for vault anchoring"
                });

                return baseHeight + additionalBlocks;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("KoreChainBlockHeightError", new { error = ex.Message });
                return 1250000; // Fallback to documented height
            }
        }

        public override async Task<CreateInstitutionalVaultResponse> CreateInstitutionalVault(CreateInstitutionalVaultRequest req, ServerCallContext ctx)
        {
            try
            {
                var encryptedOwnerId = await _encryption.EncryptAsync(req.OwnerId);
                var vaultKoreId = req.OwnerId == "KV-MASTER" ?
                    _koreIdService.GenerateSpecialKoreId("MASTER", "01") :
                    _koreIdService.GenerateVaultKoreId();

                var vaultType = Enum.Parse<VaultType>(req.VaultType, true);
                var jurisdiction = Enum.Parse<JurisdictionType>(req.Jurisdiction, true);

                var vault = new VaultRecord
                {
                    Id = vaultKoreId,
                    OwnerId = req.OwnerId,
                    Balance = req.InitialBalance,
                    EncryptedOwnerId = encryptedOwnerId,
                    VaultType = vaultType,
                    IsPayLockXVault = false,
                    MultiSigThreshold = req.MultiSigThreshold,
                    AuthorizedSigners = req.AuthorizedSigners.ToArray(),
                    WeeklyLimit = req.WeeklyLimit,
                    DailyLimit = req.WeeklyLimit / 5,
                    PerTxLimit = req.WeeklyLimit / 10,
                    Jurisdiction = jurisdiction,
                    RegulatoryComplianceLevel = req.RegulatoryComplianceLevel,
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = req.OwnerId == "KV-MASTER" ? "Created KoreVault Master System (500B EUR)" : $"Created institutional vault: {vaultType}",
                    IsLocked = false
                };

                if (req.OwnerId == "KV-MASTER")
                {
                    await CreateMasterVaultSubVaultsAsync(vault);
                }

                await _vaultRepository.CreateAsync(vault);

                await _auditTrail.LogVaultOperationAsync(vaultKoreId, "CreateInstitutionalVault", new
                {
                    ownerId = req.OwnerId,
                    vaultType = req.VaultType,
                    jurisdiction = req.Jurisdiction,
                    initialBalance = req.InitialBalance,
                    threshold = req.MultiSigThreshold,
                    weeklyLimit = req.WeeklyLimit,
                    isMasterVault = req.OwnerId == "KV-MASTER",
                    requestedBy = ctx.Peer
                });

                return new CreateInstitutionalVaultResponse
                {
                    Success = true,
                    VaultId = vaultKoreId
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreateInstitutionalVaultError", new { error = ex.Message, request = req });
                return new CreateInstitutionalVaultResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<CreateSovereignVaultResponse> CreateSovereignVault(CreateSovereignVaultRequest req, ServerCallContext ctx)
        {
            try
            {
                var encryptedOwnerId = await _encryption.EncryptAsync(req.OwnerId);
                var vaultKoreId = _koreIdService.GenerateVaultKoreId();
                var jurisdiction = Enum.Parse<JurisdictionType>(req.Jurisdiction, true);

                var vault = new VaultRecord
                {
                    Id = vaultKoreId,
                    OwnerId = req.OwnerId,
                    Balance = req.InitialBalance,
                    EncryptedOwnerId = encryptedOwnerId,
                    VaultType = VaultType.Sovereign,
                    IsPayLockXVault = false,
                    MultiSigThreshold = req.MultiSigThreshold,
                    AuthorizedSigners = req.AuthorizedSigners.ToArray(),
                    WeeklyLimit = req.WeeklyLimit,
                    DailyLimit = req.WeeklyLimit / 5,
                    PerTxLimit = req.WeeklyLimit / 10,
                    Jurisdiction = jurisdiction,
                    RegulatoryComplianceLevel = "SOVEREIGN_GRADE",
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = "Created sovereign vault",
                    IsLocked = false
                };

                string callableInsuranceBondId = string.Empty;
                if (req.GenerateCallableBond)
                {
                    callableInsuranceBondId = _koreIdService.GenerateCertificateKoreId();
                    vault.CallableInsuranceBondId = callableInsuranceBondId;
                }

                await _vaultRepository.CreateAsync(vault);

                await _auditTrail.LogVaultOperationAsync(vaultKoreId, "CreateSovereignVault", new
                {
                    ownerId = req.OwnerId,
                    jurisdiction = req.Jurisdiction,
                    initialBalance = req.InitialBalance,
                    threshold = req.MultiSigThreshold,
                    weeklyLimit = req.WeeklyLimit,
                    callableInsuranceBondId,
                    requestedBy = ctx.Peer
                });

                return new CreateSovereignVaultResponse
                {
                    Success = true,
                    VaultId = vaultKoreId,
                    CallableInsuranceBondId = callableInsuranceBondId
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("CreateSovereignVaultError", new { error = ex.Message, request = req });
                return new CreateSovereignVaultResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<GetAllVaultsByTypeResponse> GetAllVaultsByType(GetAllVaultsByTypeRequest req, ServerCallContext ctx)
        {
            try
            {
                var encryptedOwnerId = await _encryption.EncryptAsync(req.OwnerId);
                var vaults = await _vaultRepository.GetByOwnerIdAsync(encryptedOwnerId);

                var vaultGroups = vaults
                    .GroupBy(v => v.VaultType)
                    .Select(g => new VaultTypeGroup
                    {
                        VaultType = g.Key.ToString(),
                        Count = g.Count(),
                        Vaults = { g.Select(v => new VaultInfo
                        {
                            VaultId = v.Id,
                            Balance = v.Balance,
                            VaultType = v.VaultType.ToString(),
                            MultiSigThreshold = v.MultiSigThreshold,
                            AuthorizedSigners = { v.AuthorizedSigners },
                            Jurisdiction = v.Jurisdiction?.ToString() ?? "",
                            WeeklyLimit = v.WeeklyLimit,
                            IsLocked = v.IsLocked,
                            CreatedAt = v.CreatedAt.ToString("yyyy-MM-ddTHH:mm:ssZ")
                        }) }
                    })
                    .ToList();

                await _auditTrail.LogVaultOperationAsync("ALL", "GetAllVaultsByType", new
                {
                    ownerId = req.OwnerId,
                    vaultCount = vaults.Count(),
                    requestedBy = ctx.Peer?.ToString()
                });

                return new GetAllVaultsByTypeResponse
                {
                    Success = true,
                    VaultGroups = { vaultGroups }
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GetAllVaultsByTypeError", new { error = ex.Message, request = req });
                return new GetAllVaultsByTypeResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<RegisterBankAccountResponse> RegisterBankAccount(RegisterBankAccountRequest req, ServerCallContext ctx)
        {
            try
            {
                await _auditTrail.LogVaultOperationAsync(req.VaultId, "RegisterBankAccount", new
                {
                    bankName = req.BankName,
                    swiftCode = req.SwiftCode,
                    jurisdiction = req.Jurisdiction,
                    requestedBy = ctx.Peer
                });

                return new RegisterBankAccountResponse
                {
                    Success = true,
                    PairingId = _koreIdService.GenerateEntityKoreId()
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("RegisterBankAccountError", new { error = ex.Message, request = req });
                return new RegisterBankAccountResponse { Success = false, Error = ex.Message };
            }
        }

        public override async Task<ValidateJurisdictionComplianceResponse> ValidateJurisdictionCompliance(ValidateJurisdictionComplianceRequest req, ServerCallContext ctx)
        {
            try
            {
                var issues = new List<string>();
                var isCompliant = true;

                if (req.Amount > 500000000)
                {
                    issues.Add("Amount exceeds weekly limit");
                    isCompliant = false;
                }

                await _auditTrail.LogComplianceEventAsync($"{req.Jurisdiction}_COMPLIANCE", new
                {
                    vaultId = req.VaultId,
                    jurisdiction = req.Jurisdiction,
                    operationType = req.OperationType,
                    amount = req.Amount,
                    isCompliant,
                    issues,
                    requestedBy = ctx.Peer
                });

                return new ValidateJurisdictionComplianceResponse
                {
                    IsCompliant = isCompliant,
                    ComplianceIssues = { issues }
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ValidateJurisdictionComplianceError", new { error = ex.Message, request = req });
                return new ValidateJurisdictionComplianceResponse { IsCompliant = false, Error = ex.Message };
            }
        }

        public override async Task<GenerateCallableInsuranceBondResponse> GenerateCallableInsuranceBond(GenerateCallableInsuranceBondRequest req, ServerCallContext ctx)
        {
            try
            {
                var bondId = _koreIdService.GenerateCertificateKoreId();
                var bondCertificate = $"CALLABLE_INSURANCE_BOND_{bondId}_JURISDICTION_{req.Jurisdiction}_AMOUNT_{req.VaultBalance:F4}_ISSUED_{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ssZ}";

                await _auditTrail.LogComplianceEventAsync($"{req.Jurisdiction}_CALLABLE_BOND", new
                {
                    bondId,
                    vaultId = req.VaultId,
                    jurisdiction = req.Jurisdiction,
                    vaultBalance = req.VaultBalance,
                    bondCertificate,
                    requestedBy = ctx.Peer
                });

                return new GenerateCallableInsuranceBondResponse
                {
                    Success = true,
                    BondId = bondId,
                    BondCertificate = bondCertificate
                };
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("GenerateCallableInsuranceBondError", new { error = ex.Message, request = req });
                return new GenerateCallableInsuranceBondResponse { Success = false, Error = ex.Message };
            }
        }

        private async Task CreateMasterVaultSubVaultsAsync(VaultRecord masterVault)
        {
            var subVaults = new[]
            {
                new VaultRecord
                {
                    Id = _koreIdService.GenerateSpecialKoreId("INSTANT", "01"),
                    EncryptedOwnerId = masterVault.EncryptedOwnerId,
                    Balance = 75000000000.0,
                    VaultType = VaultType.Institutional,
                    IsPayLockXVault = false,
                    MultiSigThreshold = masterVault.MultiSigThreshold,
                    AuthorizedSigners = masterVault.AuthorizedSigners,
                    WeeklyLimit = masterVault.WeeklyLimit,
                    DailyLimit = masterVault.DailyLimit,
                    PerTxLimit = masterVault.PerTxLimit,
                    Jurisdiction = masterVault.Jurisdiction,
                    RegulatoryComplianceLevel = "INSTANT_LIQUIDITY",
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = "Created KV-INSTANT-75B sub-vault",
                    IsLocked = false
                },
                new VaultRecord
                {
                    Id = _koreIdService.GenerateSpecialKoreId("CRYPTO", "01"),
                    EncryptedOwnerId = masterVault.EncryptedOwnerId,
                    Balance = 90000000000.0,
                    VaultType = VaultType.Institutional,
                    IsPayLockXVault = false,
                    MultiSigThreshold = masterVault.MultiSigThreshold,
                    AuthorizedSigners = masterVault.AuthorizedSigners,
                    WeeklyLimit = masterVault.WeeklyLimit,
                    DailyLimit = masterVault.DailyLimit,
                    PerTxLimit = masterVault.PerTxLimit,
                    Jurisdiction = masterVault.Jurisdiction,
                    RegulatoryComplianceLevel = "CRYPTO_RESERVES",
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = "Created KV-CRYPTO-90B sub-vault",
                    IsLocked = false
                },
                new VaultRecord
                {
                    Id = _koreIdService.GenerateSpecialKoreId("COMPLIANCE", "01"),
                    EncryptedOwnerId = masterVault.EncryptedOwnerId,
                    Balance = 15000000000.0,
                    VaultType = VaultType.Institutional,
                    IsPayLockXVault = false,
                    MultiSigThreshold = masterVault.MultiSigThreshold,
                    AuthorizedSigners = masterVault.AuthorizedSigners,
                    WeeklyLimit = masterVault.WeeklyLimit,
                    DailyLimit = masterVault.DailyLimit,
                    PerTxLimit = masterVault.PerTxLimit,
                    Jurisdiction = masterVault.Jurisdiction,
                    RegulatoryComplianceLevel = "COMPLIANCE_RESERVE",
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = "Created KV-COMPLIANCE-15B sub-vault",
                    IsLocked = false
                }
            };

            foreach (var subVault in subVaults)
            {
                await _vaultRepository.CreateAsync(subVault);
                await _auditTrail.LogVaultOperationAsync(subVault.Id, "CreateMasterVaultSubVault", new
                {
                    subVaultId = subVault.Id,
                    vaultType = subVault.RegulatoryComplianceLevel,
                    balance = subVault.Balance,
                    auditTrail = subVault.AuditTrail
                });
            }
        }
    }
}
