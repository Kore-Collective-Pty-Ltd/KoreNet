using System;
using System.Collections.Generic;
using Common.Fabric.LedgerLayers.Models;

namespace Common.Fabric.LedgerLayers.Persistence
{
    /// <summary>Durable row for one ledger-layer entry (SLT/DLT/BEL).</summary>
    public class LedgerLayerEntryRow
    {
        public long Id { get; set; }
        public string EntryId { get; set; } = string.Empty;
        public string Layer { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string EntryType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string CounterpartyAccountId { get; set; } = string.Empty;
        public string SourceLayer { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string LickVariant { get; set; } = string.Empty;
        public string MetadataJson { get; set; } = "{}";
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
    }

    /// <summary>Durable account balance per layer/account/currency (SLT ledger of balances).</summary>
    public class LedgerLayerBalanceRow
    {
        public long Id { get; set; }
        public string Layer { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public DateTime UpdatedAt { get; set; }
    }

    /// <summary>Durable DLT block incl. its consensus outcome.</summary>
    public class LedgerLayerBlockRow
    {
        public long Id { get; set; }
        public string Layer { get; set; } = string.Empty;
        public string BlockKey { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public string PreviousHash { get; set; } = string.Empty;
        public string BlockHash { get; set; } = string.Empty;
        public string MerkleRoot { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string EntriesJson { get; set; } = "[]";
        public string ConsensusState { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    /// <summary>Durable BEL blockchain anchor.</summary>
    public class LedgerLayerAnchorRow
    {
        public long Id { get; set; }
        public string Layer { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string DataHash { get; set; } = string.Empty;
        public string AnchorHash { get; set; } = string.Empty;
        public string ChainId { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public int Confirmations { get; set; }
        public DateTime AnchoredAt { get; set; }
        public string CrossChainJson { get; set; } = "{}";
    }

    /// <summary>Durable BEL smart-contract record.</summary>
    public class LedgerLayerContractRow
    {
        public long Id { get; set; }
        public string Layer { get; set; } = string.Empty;
        public string ContractAddress { get; set; } = string.Empty;
        public string ContractId { get; set; } = string.Empty;
        public string ContractType { get; set; } = string.Empty;
        public string ParametersJson { get; set; } = "{}";
        public string ChainId { get; set; } = string.Empty;
        public DateTime DeployedAt { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    /// <summary>
    /// Per-layer head marker so a restarted process resumes the chain/sequence
    /// instead of resetting to genesis. HeadNumber carries the SLT sequence or
    /// the DLT/BEL block number; HeadHash carries the DLT merkle root or BEL
    /// chain head.
    /// </summary>
    public class LedgerLayerHeadRow
    {
        public long Id { get; set; }
        public string Layer { get; set; } = string.Empty;
        public long HeadNumber { get; set; }
        public string HeadHash { get; set; } = string.Empty;
        public DateTime UpdatedAt { get; set; }
    }

    /// <summary>Everything one layer needs to rebuild its in-memory working set.</summary>
    public class LedgerLayerSnapshot
    {
        public List<LedgerEntry> Entries { get; set; } = new();
        public Dictionary<string, decimal> Balances { get; set; } = new();
        public List<PersistedBlock> Blocks { get; set; } = new();
        public Dictionary<string, ConsensusState> ConsensusStates { get; set; } = new();
        public List<PersistedAnchor> Anchors { get; set; } = new();
        public List<PersistedContract> Contracts { get; set; } = new();
        public long HeadNumber { get; set; }
        public string HeadHash { get; set; } = string.Empty;
    }

    public class PersistedBlock
    {
        public string BlockKey { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public string PreviousHash { get; set; } = string.Empty;
        public string BlockHash { get; set; } = string.Empty;
        public string MerkleRoot { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public List<string> Entries { get; set; } = new();
        public ConsensusState ConsensusState { get; set; } = ConsensusState.PENDING;
        public DateTime Timestamp { get; set; }
    }

    public class PersistedAnchor
    {
        public string TransactionId { get; set; } = string.Empty;
        public string DataHash { get; set; } = string.Empty;
        public string AnchorHash { get; set; } = string.Empty;
        public string ChainId { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public int Confirmations { get; set; }
        public DateTime AnchoredAt { get; set; }
        public Dictionary<string, string> CrossChainAnchors { get; set; } = new();
    }

    public class PersistedContract
    {
        public string ContractAddress { get; set; } = string.Empty;
        public string ContractId { get; set; } = string.Empty;
        public string ContractType { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public string ChainId { get; set; } = string.Empty;
        public DateTime DeployedAt { get; set; }
        public string Status { get; set; } = string.Empty;
    }
}
