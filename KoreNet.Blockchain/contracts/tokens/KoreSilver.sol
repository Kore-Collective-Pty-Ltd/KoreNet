// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title KoreSilver — Silver-backed ERC20
 * @notice Companion to GoldBackedToken for the commodity-backed set. Each
 *         token represents 1 troy-oz of allocated silver in custody. Minting
 *         requires a CUSTODIAN_ROLE attestation with a unique backing-batch
 *         reference (e.g. LBMA bar serials, warehouse receipt numbers). Burns
 *         create on-chain redemption receipts auditors can reconcile against
 *         physical withdrawals.
 */
contract KoreSilver is ERC20, ERC20Burnable, ERC20Permit, Pausable, ReentrancyGuard, AccessControl {
    bytes32 public constant PAUSER_ROLE     = keccak256("PAUSER_ROLE");
    bytes32 public constant CUSTODIAN_ROLE  = keccak256("CUSTODIAN_ROLE");
    bytes32 public constant AUDITOR_ROLE    = keccak256("AUDITOR_ROLE");
    bytes32 public constant COMPLIANCE_ROLE = keccak256("COMPLIANCE_ROLE");

    struct BackingBatch {
        bytes32 batchId;
        uint256 ozMinted;
        uint256 timestamp;
        address custodian;
        string  referenceURI; // IPFS/arweave link to bar-list attestation
    }
    mapping(bytes32 => BackingBatch) public batches;
    bytes32[] private _batchList;

    struct Redemption {
        address holder;
        uint256 ozBurned;
        uint256 timestamp;
        bytes32 deliveryRef;
    }
    Redemption[] private _redemptions;

    mapping(address => bool) public blacklisted;

    event BackingAdded(bytes32 indexed batchId, uint256 oz, address indexed custodian, string referenceURI);
    event RedemptionRecorded(uint256 indexed id, address indexed holder, uint256 oz, bytes32 deliveryRef);
    event BlacklistUpdated(address indexed account, bool banned);

    error DuplicateBatch(bytes32 batchId);
    error Blacklisted(address account);

    constructor(address admin) ERC20("KoreSilver", "KAG") ERC20Permit("KoreSilver") {
        require(admin != address(0), "KAG: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE,     admin);
        _grantRole(CUSTODIAN_ROLE,  admin);
        _grantRole(AUDITOR_ROLE,    admin);
        _grantRole(COMPLIANCE_ROLE, admin);
    }

    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function setBlacklisted(address account, bool banned) external onlyRole(COMPLIANCE_ROLE) {
        blacklisted[account] = banned;
        emit BlacklistUpdated(account, banned);
    }

    /// @notice Mint tokens 1:1 with troy-oz allocated into custody.
    function mintFromBacking(
        bytes32 batchId,
        address to,
        uint256 oz,
        string calldata referenceURI
    ) external onlyRole(CUSTODIAN_ROLE) nonReentrant whenNotPaused {
        if (batches[batchId].timestamp != 0) revert DuplicateBatch(batchId);
        require(to != address(0) && oz > 0, "KAG: bad args");

        batches[batchId] = BackingBatch({
            batchId:      batchId,
            ozMinted:     oz,
            timestamp:    block.timestamp,
            custodian:    msg.sender,
            referenceURI: referenceURI
        });
        _batchList.push(batchId);
        _mint(to, oz * 1e18);
        emit BackingAdded(batchId, oz, msg.sender, referenceURI);
    }

    /// @notice Burn tokens and record a redemption receipt (physical delivery).
    function redeem(uint256 oz, bytes32 deliveryRef) external nonReentrant whenNotPaused {
        require(oz > 0, "KAG: oz=0");
        _burn(msg.sender, oz * 1e18);
        _redemptions.push(Redemption({
            holder: msg.sender,
            ozBurned: oz,
            timestamp: block.timestamp,
            deliveryRef: deliveryRef
        }));
        emit RedemptionRecorded(_redemptions.length - 1, msg.sender, oz, deliveryRef);
    }

    function batchCount() external view returns (uint256) { return _batchList.length; }
    function batchAt(uint256 i) external view returns (BackingBatch memory) { return batches[_batchList[i]]; }
    function redemptionCount() external view returns (uint256) { return _redemptions.length; }
    function redemptionAt(uint256 i) external view returns (Redemption memory) { return _redemptions[i]; }

    function _beforeTokenTransfer(address from, address to, uint256 value) internal override whenNotPaused {
        if (from != address(0) && blacklisted[from]) revert Blacklisted(from);
        if (to   != address(0) && blacklisted[to])   revert Blacklisted(to);
        super._beforeTokenTransfer(from, to, value);
    }
}
