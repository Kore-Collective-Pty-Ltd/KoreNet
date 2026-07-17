using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;

namespace KoreNet.API.Models
{
    public enum WalletType
    {
        custodial_hot,
        custodial_cold,
        external
    }

    public enum WalletChain
    {
        ethereum,
        bitcoin,
        polygon,
        solana,
        avalanche,
        arbitrum,
        optimism
    }

    public enum WalletStatus
    {
        active,
        archived,
        compromised,
        pending
    }

    public class WalletCreateRequest
    {
        [Required]
        [MaxLength(100)]
        public string Label { get; set; } = string.Empty;

        [Required]
        public WalletType Type { get; set; }

        [Required]
        public WalletChain Chain { get; set; }

        public string? Address { get; set; }
    }

    public class WalletPatchRequest
    {
        [MaxLength(100)]
        public string? Label { get; set; }

        public WalletStatus? Status { get; set; }
    }

    public class WalletResponse
    {
        public Guid Id { get; set; }
        public string Label { get; set; } = string.Empty;
        public WalletType Type { get; set; }
        public WalletChain Chain { get; set; }
        public string Address { get; set; } = string.Empty;
        public WalletStatus Status { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public string? Balance { get; set; }
    }

    public class PaginatedResponse<T>
    {
        public IReadOnlyList<T> Data { get; set; } = Array.Empty<T>();
        public PaginationMeta Pagination { get; set; } = new PaginationMeta();
    }

    public class PaginationMeta
    {
        public int Page { get; set; } = 1;
        public int PerPage { get; set; } = 25;
        public int Total { get; set; }
        public int TotalPages { get; set; }
    }
}
