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
    public class WalletService : IWalletService
    {
        private readonly ConcurrentDictionary<Guid, WalletResponse> _store = new();
        private readonly ConcurrentDictionary<string, Guid> _idem = new();

        private static readonly Regex EthRegex = new Regex("^0x[a-fA-F0-9]{40}$", RegexOptions.Compiled);
        private static readonly Regex BtcRegex = new Regex("^((bc1|BC1)[a-zA-HJ-NP-Z0-9]{25,60}|[13][a-km-zA-HJ-NP-Z1-9]{25,34})$", RegexOptions.Compiled);
        private static readonly Regex SolRegex = new Regex("^[1-9A-HJ-NP-Za-km-z]{32,44}$", RegexOptions.Compiled);
        private static readonly Regex AvaxXRegex = new Regex("^(X|P)-[a-zA-HJ-NP-Z0-9]{35,}$", RegexOptions.Compiled);

        public Task<WalletResponse> CreateAsync(WalletCreateRequest req, string? idempotencyKey, CancellationToken ct)
        {
            ValidateCreate(req);

            if (!string.IsNullOrWhiteSpace(idempotencyKey) && _idem.TryGetValue(idempotencyKey, out var existingId))
            {
                if (_store.TryGetValue(existingId, out var existing))
                    return Task.FromResult(existing);
            }

            var id = Guid.NewGuid();
            var now = DateTime.UtcNow;

            var address = req.Address ?? GenerateAddressPlaceholder(req.Chain);

            var wallet = new WalletResponse
            {
                Id = id,
                Label = req.Label,
                Type = req.Type,
                Chain = req.Chain,
                Address = address,
                Status = WalletStatus.active,
                CreatedAt = now,
                UpdatedAt = now,
                Balance = "0"
            };

            _store[id] = wallet;
            if (!string.IsNullOrWhiteSpace(idempotencyKey))
                _idem[idempotencyKey] = id;

            return Task.FromResult(wallet);
        }

        public Task<PaginatedResponse<WalletResponse>> ListAsync(int page, int perPage, WalletChain? chain, WalletStatus? status, CancellationToken ct)
        {
            page = Math.Max(1, page);
            perPage = Math.Clamp(perPage, 1, 100);

            IEnumerable<WalletResponse> q = _store.Values;

            if (chain.HasValue)
                q = q.Where(w => w.Chain == chain.Value);
            if (status.HasValue)
                q = q.Where(w => w.Status == status.Value);

            var total = q.Count();
            var totalPages = Math.Max(1, (int)Math.Ceiling(total / (double)perPage));
            var data = q
                .OrderBy(w => w.CreatedAt)
                .Skip((page - 1) * perPage)
                .Take(perPage)
                .ToList();

            var resp = new PaginatedResponse<WalletResponse>
            {
                Data = data,
                Pagination = new PaginationMeta
                {
                    Page = page,
                    PerPage = perPage,
                    Total = total,
                    TotalPages = totalPages
                }
            };
            return Task.FromResult(resp);
        }

        public Task<WalletResponse?> GetAsync(Guid walletId, CancellationToken ct)
        {
            _store.TryGetValue(walletId, out var w);
            return Task.FromResult(w);
        }

        public Task<WalletResponse?> PatchAsync(Guid walletId, WalletPatchRequest req, CancellationToken ct)
        {
            if (!_store.TryGetValue(walletId, out var w))
                return Task.FromResult<WalletResponse?>(null);

            if (!string.IsNullOrWhiteSpace(req.Label))
                w.Label = req.Label!;
            if (req.Status.HasValue)
                w.Status = req.Status.Value;

            w.UpdatedAt = DateTime.UtcNow;
            _store[walletId] = w;

            return Task.FromResult<WalletResponse?>(w);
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

        private string GenerateAddressPlaceholder(WalletChain chain)
        {
            return chain switch
            {
                WalletChain.ethereum or WalletChain.polygon or WalletChain.arbitrum or WalletChain.optimism
                    => "0x" + string.Concat(Enumerable.Range(0, 40).Select(_ => "0123456789abcdef"[Random.Shared.Next(16)])),
                WalletChain.bitcoin
                    => "1" + string.Concat(Enumerable.Range(0, 33).Select(_ => "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"[Random.Shared.Next(58)])),
                _ => Guid.NewGuid().ToString("N")
            };
        }
    }
}
