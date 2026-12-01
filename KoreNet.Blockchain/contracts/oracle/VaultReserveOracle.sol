// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

interface IERC20Minimal {
    function balanceOf(address account) external view returns (uint256);
    function decimals() external view returns (uint8);
    function symbol() external view returns (string memory);
}

/**
 * @title VaultReserveOracle
 * @notice On-chain oracle layer for the KoreNet vault estate. Every vault of
 *         every type (Standard, PayLockX, Institutional, Sovereign, Reserve,
 *         Perpetual, Callable, and any future type) gets a publicly readable
 *         reserve report anchored on Ethereum so anyone — banks, lenders,
 *         auditors, counterparties — can inspect vault value and liquidity
 *         directly on Etherscan.
 *
 *         Each report exposes:
 *           - koreChainValueUsd6    value attested on the KoreChain side
 *           - ethereumValueUsd6     value attested on the Ethereum side
 *           - currencyContentsHash  keccak256 commitment over fiat contents
 *           - coinContentsHash      keccak256 commitment over coin contents
 *           - kusdM1Liquidity       M1 (KUSDv2) token units backing the vault
 *           - m1BackingUsd6         USD value of the M1 KUSDv2 backing
 *           - totalValueUsd6        total dollar value of the vault
 *           - custody               on-chain custody address; anyone can
 *                                   cross-check with KUSDv2.balanceOf(custody)
 *           - evidenceHash          SHA-256 of the off-chain evidence pack
 *
 *         Reports are written only by ORACLE_REPORTER_ROLE (the off-chain
 *         oracle pipeline that reads the authoritative ledger). A strictly
 *         increasing per-vault {reportNonce} prevents stale replays.
 *
 *         Proof-of-funds: a report can back a time-boxed, revocable
 *         {ProofOfFunds} record that a lender verifies with
 *         {verifyProofOfFunds} — the on-chain primitive for vault-collateral
 *         leverage and PoF letters.
 *
 *         Global audit: cumulative aggregates are maintained on every write
 *         and {snapshotGlobalAudit} emits an immutable Master Sovereign
 *         Global Audit event covering the entire estate.
 */
contract VaultReserveOracle is AccessControl, Pausable, ReentrancyGuard {
    bytes32 public constant ORACLE_REPORTER_ROLE = keccak256("ORACLE_REPORTER_ROLE");
    bytes32 public constant AUDIT_ROLE = keccak256("AUDIT_ROLE");
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");

    /// @notice The M1 token (KUSDv2 / KoreStableV2) that liquidity is quoted in.
    IERC20Minimal public immutable m1Token;

    struct VaultReport {
        string vaultId;
        string vaultType;
        uint256 koreChainValueUsd6;
        uint256 ethereumValueUsd6;
        bytes32 currencyContentsHash;
        bytes32 coinContentsHash;
        uint256 kusdM1Liquidity;
        uint256 m1BackingUsd6;
        uint256 totalValueUsd6;
        address custody;
        bytes32 evidenceHash;
        uint64 reportedAt;
        uint64 reportNonce;
    }

    struct ProofOfFunds {
        bytes32 pofId;
        bytes32 vaultKey;
        uint256 amountUsd6;
        bytes32 purposeHash;
        uint64 issuedAt;
        uint64 expiresAt;
        bool revoked;
    }

    /// @notice vaultKey => latest report. Public so Etherscan "Read Contract"
    ///         answers `reports(keccak256(vaultId))` directly.
    mapping(bytes32 => VaultReport) public reports;
    bytes32[] private _vaultKeys;

    /// @notice pofId => proof-of-funds record.
    mapping(bytes32 => ProofOfFunds) private _proofs;
    bytes32[] private _pofIds;

    // ── Master Sovereign Global Audit aggregates ────────────────────────────
    uint256 public totalVaults;
    uint256 public aggregateVaultValueUsd6;
    uint256 public aggregateKoreChainValueUsd6;
    uint256 public aggregateEthereumValueUsd6;
    uint256 public aggregateM1BackingUsd6;
    uint64 public lastReportAt;
    uint256 public globalAuditCount;
    uint64 public lastGlobalAuditAt;

    event VaultReported(
        bytes32 indexed vaultKey,
        string vaultId,
        string vaultType,
        uint256 koreChainValueUsd6,
        uint256 ethereumValueUsd6,
        uint256 kusdM1Liquidity,
        uint256 m1BackingUsd6,
        uint256 totalValueUsd6,
        address custody,
        uint64 reportNonce
    );
    event ProofOfFundsIssued(
        bytes32 indexed pofId,
        bytes32 indexed vaultKey,
        uint256 amountUsd6,
        uint64 expiresAt,
        address indexed issuer
    );
    event ProofOfFundsRevoked(bytes32 indexed pofId, string reason);
    event GlobalAuditSnapshot(
        uint256 indexed auditIndex,
        uint256 totalVaults,
        uint256 aggregateVaultValueUsd6,
        uint256 aggregateKoreChainValueUsd6,
        uint256 aggregateEthereumValueUsd6,
        uint256 aggregateM1BackingUsd6,
        uint64 timestamp
    );

    constructor(address admin, address m1TokenAddress) {
        require(admin != address(0), "VaultOracle: admin=0");
        require(m1TokenAddress != address(0), "VaultOracle: m1=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(AUDIT_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
        m1Token = IERC20Minimal(m1TokenAddress);
    }

    function pause() external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    // ------------------------------------------------------------------
    // Reporter management
    // ------------------------------------------------------------------

    function grantReporter(address reporter) external onlyRole(DEFAULT_ADMIN_ROLE) {
        require(reporter != address(0), "VaultOracle: reporter=0");
        _grantRole(ORACLE_REPORTER_ROLE, reporter);
    }

    function revokeReporter(address reporter) external onlyRole(DEFAULT_ADMIN_ROLE) {
        _revokeRole(ORACLE_REPORTER_ROLE, reporter);
    }

    // ------------------------------------------------------------------
    // Vault reporting (oracle layer write path)
    // ------------------------------------------------------------------

    function vaultKeyFor(string calldata vaultId) public pure returns (bytes32) {
        return keccak256(bytes(vaultId));
    }

    /**
     * @notice Publish a single vault report. reportNonce must exceed the
     *         previously recorded nonce for the vault (strictly monotonic).
     */
    function reportVault(VaultReport calldata report)
        external
        whenNotPaused
        nonReentrant
        onlyRole(ORACLE_REPORTER_ROLE)
    {
        _reportVault(report);
    }

    function _reportVault(VaultReport calldata report) internal {
        bytes32 key = keccak256(bytes(report.vaultId));
        require(bytes(report.vaultId).length > 0, "VaultOracle: vaultId empty");
        require(bytes(report.vaultType).length > 0, "VaultOracle: vaultType empty");
        require(report.evidenceHash != bytes32(0), "VaultOracle: evidenceHash=0");

        VaultReport storage existing = reports[key];
        require(
            report.reportNonce > existing.reportNonce,
            "VaultOracle: stale nonce"
        );

        _applyDelta(key, existing, report);

        reports[key] = VaultReport({
            vaultId: report.vaultId,
            vaultType: report.vaultType,
            koreChainValueUsd6: report.koreChainValueUsd6,
            ethereumValueUsd6: report.ethereumValueUsd6,
            currencyContentsHash: report.currencyContentsHash,
            coinContentsHash: report.coinContentsHash,
            kusdM1Liquidity: report.kusdM1Liquidity,
            m1BackingUsd6: report.m1BackingUsd6,
            totalValueUsd6: report.totalValueUsd6,
            custody: report.custody,
            evidenceHash: report.evidenceHash,
            reportedAt: uint64(block.timestamp),
            reportNonce: report.reportNonce
        });

        lastReportAt = uint64(block.timestamp);

        emit VaultReported(
            key,
            report.vaultId,
            report.vaultType,
            report.koreChainValueUsd6,
            report.ethereumValueUsd6,
            report.kusdM1Liquidity,
            report.m1BackingUsd6,
            report.totalValueUsd6,
            report.custody,
            report.reportNonce
        );
    }

    /// @notice Batch publisher — the oracle pipeline pushes the whole estate.
    function reportVaultBatch(VaultReport[] calldata batch)
        external
        whenNotPaused
        nonReentrant
        onlyRole(ORACLE_REPORTER_ROLE)
    {
        for (uint256 i; i < batch.length; ++i) {
            _reportVault(batch[i]);
        }
    }

    function _applyDelta(
        bytes32 key,
        VaultReport storage previous,
        VaultReport calldata incoming
    ) internal {
        if (previous.reportNonce == 0) {
            _vaultKeys.push(key);
            totalVaults = _vaultKeys.length;
        } else {
            aggregateVaultValueUsd6 -= previous.totalValueUsd6;
            aggregateKoreChainValueUsd6 -= previous.koreChainValueUsd6;
            aggregateEthereumValueUsd6 -= previous.ethereumValueUsd6;
            aggregateM1BackingUsd6 -= previous.m1BackingUsd6;
        }
        aggregateVaultValueUsd6 += incoming.totalValueUsd6;
        aggregateKoreChainValueUsd6 += incoming.koreChainValueUsd6;
        aggregateEthereumValueUsd6 += incoming.ethereumValueUsd6;
        aggregateM1BackingUsd6 += incoming.m1BackingUsd6;
    }

    // ------------------------------------------------------------------
    // Proof of funds (lending / collateral surface)
    // ------------------------------------------------------------------

    /**
     * @notice Issue a time-boxed, revocable proof-of-funds record against a
     *         reported vault. `amountUsd6` cannot exceed the vault's latest
     *         reported total value — a lender can verify {verifyProofOfFunds}
     *         on Etherscan and cross-check the custody balance on KUSDv2.
     */
    function issueProofOfFunds(
        bytes32 pofId,
        bytes32 vaultKey,
        uint256 amountUsd6,
        bytes32 purposeHash,
        uint64 expiresAt
    ) external whenNotPaused nonReentrant onlyRole(ORACLE_REPORTER_ROLE) {
        require(pofId != bytes32(0), "VaultOracle: pofId=0");
        require(_proofs[pofId].issuedAt == 0, "VaultOracle: pof exists");
        require(amountUsd6 > 0, "VaultOracle: amount=0");
        require(expiresAt > block.timestamp, "VaultOracle: already expired");

        VaultReport storage rep = reports[vaultKey];
        require(rep.reportNonce > 0, "VaultOracle: vault not reported");
        require(amountUsd6 <= rep.totalValueUsd6, "VaultOracle: amount>reported");

        _proofs[pofId] = ProofOfFunds({
            pofId: pofId,
            vaultKey: vaultKey,
            amountUsd6: amountUsd6,
            purposeHash: purposeHash,
            issuedAt: uint64(block.timestamp),
            expiresAt: expiresAt,
            revoked: false
        });
        _pofIds.push(pofId);

        emit ProofOfFundsIssued(pofId, vaultKey, amountUsd6, expiresAt, msg.sender);
    }

    function revokeProofOfFunds(bytes32 pofId, string calldata reason)
        external
        onlyRole(ORACLE_REPORTER_ROLE)
    {
        ProofOfFunds storage p = _proofs[pofId];
        require(p.issuedAt != 0, "VaultOracle: pof missing");
        require(!p.revoked, "VaultOracle: already revoked");
        p.revoked = true;
        emit ProofOfFundsRevoked(pofId, reason);
    }

    /// @notice Third-party verification surface — what a lender calls.
    function verifyProofOfFunds(bytes32 pofId)
        external
        view
        returns (
            bool valid,
            bytes32 vaultKey,
            string memory vaultId,
            uint256 amountUsd6,
            uint256 reportedTotalUsd6,
            uint256 reportedM1BackingUsd6,
            address custody,
            uint64 expiresAt
        )
    {
        ProofOfFunds storage p = _proofs[pofId];
        if (p.issuedAt == 0) {
            return (false, bytes32(0), "", 0, 0, 0, address(0), 0);
        }
        VaultReport storage rep = reports[p.vaultKey];
        valid = !p.revoked &&
            p.expiresAt > block.timestamp &&
            rep.reportNonce > 0 &&
            p.amountUsd6 <= rep.totalValueUsd6;
        return (
            valid,
            p.vaultKey,
            rep.vaultId,
            p.amountUsd6,
            rep.totalValueUsd6,
            rep.m1BackingUsd6,
            rep.custody,
            p.expiresAt
        );
    }

    // ------------------------------------------------------------------
    // Master Sovereign Global Audit
    // ------------------------------------------------------------------

    /// @notice Emit an immutable audit snapshot event over the whole estate.
    function snapshotGlobalAudit()
        external
        onlyRole(AUDIT_ROLE)
        returns (uint256 auditIndex)
    {
        auditIndex = ++globalAuditCount;
        lastGlobalAuditAt = uint64(block.timestamp);
        emit GlobalAuditSnapshot(
            auditIndex,
            _vaultKeys.length,
            aggregateVaultValueUsd6,
            aggregateKoreChainValueUsd6,
            aggregateEthereumValueUsd6,
            aggregateM1BackingUsd6,
            uint64(block.timestamp)
        );
    }

    // ------------------------------------------------------------------
    // Views (Etherscan read surface)
    // ------------------------------------------------------------------

    function getVaultReport(bytes32 vaultKey)
        external
        view
        returns (VaultReport memory)
    {
        return reports[vaultKey];
    }

    function getVaultReportById(string calldata vaultId)
        external
        view
        returns (VaultReport memory)
    {
        return reports[keccak256(bytes(vaultId))];
    }

    function isReported(bytes32 vaultKey) external view returns (bool) {
        return reports[vaultKey].reportNonce > 0;
    }

    function vaultCount() external view returns (uint256) {
        return _vaultKeys.length;
    }

    function vaultKeyAt(uint256 idx) external view returns (bytes32) {
        return _vaultKeys[idx];
    }

    function getProofOfFunds(bytes32 pofId)
        external
        view
        returns (ProofOfFunds memory)
    {
        return _proofs[pofId];
    }

    function proofCount() external view returns (uint256) {
        return _pofIds.length;
    }

    /// @notice On-chain KUSDv2 balance of a vault's custody address — the
    ///         independent cross-check of the reported M1 liquidity claim.
    function custodyM1Balance(bytes32 vaultKey) external view returns (uint256) {
        VaultReport storage rep = reports[vaultKey];
        if (rep.custody == address(0)) return 0;
        return m1Token.balanceOf(rep.custody);
    }
}
