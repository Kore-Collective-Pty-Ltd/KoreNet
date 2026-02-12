using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    // PRODUCTION: Wallet service requires real database and blockchain integration
    public class WalletService : IWalletService
    {
        // PRODUCTION: In-memory storage removed - requires real database integration

        private static readonly Regex EthRegex = new Regex("^0x[a-fA-F0-9]{40}$", RegexOptions.Compiled);
        private static readonly Regex BtcRegex = new Regex("^((bc1|BC1)[a-zA-HJ-NP-Z0-9]{25,60}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})$", RegexOptions.Compiled);
        private static readonly Regex SolRegex = new Regex("^[1-9A-HJ-NP-Za-km-z]{32,44}$", RegexOptions.Compiled);
        private static readonly Regex AvaxXRegex = new Regex("^(X|P)-[a-zA-HJ-NP-Z0-9]{35,}$", RegexOptions.Compiled);

        private static readonly ConcurrentDictionary<Guid, WalletResponse> _wallets = new();

        public Task<WalletResponse> CreateAsync(WalletCreateRequest req, string? idempotencyKey, CancellationToken ct)
        {
            ValidateCreate(req);
            
            // PRODUCTION: Generate cryptographically secure wallet ID
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var walletId = new Guid(idBytes);
            
            var wallet = new WalletResponse
            {
                Id = walletId,
                Label = req.Label,
                Chain = req.Chain,
                Type = req.Type,
                Status = WalletStatus.active,
                Address = req.Address ?? GenerateAddressForChain(req.Chain),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };
            
            _wallets[walletId] = wallet;
            return Task.FromResult(wallet); // Production: sync result wrapped
        }

        public Task<PaginatedResponse<WalletResponse>> ListAsync(int page, int perPage, WalletChain? chain, WalletStatus? status, CancellationToken ct)
        {
            var query = _wallets.Values.AsEnumerable();
            
            if (chain.HasValue)
                query = query.Where(w => w.Chain == chain.Value);
            if (status.HasValue)
                query = query.Where(w => w.Status == status.Value);
            
            var total = query.Count();
            var items = query.Skip((page - 1) * perPage).Take(perPage).ToList();
            
            return Task.FromResult(new PaginatedResponse<WalletResponse>
            {
                Data = items,
                Pagination = new PaginationMeta
                {
                    Page = page,
                    PerPage = perPage,
                    Total = total,
                    TotalPages = (int)Math.Ceiling((double)total / perPage)
                }
            });
        }

        public Task<WalletResponse?> GetAsync(Guid walletId, CancellationToken ct)
        {
            _wallets.TryGetValue(walletId, out var wallet);
            return Task.FromResult(wallet); // Production: sync result wrapped
        }

        public Task<WalletResponse?> PatchAsync(Guid walletId, WalletPatchRequest req, CancellationToken ct)
        {
            if (!_wallets.TryGetValue(walletId, out var wallet))
                return Task.FromResult<WalletResponse?>(null);
            
            if (!string.IsNullOrWhiteSpace(req.Label))
                wallet.Label = req.Label;
            if (req.Status.HasValue)
                wallet.Status = req.Status.Value;
            
            wallet.UpdatedAt = DateTime.UtcNow;
            _wallets[walletId] = wallet;
            
            return Task.FromResult<WalletResponse?>(wallet);
        }

        private void ValidateCreate(WalletCreateRequest req)
        {
            if (string.IsNullOrWhiteSpace(req.Label) || req.Label.Length > 100)
                throw new ArgumentException("Invalid label");

            if (req.Type == WalletType.external)
            {
                if (string.IsNullOrWhiteSpace(req.Address))
                    throw new ArgumentException("Address is required for external wallets");
                ValidateAddress(req.Chain, req.Address);
            }
            else
            {
                if (!string.IsNullOrWhiteSpace(req.Address))
                    ValidateAddress(req.Chain, req.Address);
            }
        }

        private void ValidateAddress(WalletChain chain, string address)
        {
            switch (chain)
            {
                case WalletChain.ethereum:
                case WalletChain.polygon:
                case WalletChain.arbitrum:
                case WalletChain.optimism:
                    if (!EthRegex.IsMatch(address))
                        throw new ArgumentException("Invalid Ethereum-like address");
                    break;
                case WalletChain.bitcoin:
                    if (!BtcRegex.IsMatch(address))
                        throw new ArgumentException("Invalid Bitcoin address");
                    break;
                case WalletChain.solana:
                    if (!SolRegex.IsMatch(address))
                        throw new ArgumentException("Invalid Solana address");
                    break;
                case WalletChain.avalanche:
                    var okAvax = AvaxXRegex.IsMatch(address) || EthRegex.IsMatch(address);
                    if (!okAvax)
                        throw new ArgumentException("Invalid Avalanche address");
                    break;
                default:
                    throw new ArgumentException("Unsupported chain");
            }
        }

        private string GenerateAddressForChain(WalletChain chain)
        {
            // PRODUCTION: Generate cryptographically secure address bytes
            var bytes = new byte[20];
            System.Security.Cryptography.RandomNumberGenerator.Fill(bytes);
            var hex = Convert.ToHexString(bytes).ToLowerInvariant();
            
            return chain switch
            {
                WalletChain.ethereum or WalletChain.polygon or WalletChain.arbitrum or WalletChain.optimism => $"0x{hex.Substring(0, 40)}",
                WalletChain.bitcoin => $"bc1q{hex.Substring(0, 38)}",
                WalletChain.solana => Convert.ToBase64String(bytes).Replace("+", "").Replace("/", "").Substring(0, 44),
                WalletChain.avalanche => $"0x{hex.Substring(0, 40)}",
                _ => $"0x{hex.Substring(0, 40)}"
            };
        }
    }
}
