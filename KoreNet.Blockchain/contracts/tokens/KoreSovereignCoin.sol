// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title KoreSovereignCoin — Sovereign reserve token
 * @notice Reserve-backed token issued to authorized sovereign treasuries. Each
 *         mint is tagged with a reserveId (sovereign vault reference) and
 *         supply issuance is capped per-reserve. No external/AI simulation:
 *         mint/burn is a deterministic function of role + reserveCap bookkeeping.
 * @dev ERC20Burnable is intentionally NOT inherited: every burn MUST go through
 *      `burnToReserve` so the per-reserve `burned` counter stays in sync with
 *      circulating supply. A holder can still burn by transferring to the zero
 *      address via `burnToReserve`, but never via a plain `burn()`.
 */
contract KoreSovereignCoin is ERC20, ERC20Permit, Pausable, AccessControl {
    bytes32 public constant PAUSER_ROLE        = keccak256("PAUSER_ROLE");
    bytes32 public constant TREASURY_ROLE      = keccak256("TREASURY_ROLE");
    bytes32 public constant COMPLIANCE_ROLE    = keccak256("COMPLIANCE_ROLE");
    bytes32 public constant SOVEREIGN_ISSUER   = keccak256("SOVEREIGN_ISSUER");

    struct Reserve {
        bytes32 reserveId;
        string  name;          // e.g. "ZAR SARB", "GBCC Global Facility"
        uint256 cap;
        uint256 issued;
        uint256 burned;
        bool    enabled;
    }

    mapping(bytes32 => Reserve) public reserves;
    bytes32[] private _reserveIds;
    mapping(address => bool) public blacklisted;

    event ReserveRegistered(bytes32 indexed reserveId, string name, uint256 cap);
    event ReserveCapUpdated(bytes32 indexed reserveId, uint256 newCap);
    event ReserveEnabled(bytes32 indexed reserveId, bool enabled);
    event SovereignMinted(bytes32 indexed reserveId, address indexed to, uint256 amount);
    event SovereignBurned(bytes32 indexed reserveId, address indexed from, uint256 amount);
    event BlacklistUpdated(address indexed account, bool banned);

    error UnknownReserve(bytes32 id);
    error ReserveDisabled(bytes32 id);
    error ReserveCapBreached(bytes32 id, uint256 requested, uint256 cap);
    error Blacklisted(address account);

    constructor(address admin) ERC20("KoreSovereign", "KSOV") ERC20Permit("KoreSovereign") {
        require(admin != address(0), "KSOV: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE,  admin);
        _grantRole(PAUSER_ROLE,         admin);
        _grantRole(TREASURY_ROLE,       admin);
        _grantRole(COMPLIANCE_ROLE,     admin);
        _grantRole(SOVEREIGN_ISSUER,    admin);
    }

    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function setBlacklisted(address account, bool banned) external onlyRole(COMPLIANCE_ROLE) {
        blacklisted[account] = banned;
        emit BlacklistUpdated(account, banned);
    }

    function registerReserve(bytes32 reserveId, string calldata name, uint256 cap) external onlyRole(TREASURY_ROLE) {
        require(reserves[reserveId].reserveId == bytes32(0), "KSOV: exists");
        reserves[reserveId] = Reserve({
            reserveId: reserveId,
            name: name,
            cap: cap,
            issued: 0,
            burned: 0,
            enabled: true
        });
        _reserveIds.push(reserveId);
        emit ReserveRegistered(reserveId, name, cap);
    }

    function setReserveCap(bytes32 reserveId, uint256 newCap) external onlyRole(TREASURY_ROLE) {
        Reserve storage r = reserves[reserveId];
        if (r.reserveId == bytes32(0)) revert UnknownReserve(reserveId);
        require(newCap >= r.issued - r.burned, "KSOV: cap<outstanding");
        r.cap = newCap;
        emit ReserveCapUpdated(reserveId, newCap);
    }

    function setReserveEnabled(bytes32 reserveId, bool enabled) external onlyRole(TREASURY_ROLE) {
        Reserve storage r = reserves[reserveId];
        if (r.reserveId == bytes32(0)) revert UnknownReserve(reserveId);
        r.enabled = enabled;
        emit ReserveEnabled(reserveId, enabled);
    }

    function mintFromReserve(bytes32 reserveId, address to, uint256 amount) external onlyRole(SOVEREIGN_ISSUER) {
        Reserve storage r = reserves[reserveId];
        if (r.reserveId == bytes32(0)) revert UnknownReserve(reserveId);
        if (!r.enabled) revert ReserveDisabled(reserveId);
        uint256 outstanding = (r.issued - r.burned) + amount;
        if (outstanding > r.cap) revert ReserveCapBreached(reserveId, outstanding, r.cap);
        r.issued += amount;
        _mint(to, amount);
        emit SovereignMinted(reserveId, to, amount);
    }

    function burnToReserve(bytes32 reserveId, uint256 amount) external {
        Reserve storage r = reserves[reserveId];
        if (r.reserveId == bytes32(0)) revert UnknownReserve(reserveId);
        require(r.burned + amount <= r.issued, "KSOV: burn>issued");
        r.burned += amount;
        _burn(msg.sender, amount);
        emit SovereignBurned(reserveId, msg.sender, amount);
    }

    function reserveCount() external view returns (uint256) { return _reserveIds.length; }
    function reserveAt(uint256 i) external view returns (Reserve memory) { return reserves[_reserveIds[i]]; }

    function _beforeTokenTransfer(address from, address to, uint256 value) internal override whenNotPaused {
        if (from != address(0) && blacklisted[from]) revert Blacklisted(from);
        if (to   != address(0) && blacklisted[to])   revert Blacklisted(to);
        super._beforeTokenTransfer(from, to, value);
    }
}
