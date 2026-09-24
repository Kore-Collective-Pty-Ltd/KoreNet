// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/**
 * @title KoreEscrow
 * @dev ITT Transmission & Settlement Escrow Smart Contract for KoreChain
 * @notice Production-grade escrow contract with oracle integration, multisig support, and timelock fallbacks
 * @author Kore Collective Pty Ltd
 * 
 * Features:
 * - Oracle-based settlement confirmation
 * - Multisig admin controls
 * - Timelock fallback mechanisms
 * - Dispute resolution framework
 * - Emergency admin functions
 * - Event logging for off-chain monitoring
 */

interface IOracle {
    /// @notice Check if an address is a trusted oracle signer
    /// @param signer The address to verify
    /// @return bool True if the signer is trusted
    function isTrustedSigner(address signer) external view returns (bool);
}

contract KoreEscrow {
    // --- Roles & Governance ---
    address public admin; // treasury multisig
    address public oracle; // oracle relayer address (can be multisig controlled via on-chain multisig)
    
    // --- Storage ---
    struct Escrow {
        address payer; // usually KoreVault proxy or treasury-controlled address
        address beneficiary;
        uint256 amount; // in wei of native or token decimals if using ERC20 variant
        bytes32 koreId; // mapping to off-chain koreId
        bytes32 blockRoot; // merkle root anchored off-chain
        bool released;
        bool disputed;
        uint256 createdAt;
        uint256 releaseAfter; // unix timestamp for timelock fallback
        address token; // zero-address for native
        string settlementRef; // MT910 or API reference for settlement tracking
    }

    mapping(bytes32 => Escrow) public escrows; // koreId -> Escrow
    mapping(address => bool) public authorizedPayers; // whitelist of authorized payer addresses
    
    // --- Events ---
    event EscrowCreated(
        bytes32 indexed koreId, 
        address indexed payer, 
        address indexed beneficiary, 
        uint256 amount, 
        bytes32 blockRoot,
        uint256 releaseAfter
    );
    
    event EscrowReleased(
        bytes32 indexed koreId, 
        address indexed beneficiary, 
        uint256 amount,
        string settlementRef
    );
    
    event EscrowRefunded(
        bytes32 indexed koreId, 
        address indexed payer, 
        uint256 amount,
        string reason
    );
    
    event EscrowDisputed(
        bytes32 indexed koreId,
        address indexed disputer,
        string reason
    );
    
    event OracleUpdated(address indexed newOracle);
    event PayerAuthorized(address indexed payer, bool authorized);
    event EmergencyPause(bool paused);

    // --- State Variables ---
    bool public paused = false;
    uint256 public constant MIN_ESCROW_AMOUNT = 0.001 ether; // Minimum escrow amount
    uint256 public constant MAX_TIMELOCK_DURATION = 30 days; // Maximum timelock duration

    // --- Modifiers ---
    modifier onlyAdmin() {
        require(msg.sender == admin, "KoreEscrow: only admin");
        _;
    }

    modifier onlyOracle() {
        require(msg.sender == oracle, "KoreEscrow: only oracle");
        _;
    }

    modifier onlyAuthorizedPayer() {
        require(authorizedPayers[msg.sender] || msg.sender == admin, "KoreEscrow: unauthorized payer");
        _;
    }

    modifier whenNotPaused() {
        require(!paused, "KoreEscrow: contract paused");
        _;
    }

    modifier validKoreId(bytes32 koreId) {
        require(koreId != bytes32(0), "KoreEscrow: invalid koreId");
        _;
    }

    // --- Constructor ---
    constructor(address _admin, address _oracle) {
        require(_admin != address(0), "KoreEscrow: invalid admin");
        require(_oracle != address(0), "KoreEscrow: invalid oracle");
        
        admin = _admin;
        oracle = _oracle;
        
        // Authorize admin as a payer by default
        authorizedPayers[_admin] = true;
        
        emit OracleUpdated(_oracle);
        emit PayerAuthorized(_admin, true);
    }

    // --- Admin Functions ---
    
    /// @notice Update the oracle address (only admin)
    /// @param _oracle The new oracle address
    function setOracle(address _oracle) external onlyAdmin {
        require(_oracle != address(0), "KoreEscrow: invalid oracle");
        oracle = _oracle;
        emit OracleUpdated(_oracle);
    }

    /// @notice Authorize or deauthorize a payer address
    /// @param payer The payer address to modify
    /// @param authorized Whether to authorize or deauthorize
    function setAuthorizedPayer(address payer, bool authorized) external onlyAdmin {
        require(payer != address(0), "KoreEscrow: invalid payer");
        authorizedPayers[payer] = authorized;
        emit PayerAuthorized(payer, authorized);
    }

    /// @notice Emergency pause/unpause the contract
    /// @param _paused Whether to pause or unpause
    function setPaused(bool _paused) external onlyAdmin {
        paused = _paused;
        emit EmergencyPause(_paused);
    }

    // --- Core Escrow Functions ---
    
    /// @notice Create a new escrow with funds
    /// @param koreId The unique Kore transaction ID
    /// @param blockRoot The merkle root hash for chain anchoring
    /// @param beneficiary The address to receive funds upon settlement
    /// @param releaseAfter Unix timestamp for timelock fallback (max 30 days)
    function createEscrow(
        bytes32 koreId, 
        bytes32 blockRoot, 
        address beneficiary, 
        uint256 releaseAfter
    ) external payable onlyAuthorizedPayer whenNotPaused validKoreId(koreId) {
        require(escrows[koreId].createdAt == 0, "KoreEscrow: escrow exists");
        require(msg.value >= MIN_ESCROW_AMOUNT, "KoreEscrow: amount too low");
        require(beneficiary != address(0), "KoreEscrow: invalid beneficiary");
        require(releaseAfter <= block.timestamp + MAX_TIMELOCK_DURATION, "KoreEscrow: timelock too long");
        require(releaseAfter > block.timestamp, "KoreEscrow: invalid timelock");

        Escrow storage e = escrows[koreId];
        e.payer = msg.sender;
        e.beneficiary = beneficiary;
        e.amount = msg.value;
        e.koreId = koreId;
        e.blockRoot = blockRoot;
        e.released = false;
        e.disputed = false;
        e.createdAt = block.timestamp;
        e.releaseAfter = releaseAfter;
        e.token = address(0); // Native token
        e.settlementRef = "";

        emit EscrowCreated(koreId, msg.sender, beneficiary, msg.value, blockRoot, releaseAfter);
    }

    /// @notice Oracle confirms settlement and releases funds
    /// @param koreId The unique Kore transaction ID
    /// @param settlementRef The settlement reference (MT910 or API reference)
    /// @param offchainProofHash Hash of off-chain settlement proof
    function confirmSettlement(
        bytes32 koreId, 
        string calldata settlementRef,
        bytes32 offchainProofHash
    ) external onlyOracle whenNotPaused validKoreId(koreId) {
        Escrow storage e = escrows[koreId];
        require(e.createdAt != 0, "KoreEscrow: no escrow");
        require(!e.released, "KoreEscrow: already released");
        require(!e.disputed, "KoreEscrow: disputed");
        require(bytes(settlementRef).length > 0, "KoreEscrow: invalid settlement ref");

        // Store settlement reference
        e.settlementRef = settlementRef;
        
        // Release the escrow
        _release(e, koreId);
    }

    /// @notice Internal function to release escrow funds
    /// @param e The escrow storage reference
    /// @param koreId The unique Kore transaction ID
    function _release(Escrow storage e, bytes32 koreId) internal {
        e.released = true;
        uint256 amount = e.amount;
        address beneficiary = e.beneficiary;
        string memory settlementRef = e.settlementRef;
        
        // Clear the amount to prevent reentrancy
        e.amount = 0;
        
        // Transfer funds to beneficiary
        (bool success, ) = beneficiary.call{value: amount}("");
        require(success, "KoreEscrow: transfer failed");
        
        emit EscrowReleased(koreId, beneficiary, amount, settlementRef);
    }

    // --- Dispute & Refund Functions ---
    
    /// @notice Raise a dispute for an escrow
    /// @param koreId The unique Kore transaction ID
    /// @param reason The reason for the dispute
    function raiseDispute(bytes32 koreId, string calldata reason) external validKoreId(koreId) {
        Escrow storage e = escrows[koreId];
        require(e.createdAt != 0, "KoreEscrow: no escrow");
        require(!e.released, "KoreEscrow: already released");
        require(msg.sender == e.payer || msg.sender == e.beneficiary, "KoreEscrow: unauthorized");
        
        e.disputed = true;
        emit EscrowDisputed(koreId, msg.sender, reason);
    }

    /// @notice Admin refund after dispute resolution
    /// @param koreId The unique Kore transaction ID
    /// @param reason The reason for the refund
    function adminRefund(bytes32 koreId, string calldata reason) external onlyAdmin validKoreId(koreId) {
        Escrow storage e = escrows[koreId];
        require(e.createdAt != 0, "KoreEscrow: no escrow");
        require(!e.released, "KoreEscrow: already released");
        
        uint256 amount = e.amount;
        address payer = e.payer;
        
        // Clear the amount and mark as released
        e.amount = 0;
        e.released = true;
        
        // Transfer back to payer
        (bool success, ) = payer.call{value: amount}("");
        require(success, "KoreEscrow: refund failed");
        
        emit EscrowRefunded(koreId, payer, amount, reason);
    }

    /// @notice Timelock fallback: allow payer to reclaim after timeout
    /// @param koreId The unique Kore transaction ID
    function reclaimAfterTimeout(bytes32 koreId) external validKoreId(koreId) {
        Escrow storage e = escrows[koreId];
        require(e.createdAt != 0, "KoreEscrow: no escrow");
        require(!e.released, "KoreEscrow: already released");
        require(block.timestamp >= e.releaseAfter, "KoreEscrow: too early");
        require(msg.sender == e.payer, "KoreEscrow: only payer");
        
        uint256 amount = e.amount;
        e.amount = 0;
        e.released = true;
        
        (bool success, ) = e.payer.call{value: amount}("");
        require(success, "KoreEscrow: reclaim failed");
        
        emit EscrowRefunded(koreId, e.payer, amount, "Timelock expired");
    }

    /// @notice Emergency admin withdraw (for migration or emergency)
    /// @param koreId The unique Kore transaction ID
    /// @param to The address to send funds to
    /// @param reason The reason for the emergency withdrawal
    function adminWithdraw(
        bytes32 koreId, 
        address to, 
        string calldata reason
    ) external onlyAdmin validKoreId(koreId) {
        require(to != address(0), "KoreEscrow: invalid recipient");
        
        Escrow storage e = escrows[koreId];
        require(e.createdAt != 0, "KoreEscrow: no escrow");
        require(!e.released, "KoreEscrow: already released");
        
        uint256 amount = e.amount;
        e.amount = 0;
        e.released = true;
        
        (bool success, ) = to.call{value: amount}("");
        require(success, "KoreEscrow: withdraw failed");
        
        emit EscrowRefunded(koreId, to, amount, reason);
    }

    // --- View Functions ---
    
    /// @notice Get escrow details by koreId
    /// @param koreId The unique Kore transaction ID
    /// @return The escrow struct
    function getEscrow(bytes32 koreId) external view returns (Escrow memory) {
        return escrows[koreId];
    }

    /// @notice Check if an escrow exists
    /// @param koreId The unique Kore transaction ID
    /// @return bool True if escrow exists
    function escrowExists(bytes32 koreId) external view returns (bool) {
        return escrows[koreId].createdAt != 0;
    }

    /// @notice Get contract balance
    /// @return uint256 The contract's native token balance
    function getContractBalance() external view returns (uint256) {
        return address(this).balance;
    }

    /// @notice Get escrow status
    /// @param koreId The unique Kore transaction ID
    /// @return status The status string
    function getEscrowStatus(bytes32 koreId) external view returns (string memory status) {
        Escrow memory e = escrows[koreId];
        
        if (e.createdAt == 0) {
            return "NOT_FOUND";
        } else if (e.released) {
            return "RELEASED";
        } else if (e.disputed) {
            return "DISPUTED";
        } else if (block.timestamp >= e.releaseAfter) {
            return "TIMEOUT_READY";
        } else {
            return "ACTIVE";
        }
    }

    // --- Fallback Functions ---
    
    /// @notice Receive function for direct ETH transfers
    receive() external payable {
        // Allow direct ETH transfers to the contract
    }

    /// @notice Fallback function
    fallback() external payable {
        // Allow fallback calls
    }
}
