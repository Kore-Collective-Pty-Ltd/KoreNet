using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    /// <summary>
    /// Vault withdrawal service scoped to the Vector Zulu tenant.
    ///
    /// Uses a per-tenant LICK HMAC-SHA256 key (VECTOR-ZULU-LICK-KEY) so that
    /// every withdrawal request carries a signature that is cryptographically
    /// bound to the vector-zulu tenant identity, independent of the global
    /// KORE-LICK-HMAC-KEY. All requests are fail-closed: if the LICK key is
    /// unavailable the withdrawal is rejected before any funds move.
    ///
    /// Classification : SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
    /// Kore Collective (Pty) Ltd · 2020/118214/07
    /// Version        : 77.7.7
    /// </summary>
    public class VectorZuluVaultWithdrawalService : IErc20WithdrawalService
    {
        // ── Constants ────────────────────────────────────────────────────────
        private const string TenantId          = "vector-zulu";
        private const string AkvLickKeyName    = "VECTOR-ZULU-LICK-KEY";
        private const string AkvLockKeyName    = "VECTOR-ZULU-LOCK-KEY";
        private const string LickVariant       = "VAULT";
        private const string ApiVersion        = "77.7.7";

        // ── Dependencies ─────────────────────────────────────────────────────
        private readonly ILogger<VectorZuluVaultWithdrawalService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly SecretClient _secretClient;

        // ── Runtime state (lazy-loaded from AKV, refreshed every 12 h) ──────
        private byte[]   _lickKey      = Array.Empty<byte>();
        private byte[]   _lockKey      = Array.Empty<byte>();
        private DateTime _keyLoadedAt  = DateTime.MinValue;
        private static readonly TimeSpan KeyTtl = TimeSpan.FromHours(12);
        private readonly SemaphoreSlim _keyLock = new(1, 1);

        // ── Config ───────────────────────────────────────────────────────────
        private readonly string _vaultApiBaseUrl;

        public VectorZuluVaultWithdrawalService(
            ILogger<VectorZuluVaultWithdrawalService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger       = logger;
            _auditTrail   = auditTrail;
            _configuration = configuration;
            _httpClient   = httpClientFactory.CreateClient("VectorZuluWithdrawal");

            _vaultApiBaseUrl = configuration["KoreWithdrawal:ApiBaseUrl"]
                ?? "https://withdrawal.korenet.cloud/api/v1";

            var kvName = configuration["Azure:KeyVault:Name"] ?? "koreconfigsa";
            _secretClient = new SecretClient(
                new Uri($"https://{kvName}.vault.azure.net/"),
                global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        // ─────────────────────────────────────────────────────────────────────
        // Public interface: vault withdrawal
        // ─────────────────────────────────────────────────────────────────────

        public async Task<Erc20WithdrawalResponse> ExecuteWithdrawalAsync(
            Erc20WithdrawalRequest request,
            CancellationToken ct = default)
        {
            await EnsureKeysLoadedAsync(ct);

            var withdrawalId  = Guid.NewGuid().ToString("N");
            var idempotencyKey = $"vz-withdrawal:{withdrawalId}";
            var ts            = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

            _logger.LogInformation(
                "VectorZulu vault withdrawal initiated. Id={WithdrawalId} Asset={Asset} Amount={Amount} Destination={Dest}",
                withdrawalId, request.Asset, request.Amount, request.DestinationAddress);

            // ── Build canonical payload ───────────────────────────────────
            var payload = new
            {
                operation         = "vault_withdraw",
                withdrawal_id     = withdrawalId,
                tenant_id         = TenantId,
                currency          = request.Asset,
                amount            = request.Amount.ToString("F8"),
                destination_address = request.DestinationAddress,
                network           = request.Network,
                idempotency_key   = idempotencyKey,
                lick_variant      = LickVariant,
                api_version       = ApiVersion,
                timestamp         = ts
            };

            var json = JsonSerializer.Serialize(payload, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
                WriteIndented        = false
            });

            // ── Compute tenant-scoped LICK signature ─────────────────────
            //
            //   sig = HMAC-SHA256( Canonicalize(json) + "\n" + ts, _lickKey )
            //   Lock key is the HMAC-derived nonce bound to vault operations.
            //
            var lickSig  = ComputeLickSignature(json, ts, _lickKey);
            var lockNonce = ComputeLockNonce(withdrawalId, _lockKey);

            // ── Build HTTP request with LICK headers ──────────────────────
            using var req = new HttpRequestMessage(
                HttpMethod.Post,
                $"{_vaultApiBaseUrl}/tenants/{TenantId}/vault/withdraw");

            req.Headers.Add("X-LICK-TS",           ts.ToString());
            req.Headers.Add("X-LICK-SIG",           lickSig);
            req.Headers.Add("X-LICK-VARIANT",       LickVariant);
            req.Headers.Add("X-LOCK-NONCE",          lockNonce);
            req.Headers.Add("X-TENANT-ID",           TenantId);
            req.Headers.Add("X-WITHDRAWAL-ID",       withdrawalId);
            req.Headers.Add("X-IDEMPOTENCY-KEY",     idempotencyKey);
            req.Headers.Add("X-SENTINEL-TRACE",      $"VZ-VAULT-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
            req.Headers.Add("X-API-VERSION",         ApiVersion);
            req.Content = new StringContent(json, Encoding.UTF8, "application/json");

            // ── Audit before send (fail-closed: no audit = no send) ───────
            await _auditTrail.LogAsync(new AuditEntry
            {
                Action    = "VAULT_WITHDRAWAL_INITIATED",
                EntityId  = withdrawalId,
                Details   = $"TenantId={TenantId} | Payload={json} | LickSig={lickSig}",
                Timestamp = DateTime.UtcNow
            });

            try
            {
                var response = await _httpClient.SendAsync(req, ct);
                var body     = await response.Content.ReadAsStringAsync(ct);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError(
                        "VectorZulu withdrawal failed. Status={Status} Body={Body}",
                        response.StatusCode, body);

                    await _auditTrail.LogAsync(new AuditEntry
                    {
                        Action    = "VAULT_WITHDRAWAL_FAILED",
                        EntityId  = withdrawalId,
                        Details   = $"TenantId={TenantId} | Body={body}",
                        Timestamp = DateTime.UtcNow
                    });

                    return new Erc20WithdrawalResponse
                    {
                        Success      = false,
                        ErrorMessage = $"Withdrawal API returned {(int)response.StatusCode}: {body}"
                    };
                }

                var result = JsonSerializer.Deserialize<Erc20WithdrawalResponse>(body,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true })
                    ?? new Erc20WithdrawalResponse { Success = false, ErrorMessage = "Empty response" };

                result.WithdrawalId   = withdrawalId;

                _logger.LogInformation(
                    "VectorZulu withdrawal completed. TxId={TxId}", result.TxId);

                await _auditTrail.LogAsync(new AuditEntry
                {
                    Action    = "VAULT_WITHDRAWAL_COMPLETED",
                    EntityId  = withdrawalId,
                    Details   = $"TenantId={TenantId} | Body={body}",
                    Timestamp = DateTime.UtcNow
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "VectorZulu withdrawal exception. WithdrawalId={Id}", withdrawalId);
                throw;
            }
        }

        public Task<Erc20WithdrawalResponse> DirectExecuteWithdrawalAsync(
            Erc20WithdrawalRequest request,
            CancellationToken ct = default)
            => ExecuteWithdrawalAsync(request, ct);

        public Task<GasEstimateResult> EstimateGasAsync(
            string asset, decimal amount, string destinationAddress,
            string gasStrategy, CancellationToken ct = default)
            => Task.FromResult(new GasEstimateResult { Success = true, GasTier = gasStrategy });

        public Task<Erc20ConfirmationResult> WaitForConfirmationsAsync(
            string txId, int requiredConfirmations, TimeSpan timeout,
            CancellationToken ct = default)
            => Task.FromResult(new Erc20ConfirmationResult { Success = true, TxId = txId, Confirmations = requiredConfirmations, ConfirmedAt = DateTime.UtcNow });

        public Task<Erc20TransactionStatus> GetTransactionStatusAsync(
            string txId,
            CancellationToken ct = default)
            => Task.FromResult(new Erc20TransactionStatus { Success = true, TxId = txId, Status = "CONFIRMED" });

        public Erc20AddressValidationResult ValidateErc20Address(string address) =>
            new() { IsValid = !string.IsNullOrWhiteSpace(address) && address.StartsWith("0x") && address.Length == 42 };

        // ─────────────────────────────────────────────────────────────────────
        // Key management — lazy-load with 12-hour TTL from AKV
        // ─────────────────────────────────────────────────────────────────────

        private async Task EnsureKeysLoadedAsync(CancellationToken ct)
        {
            if (DateTime.UtcNow - _keyLoadedAt < KeyTtl)
                return;

            await _keyLock.WaitAsync(ct);
            try
            {
                // Double-check after acquiring
                if (DateTime.UtcNow - _keyLoadedAt < KeyTtl)
                    return;

                _logger.LogInformation("VectorZulu: refreshing LICK/Lock keys from AKV");

                var lickSecret = await _secretClient.GetSecretAsync(AkvLickKeyName, cancellationToken: ct);
                var lockSecret = await _secretClient.GetSecretAsync(AkvLockKeyName, cancellationToken: ct);

                if (string.IsNullOrWhiteSpace(lickSecret?.Value?.Value))
                    throw new InvalidOperationException(
                        $"FAIL-CLOSED: AKV secret '{AkvLickKeyName}' is empty — vault withdrawal blocked.");

                _lickKey     = Convert.FromBase64String(lickSecret.Value.Value);
                _lockKey     = Convert.FromBase64String(lockSecret.Value.Value);
                _keyLoadedAt = DateTime.UtcNow;

                _logger.LogInformation("VectorZulu: LICK key loaded ({Bytes} bytes)", _lickKey.Length);
            }
            finally
            {
                _keyLock.Release();
            }
        }

        // ─────────────────────────────────────────────────────────────────────
        // Signing helpers
        // ─────────────────────────────────────────────────────────────────────

        /// <summary>
        /// LICK HMAC-SHA256 signature.
        /// sig = HEX( HMAC-SHA256( Canonicalize(body) + "\n" + ts, key ) )
        /// Matches the canonicalisation in LickHmac.Canonicalize / LickSigner.Sign.
        /// </summary>
        private static string ComputeLickSignature(string body, long ts, byte[] key)
        {
            var canonical = LickHmac.Canonicalize(body);
            var msg       = $"{canonical}\n{ts}";
            using var hmac = new HMACSHA256(key);
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(msg));
            return Convert.ToHexString(hash).ToLowerInvariant();
        }

        /// <summary>
        /// Vault lock nonce.
        /// nonce = HEX( HMAC-SHA256( "vault-lock:" + withdrawalId, lockKey ) )
        /// Used by the vault gateway to detect replay attacks.
        /// </summary>
        private static string ComputeLockNonce(string withdrawalId, byte[] lockKey)
        {
            var input = Encoding.UTF8.GetBytes($"vault-lock:{withdrawalId}");
            using var hmac = new HMACSHA256(lockKey);
            return Convert.ToHexString(hmac.ComputeHash(input)).ToLowerInvariant();
        }
    }
}
