// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title PaymentMirrorToken (PMIR)
 * @notice On-chain ERC20 mirror of off-chain KoreNet payment tranches.
 *         Companion token to `KorePaymentMirror`, which owns `MIRROR_CONTROLLER_ROLE`
 *         and is the sole caller of `mint(to, amount, reason)` / `burn(from, amount, reason)`.
 *
 *         Design rules (fail-closed):
 *           - Supply invariant: sum of live `uetrOutstanding` == totalSupply().
 *           - Every mint / burn is tagged with a UETR extracted from `reason`.
 *             Accepted formats:
 *               a) Exact 0x-prefixed 64-hex-char string (66 chars).
 *               b) `<TAG>:0x<64-hex>` — e.g. `MIRROR_MINT:0x…` as emitted by
 *                  KorePaymentMirror._reasonFor().
 *               c) `uetr:0x<64-hex>:notes` — human-readable form.
 *             The token enforces per-UETR accounting and refuses to burn more
 *             than has been minted against a UETR.
 *           - ERC20Burnable is intentionally NOT inherited: every burn MUST go
 *             through the controller's `burn(address,uint256,string)` so the
 *             per-UETR accounting stays in sync with totalSupply.
 *           - Blacklist / compliance freeze is honoured on every transfer.
 *           - Hard cap on total supply.
 *           - Pausable globally by `PAUSER_ROLE`.
 */
contract PaymentMirrorToken is
    ERC20,
    ERC20Permit,
    Pausable,
    ReentrancyGuard,
    AccessControl
{
    // ------------------------------------------------------------- roles
    bytes32 public constant PAUSER_ROLE             = keccak256("PAUSER_ROLE");
    bytes32 public constant MIRROR_CONTROLLER_ROLE  = keccak256("MIRROR_CONTROLLER_ROLE");
    bytes32 public constant COMPLIANCE_ROLE         = keccak256("COMPLIANCE_ROLE");

    // ----------------------------------------------------------- config
    uint256 public immutable MAX_SUPPLY;

    // ---------------------------------------------------------- storage
    mapping(address => bool) public blacklisted;
    mapping(bytes32 => uint256) public uetrMinted;      // cumulative mint per UETR
    mapping(bytes32 => uint256) public uetrBurned;      // cumulative burn per UETR
    mapping(bytes32 => uint256) public uetrOutstanding; // current outstanding per UETR

    // ----------------------------------------------------------- events
    event MirrorMint(bytes32 indexed uetr, address indexed to, uint256 amount, string reason);
    event MirrorBurn(bytes32 indexed uetr, address indexed from, uint256 amount, string reason);
    event BlacklistUpdated(address indexed account, bool banned);

    // ----------------------------------------------------------- errors
    error Blacklisted(address account);
    error MaxSupplyExceeded(uint256 requested, uint256 maxSupply);
    error ZeroAddress();
    error ZeroAmount();
    error InvalidUetr();
    error BurnExceedsOutstanding(bytes32 uetr, uint256 outstanding, uint256 requested);

    // ------------------------------------------------------------- ctor
    /**
     * @param admin          DEFAULT_ADMIN / PAUSER / COMPLIANCE holder (operator multisig).
     * @param controller     Address of the KorePaymentMirror contract (sole mint/burn caller).
     * @param maxSupply_     Hard cap on total supply (e.g. 10_000_000_000 * 1e18).
     */
    constructor(address admin, address controller, uint256 maxSupply_)
        ERC20("PaymentMirror", "PMIR")
        ERC20Permit("PaymentMirror")
    {
        if (admin == address(0) || controller == address(0)) revert ZeroAddress();
        require(maxSupply_ > 0, "PMIR: maxSupply=0");
        MAX_SUPPLY = maxSupply_;

        _grantRole(DEFAULT_ADMIN_ROLE,       admin);
        _grantRole(PAUSER_ROLE,              admin);
        _grantRole(COMPLIANCE_ROLE,          admin);
        _grantRole(MIRROR_CONTROLLER_ROLE,   controller);
    }

    // ------------------------------------------------------------- admin
    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function setBlacklisted(address account, bool banned) external onlyRole(COMPLIANCE_ROLE) {
        blacklisted[account] = banned;
        emit BlacklistUpdated(account, banned);
    }

    // ----------------------------------------------------- controller API
    /**
     * @notice Mint mirror tokens against a UETR. Called by `KorePaymentMirror`.
     * @dev    The UETR is extracted from `reason` via `_extractUetr`. Accepted:
     *           - `0x<64-hex>` (66 chars) — bare UETR;
     *           - `<TAG>:0x<64-hex>` — e.g. `MIRROR_MINT:0x…` from controller;
     *           - `uetr:0x<64-hex>:notes` — human-readable form.
     */
    function mint(address to, uint256 amount, string calldata reason)
        external
        onlyRole(MIRROR_CONTROLLER_ROLE)
        whenNotPaused
        nonReentrant
    {
        if (to == address(0)) revert ZeroAddress();
        if (amount == 0) revert ZeroAmount();
        if (blacklisted[to]) revert Blacklisted(to);
        if (totalSupply() + amount > MAX_SUPPLY) {
            revert MaxSupplyExceeded(totalSupply() + amount, MAX_SUPPLY);
        }

        bytes32 uetr = _extractUetr(reason);
        if (uetr == bytes32(0)) revert InvalidUetr();

        uetrMinted[uetr]     += amount;
        uetrOutstanding[uetr] = uetrMinted[uetr] - uetrBurned[uetr];

        _mint(to, amount);
        emit MirrorMint(uetr, to, amount, reason);
    }

    /**
     * @notice Burn mirror tokens against a UETR. Called by `KorePaymentMirror`
     *         when the off-chain tranche is redeemed, settled, or captured.
     */
    function burn(address from, uint256 amount, string calldata reason)
        external
        onlyRole(MIRROR_CONTROLLER_ROLE)
        whenNotPaused
        nonReentrant
    {
        if (from == address(0)) revert ZeroAddress();
        if (amount == 0) revert ZeroAmount();

        bytes32 uetr = _extractUetr(reason);
        if (uetr == bytes32(0)) revert InvalidUetr();

        uint256 outstanding = uetrOutstanding[uetr];
        if (amount > outstanding) revert BurnExceedsOutstanding(uetr, outstanding, amount);

        uetrBurned[uetr]     += amount;
        uetrOutstanding[uetr] = uetrMinted[uetr] - uetrBurned[uetr];

        _burn(from, amount);
        emit MirrorBurn(uetr, from, amount, reason);
    }

    // ------------------------------------------------------------- views
    /// @notice Returns (minted, burned, outstanding) for a given UETR.
    function uetrAccounting(bytes32 uetr) external view returns (uint256, uint256, uint256) {
        return (uetrMinted[uetr], uetrBurned[uetr], uetrOutstanding[uetr]);
    }

    // --------------------------------------------------------- internals
    function _beforeTokenTransfer(address from, address to, uint256 value)
        internal
        override
        whenNotPaused
    {
        if (from != address(0) && blacklisted[from]) revert Blacklisted(from);
        if (to   != address(0) && blacklisted[to])   revert Blacklisted(to);
        super._beforeTokenTransfer(from, to, value);
    }

    /**
     * @dev Parses a UETR out of the reason string.
     *      Accepted formats:
     *        1) Exact 0x-prefixed 64-hex-char string (66 chars total).
     *        2) `<TAG>:0x<64-hex>` — any prefix ending in `:0x` followed by
     *           64 hex chars. This is the format produced by
     *           KorePaymentMirror._reasonFor(), e.g. `MIRROR_MINT:0x…`.
     *        3) `uetr:0x<64-hex>:notes` — human-readable reason with optional
     *           suffix after the UETR.
     */
    function _extractUetr(string calldata reason) internal pure returns (bytes32) {
        bytes memory b = bytes(reason);
        // Format 1: exact "0x" + 64 hex chars (66 total)
        if (b.length == 66 && b[0] == 0x30 && b[1] == 0x78) {
            return _parseHex32(b, 2);
        }
        // Format 2 & 3: scan for ":0x" separator and parse 64 hex chars after it.
        // Covers both `MIRROR_MINT:0x<64hex>` and `uetr:0x<64hex>:notes`.
        // We need at least 3 bytes for ":0x" + 64 hex chars = 67 bytes after the
        // start of the separator, so the separator must start at most at
        // b.length - 67 (but we also need at least 1 prefix char).
        if (b.length >= 68) { // minimum: "X:0x" + 64 hex = 68
            for (uint256 i = 1; i <= b.length - 67; i++) {
                if (b[i] == 0x3a && b[i + 1] == 0x30 && b[i + 2] == 0x78) {
                    // found ":0x" at position i; hex starts at i+3
                    bytes32 candidate = _parseHex32(b, i + 3);
                    if (candidate != bytes32(0)) return candidate;
                }
            }
        }
        return bytes32(0);
    }

    function _parseHex32(bytes memory b, uint256 offset) internal pure returns (bytes32 out) {
        if (b.length < offset + 64) return bytes32(0);
        uint256 result;
        unchecked {
            for (uint256 i = 0; i < 64; i++) {
                uint8 c = uint8(b[offset + i]);
                uint256 v;
                if (c >= 0x30 && c <= 0x39) {
                    v = c - 0x30;
                } else if (c >= 0x61 && c <= 0x66) {
                    v = c - 0x57;
                } else if (c >= 0x41 && c <= 0x46) {
                    v = c - 0x37;
                } else {
                    return bytes32(0);
                }
                result = (result << 4) | v;
            }
        }
        out = bytes32(result);
    }

    // ----------------------------------------------- interface dispatch
    function supportsInterface(bytes4 interfaceId)
        public
        view
        override(AccessControl)
        returns (bool)
    {
        return super.supportsInterface(interfaceId);
    }
}
