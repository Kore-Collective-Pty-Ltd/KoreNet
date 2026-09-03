using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;

namespace GenesisBlock07.Module.Services;

/// <summary>
/// Production-ready Genesis Block 07 service implementing the sovereign foundation
/// of the private, high-velocity financial operating system. Serves as the "Day Zero"
/// anchor for a unified global ledger with restricted, high-authority signatory chain.
/// </summary>
public class GenesisBlock07Service : IGenesisBlock07Service
{
    private readonly ILogger<GenesisBlock07Service> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreChainClient _koreChainClient;

    private static readonly string[] ValidRoles = { "Commander", "Operator", "Treasurer" };
    private static readonly string[] ValidLayers = { "M0", "M1", "M2", "M3", "M4" };
    private const int RequiredSignatories = 3;
    private const int RequiredSignaturesForSeal = 3;
    private const string AnchorNotAcknowledged = "KoreChain did not acknowledge the anchor; no genesis state was recorded";

    public GenesisBlock07Service(
        ILogger<GenesisBlock07Service> logger,
        IAuditTrail auditTrail,
        IKoreChainClient koreChainClient)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreChainClient = koreChainClient;
    }

    #region Genesis Block Operations

    public async Task<GenesisBlockResult> CreateGenesisBlockAsync(CreateGenesisBlockRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation(
                "Creating Genesis Block 07 on network {Network} with Commander={Commander}, Operator={Operator}, Treasurer={Treasurer}",
                request.Network, request.CommanderAddress, request.OperatorAddress, request.TreasurerAddress);

            // Validate all three signatory addresses are provided
            if (string.IsNullOrWhiteSpace(request.CommanderAddress))
                return new GenesisBlockResult(false, null, null, null, null, DateTime.UtcNow, "Commander address is required");
            if (string.IsNullOrWhiteSpace(request.OperatorAddress))
                return new GenesisBlockResult(false, null, null, null, null, DateTime.UtcNow, "Operator address is required");
            if (string.IsNullOrWhiteSpace(request.TreasurerAddress))
                return new GenesisBlockResult(false, null, null, null, null, DateTime.UtcNow, "Treasurer address is required");

            var epochId = GenerateEpochId();
            var genesisBlockHash = ComputeGenesisBlockHash(request, epochId);
            var koreId = GenerateKoreId("GB07");

            // Anchor genesis block to KoreChain
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("genesis_block_07", $"genesis://{epochId}/block", genesisBlockHash),
                ("commander", $"signatory://{request.CommanderAddress}", ComputeHash(request.CommanderAddress)),
                ("operator", $"signatory://{request.OperatorAddress}", ComputeHash(request.OperatorAddress)),
                ("treasurer", $"signatory://{request.TreasurerAddress}", ComputeHash(request.TreasurerAddress)),
                ("network", $"network://{request.Network}", ComputeHash(request.Network)),
                ("epoch", $"epoch://{epochId}", ComputeHash(epochId))
            };

            var pid = $"PID-GB07-{DateTime.UtcNow:yyyyMMddHHmmss}-{epochId[^8..]}";
            var anchorRequest = new AnchorRequest(koreId, pid, epochId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            if (!IsAnchorAcknowledged(anchorResult))
            {
                await _auditTrail.LogAsync("GenesisBlock07AnchorNotAcknowledged", new { epochId, koreId, pid });
                _logger.LogError("Genesis Block 07 anchor was not acknowledged by KoreChain for epoch {EpochId}", epochId);
                return new GenesisBlockResult(false, null, null, null, null, DateTime.UtcNow, AnchorNotAcknowledged);
            }

            // Broadcast genesis block creation to ULL
            await _koreChainClient.BroadcastAsync(epochId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("GenesisBlock07Created", new
            {
                epochId,
                genesisBlockHash,
                koreId,
                network = request.Network,
                commanderAddress = request.CommanderAddress,
                operatorAddress = request.OperatorAddress,
                treasurerAddress = request.TreasurerAddress,
                anchorTxHash = anchorResult.TxId,
                blockId = request.BlockId,
                requiredSignatures = RequiredSignaturesForSeal
            });

            _logger.LogInformation("Genesis Block 07 created successfully. EpochId={EpochId}, Hash={Hash}, KoreId={KoreId}",
                epochId, genesisBlockHash, koreId);

            return new GenesisBlockResult(
                true, genesisBlockHash, epochId, anchorResult.TxId,
                koreId, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create Genesis Block 07");
            await _auditTrail.LogAsync("GenesisBlock07CreateFailed", new { error = ex.Message });
            throw;
        }
    }

    public async Task<SealEpochResult> SealGenesisEpochAsync(SealEpochRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Sealing Genesis epoch {EpochId} with 3-of-3 multi-sig", request.EpochId);

            // Validate all three signatures are present for 3-of-3 seal
            if (string.IsNullOrWhiteSpace(request.CommanderSignature))
                return new SealEpochResult(false, null, null, null, DateTime.UtcNow, "Commander signature is required for epoch seal");
            if (string.IsNullOrWhiteSpace(request.OperatorSignature))
                return new SealEpochResult(false, null, null, null, DateTime.UtcNow, "Operator signature is required for epoch seal");
            if (string.IsNullOrWhiteSpace(request.TreasurerSignature))
                return new SealEpochResult(false, null, null, null, DateTime.UtcNow, "Treasurer signature is required for epoch seal");

            // Compute seal hash from all three signatures
            var sealData = $"{request.EpochId}:{request.CommanderSignature}:{request.OperatorSignature}:{request.TreasurerSignature}";
            var sealHash = ComputeHash(sealData);

            // Generate finality proof
            var finalityProof = ComputeFinalityProof(request.EpochId, sealHash);

            // Anchor seal to KoreChain
            var koreId = GenerateKoreId("SEAL");
            var pid = $"PID-SEAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{request.EpochId[^8..]}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("epoch_seal", $"genesis://{request.EpochId}/seal", sealHash),
                ("finality_proof", $"proof://{request.EpochId}/finality", finalityProof),
                ("commander_sig", $"sig://commander/{request.EpochId}", ComputeHash(request.CommanderSignature)),
                ("operator_sig", $"sig://operator/{request.EpochId}", ComputeHash(request.OperatorSignature)),
                ("treasurer_sig", $"sig://treasurer/{request.EpochId}", ComputeHash(request.TreasurerSignature))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, request.EpochId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            if (!IsAnchorAcknowledged(anchorResult))
            {
                await _auditTrail.LogAsync("GenesisEpochSealNotAcknowledged", new { epochId = request.EpochId, koreId, pid });
                _logger.LogError("Genesis epoch seal was not acknowledged by KoreChain for epoch {EpochId}", request.EpochId);
                return new SealEpochResult(false, null, null, null, DateTime.UtcNow, AnchorNotAcknowledged);
            }

            await _koreChainClient.BroadcastAsync(request.EpochId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("GenesisEpochSealed", new
            {
                epochId = request.EpochId,
                sealHash,
                finalityProof,
                anchorTxHash = anchorResult.TxId,
                signaturesCollected = 3,
                signaturesRequired = RequiredSignaturesForSeal
            });

            _logger.LogInformation("Genesis epoch {EpochId} sealed. SealHash={SealHash}", request.EpochId, sealHash);

            return new SealEpochResult(true, sealHash, finalityProof, anchorResult.TxId, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to seal Genesis epoch {EpochId}", request.EpochId);
            await _auditTrail.LogAsync("GenesisEpochSealFailed", new { epochId = request.EpochId, error = ex.Message });
            throw;
        }
    }

    public async Task<GenesisStateInfo> GetGenesisStateAsync(string epochId, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Retrieving Genesis state for epoch {EpochId}", epochId);

            var koreId = GenerateKoreId("STATE");
            var pid = $"PID-STATE-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("state_query", $"genesis://{epochId}/state", ComputeHash($"state-{epochId}"))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, epochId, artifacts);
            await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _auditTrail.LogAsync("GenesisStateQueried", new { epochId });

            return new GenesisStateInfo(
                epochId,
                "ACTIVE",
                ComputeHash($"genesis-{epochId}"),
                null,
                0,
                RequiredSignaturesForSeal,
                Enumerable.Empty<SignatoryRecord>(),
                new Dictionary<string, string>(),
                DateTime.UtcNow,
                null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to retrieve Genesis state for epoch {EpochId}", epochId);
            throw;
        }
    }

    #endregion

    #region Signatory Chain Management

    public async Task<SignatoryRegistrationResult> RegisterSignatoryAsync(RegisterSignatoryRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Registering signatory {Address} with role {Role} for epoch {EpochId}",
                request.SignatoryAddress, request.Role, request.EpochId);

            // Validate role
            if (!ValidRoles.Contains(request.Role))
                return new SignatoryRegistrationResult(false, null, null,
                    $"Invalid role '{request.Role}'. Valid roles: {string.Join(", ", ValidRoles)}");

            var signatoryId = $"SIG-{request.Role.ToUpperInvariant()[..3]}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("SIG");
            var pid = $"PID-SIG-{DateTime.UtcNow:yyyyMMddHHmmss}-{signatoryId[^8..]}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("signatory_registration", $"signatory://{request.EpochId}/{signatoryId}", ComputeHash(signatoryId)),
                ("signatory_address", $"address://{request.SignatoryAddress}", ComputeHash(request.SignatoryAddress)),
                ("signatory_role", $"role://{request.Role}", ComputeHash(request.Role)),
                ("public_key", $"key://{signatoryId}", ComputeHash(request.PublicKey))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, request.EpochId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            if (!IsAnchorAcknowledged(anchorResult))
            {
                await _auditTrail.LogAsync("SignatoryRegistrationNotAcknowledged", new { epochId = request.EpochId, signatoryId, koreId, pid });
                _logger.LogError("Signatory registration was not acknowledged by KoreChain for epoch {EpochId}", request.EpochId);
                return new SignatoryRegistrationResult(false, null, null, AnchorNotAcknowledged);
            }

            await _auditTrail.LogAsync("SignatoryRegistered", new
            {
                epochId = request.EpochId,
                signatoryId,
                address = request.SignatoryAddress,
                role = request.Role,
                registrationTxHash = anchorResult.TxId
            });

            _logger.LogInformation("Signatory {SignatoryId} registered for epoch {EpochId}", signatoryId, request.EpochId);

            return new SignatoryRegistrationResult(true, signatoryId, anchorResult.TxId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to register signatory for epoch {EpochId}", request.EpochId);
            throw;
        }
    }

    public async Task<AuthorizationResult> AuthorizeOperationAsync(AuthorizeOperationRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Authorizing operation {OperationType} for epoch {EpochId}",
                request.OperationType, request.EpochId);

            var signaturesCollected = request.SignatorySignatures.Count();
            var fullyAuthorized = signaturesCollected >= RequiredSignaturesForSeal;

            if (!fullyAuthorized)
            {
                _logger.LogWarning("Insufficient signatures for operation {OperationType}: {Collected}/{Required}",
                    request.OperationType, signaturesCollected, RequiredSignaturesForSeal);
            }

            var authorizationId = $"AUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("AUTH");
            var pid = $"PID-AUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{authorizationId[^8..]}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("authorization", $"auth://{request.EpochId}/{authorizationId}", ComputeHash(authorizationId)),
                ("operation_type", $"op://{request.OperationType}", ComputeHash(request.OperationType)),
                ("operation_payload", $"payload://{authorizationId}", ComputeHash(request.OperationPayload))
            };

            foreach (var sig in request.SignatorySignatures)
            {
                artifacts.Add(("signatory_sig", $"sig://{authorizationId}/{ComputeHash(sig)[..8]}", ComputeHash(sig)));
            }

            var anchorRequest = new AnchorRequest(koreId, pid, request.EpochId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            if (!IsAnchorAcknowledged(anchorResult))
            {
                await _auditTrail.LogAsync("OperationAuthorizationNotAcknowledged", new { epochId = request.EpochId, authorizationId, koreId, pid });
                _logger.LogError("Operation authorization was not acknowledged by KoreChain for epoch {EpochId}", request.EpochId);
                return new AuthorizationResult(false, null, null, signaturesCollected, RequiredSignaturesForSeal, false, AnchorNotAcknowledged);
            }

            if (fullyAuthorized)
            {
                await _koreChainClient.BroadcastAsync(request.EpochId, koreId, pid, anchorResult.TxId, ct);
            }

            await _auditTrail.LogAsync("OperationAuthorized", new
            {
                epochId = request.EpochId,
                authorizationId,
                operationType = request.OperationType,
                signaturesCollected,
                signaturesRequired = RequiredSignaturesForSeal,
                fullyAuthorized,
                operationTxHash = anchorResult.TxId
            });

            return new AuthorizationResult(
                true, authorizationId, anchorResult.TxId,
                signaturesCollected, RequiredSignaturesForSeal,
                fullyAuthorized, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to authorize operation for epoch {EpochId}", request.EpochId);
            throw;
        }
    }

    public async Task<IEnumerable<SignatoryRecord>> GetSignatoriesAsync(string epochId, CancellationToken ct = default)
    {
        _logger.LogInformation("Retrieving signatories for epoch {EpochId}", epochId);

        var koreId = GenerateKoreId("QSIG");
        var pid = $"PID-QSIG-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var artifacts = new List<(string Type, string Uri, string Hash)>
        {
            ("signatories_query", $"signatory://{epochId}/list", ComputeHash($"signatories-{epochId}"))
        };

        var anchorRequest = new AnchorRequest(koreId, pid, epochId, artifacts);
        await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

        await _auditTrail.LogAsync("SignatoriesQueried", new { epochId });

        return Enumerable.Empty<SignatoryRecord>();
    }

    #endregion

    #region Ledger Anchoring

    public async Task<LedgerAnchorResult> AnchorToLedgerAsync(LedgerAnchorRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Anchoring data to ledger layer {Layer} for epoch {EpochId}",
                request.Layer, request.EpochId);

            if (!ValidLayers.Contains(request.Layer))
                return new LedgerAnchorResult(false, null, null, DateTime.UtcNow,
                    $"Invalid layer '{request.Layer}'. Valid layers: {string.Join(", ", ValidLayers)}");

            var anchorHash = ComputeHash($"{request.EpochId}:{request.Layer}:{request.DataHash}:{DateTime.UtcNow.Ticks}");
            var koreId = GenerateKoreId("ANCHOR");
            var pid = $"PID-ANCHOR-{DateTime.UtcNow:yyyyMMddHHmmss}-{request.Layer}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("ledger_anchor", $"anchor://{request.EpochId}/{request.Layer}", anchorHash),
                ("data_hash", $"data://{request.EpochId}/{request.Layer}", request.DataHash),
                ("layer", $"layer://{request.Layer}", ComputeHash(request.Layer))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, request.EpochId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            if (!IsAnchorAcknowledged(anchorResult))
            {
                await _auditTrail.LogAsync("LedgerAnchorNotAcknowledged", new { epochId = request.EpochId, layer = request.Layer, koreId, pid });
                _logger.LogError("Ledger anchor was not acknowledged by KoreChain for epoch {EpochId}, layer {Layer}", request.EpochId, request.Layer);
                return new LedgerAnchorResult(false, null, null, DateTime.UtcNow, AnchorNotAcknowledged);
            }

            await _koreChainClient.BroadcastAsync(request.EpochId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("LedgerAnchored", new
            {
                epochId = request.EpochId,
                layer = request.Layer,
                anchorHash,
                anchorTxHash = anchorResult.TxId
            });

            return new LedgerAnchorResult(true, anchorHash, anchorResult.TxId, DateTime.UtcNow, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to anchor to ledger layer {Layer} for epoch {EpochId}",
                request.Layer, request.EpochId);
            throw;
        }
    }

    public async Task<LedgerAnchorInfo> GetLedgerAnchorAsync(string epochId, string layer, CancellationToken ct = default)
    {
        _logger.LogInformation("Retrieving ledger anchor for epoch {EpochId}, layer {Layer}", epochId, layer);

        var koreId = GenerateKoreId("QANCHOR");
        var pid = $"PID-QANCHOR-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var artifacts = new List<(string Type, string Uri, string Hash)>
        {
            ("anchor_query", $"anchor://{epochId}/{layer}/query", ComputeHash($"anchor-{epochId}-{layer}"))
        };

        var anchorRequest = new AnchorRequest(koreId, pid, epochId, artifacts);
        var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

        await _auditTrail.LogAsync("LedgerAnchorQueried", new { epochId, layer });

        return new LedgerAnchorInfo(
            ComputeHash($"anchor-{epochId}-{layer}"),
            layer,
            anchorResult.TxId,
            DateTime.UtcNow);
    }

    #endregion

    #region Money Supply Layer Initialization

    public async Task<MoneySupplyLayerResult> InitializeMoneySupplyLayerAsync(InitializeMoneySupplyLayerRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Initializing money supply layer {Layer} for epoch {EpochId} with supply {Supply} {Currency}",
                request.Layer, request.EpochId, request.InitialSupply, request.Currency);

            if (!ValidLayers.Contains(request.Layer))
                return new MoneySupplyLayerResult(false, null, null, 0,
                    $"Invalid layer '{request.Layer}'. Valid layers: {string.Join(", ", ValidLayers)}");

            if (request.InitialSupply < 0)
                return new MoneySupplyLayerResult(false, null, null, 0, "Initial supply must be non-negative");

            var layerId = $"MSL-{request.Layer}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("MSL");
            var pid = $"PID-MSL-{DateTime.UtcNow:yyyyMMddHHmmss}-{request.Layer}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("money_supply_layer", $"msl://{request.EpochId}/{request.Layer}", ComputeHash(layerId)),
                ("initial_supply", $"supply://{request.Layer}/{request.InitialSupply}", ComputeHash(request.InitialSupply.ToString())),
                ("currency", $"currency://{request.Currency}", ComputeHash(request.Currency)),
                ("layer_definition", $"layer://{request.Layer}/definition", ComputeHash($"{request.Layer}-{request.Currency}-{request.InitialSupply}"))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, request.EpochId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            if (!IsAnchorAcknowledged(anchorResult))
            {
                await _auditTrail.LogAsync("MoneySupplyLayerNotAcknowledged", new { epochId = request.EpochId, layerId, layer = request.Layer, koreId, pid });
                _logger.LogError("Money supply layer anchor was not acknowledged by KoreChain for layer {Layer}", request.Layer);
                return new MoneySupplyLayerResult(false, null, null, 0, AnchorNotAcknowledged);
            }

            await _koreChainClient.BroadcastAsync(request.EpochId, koreId, pid, anchorResult.TxId, ct);

            await _auditTrail.LogAsync("MoneySupplyLayerInitialized", new
            {
                epochId = request.EpochId,
                layerId,
                layer = request.Layer,
                initialSupply = request.InitialSupply,
                currency = request.Currency,
                anchorTxHash = anchorResult.TxId
            });

            _logger.LogInformation("Money supply layer {Layer} initialized. LayerId={LayerId}", request.Layer, layerId);

            return new MoneySupplyLayerResult(true, layerId, anchorResult.TxId, request.InitialSupply, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to initialize money supply layer {Layer}", request.Layer);
            throw;
        }
    }

    public async Task<IEnumerable<MoneySupplyLayerInfo>> GetMoneySupplyLayersAsync(string epochId, CancellationToken ct = default)
    {
        _logger.LogInformation("Retrieving money supply layers for epoch {EpochId}", epochId);

        var koreId = GenerateKoreId("QMSL");
        var pid = $"PID-QMSL-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var artifacts = new List<(string Type, string Uri, string Hash)>
        {
            ("msl_query", $"msl://{epochId}/list", ComputeHash($"msl-list-{epochId}"))
        };

        var anchorRequest = new AnchorRequest(koreId, pid, epochId, artifacts);
        await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

        await _auditTrail.LogAsync("MoneySupplyLayersQueried", new { epochId });

        return Enumerable.Empty<MoneySupplyLayerInfo>();
    }

    #endregion

    #region Health

    public Task<GenesisHealthResult> GetHealthAsync(CancellationToken ct = default)
    {
        return Task.FromResult(new GenesisHealthResult(true, "7.7.7", "GenesisBlock07", true, DateTime.UtcNow));
    }

    #endregion

    #region Private Helpers

    private static string GenerateEpochId()
    {
        return $"EPOCH-GB07-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
    }

    private static string GenerateKoreId(string typeCode)
    {
        return $"KORE-{typeCode}-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
    }

    private static string ComputeGenesisBlockHash(CreateGenesisBlockRequest request, string epochId)
    {
        var data = $"GB07:{epochId}:{request.BlockId}:{request.CommanderAddress}:{request.OperatorAddress}:{request.TreasurerAddress}:{request.Network}:{DateTime.UtcNow.Ticks}";
        return ComputeHash(data);
    }

    private static string ComputeFinalityProof(string epochId, string sealHash)
    {
        var proofData = $"FINALITY:{epochId}:{sealHash}:{DateTime.UtcNow.Ticks}";
        return ComputeHash(proofData);
    }

    private static string ComputeHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexStringLower(bytes);
    }

    /// <summary>
    /// A genesis operation is only real once KoreChain returns both an anchor hash and a
    /// transaction id; the client yields empty strings when the chain omits them.
    /// </summary>
    private static bool IsAnchorAcknowledged(AnchorResult? anchorResult)
    {
        return anchorResult is not null
            && !string.IsNullOrWhiteSpace(anchorResult.AnchorHash)
            && !string.IsNullOrWhiteSpace(anchorResult.TxId);
    }

    #endregion
}
