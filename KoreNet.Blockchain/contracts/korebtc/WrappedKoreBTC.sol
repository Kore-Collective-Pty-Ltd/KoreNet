// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title WrappedKoreBTC (wKBTC)
 * @notice ERC-20 representation of native KoreBTC (sovereign Bitcoin-Core
 *         signet) satoshis held by the KoreBTC federation.  Mint is
 *         restricted to the KoreBTCBridge `BRIDGE_ROLE` after the bridge has
 *         verified a federation-signed peg-in attestation for a confirmed
 *         KoreBTC deposit.  Burn is triggered by the bridge when a user
 *         peg-outs back to a KoreBTC address; the federation then releases
 *         the native sats on the sovereign signet chain.
 *
 *         Decimals: 8 — identical to native BTC.  1 wKBTC = 10^8 sats.
 *
 *         ERC20Burnable is NOT inherited.  Burns must flow through the
 *         bridge's `requestPegOut` path so every off-chain release has a
 *         corresponding on-chain audit record; exposing public `burn` would
 *         allow holders to destroy supply without a redeem target and
 *         corrupt the supply invariant.
 */
contract WrappedKoreBTC is ERC20, ERC20Permit, Pausable, ReentrancyGuard, AccessControl {
    // ── roles ──────────────────────────────────────────────────────────────
    bytes32 public constant PAUSER_ROLE     = keccak256("PAUSER_ROLE");
    bytes32 public constant BRIDGE_ROLE     = keccak256("BRIDGE_ROLE");

    // 1 wKBTC = 10^8 sats, matching native Bitcoin.
    uint8 private constant _DECIMALS = 8;

    constructor(address admin) ERC20("Wrapped KoreBTC", "wKBTC") ERC20Permit("Wrapped KoreBTC") {
        require(admin != address(0), "wKBTC: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
    }

    function decimals() public pure override returns (uint8) {
        return _DECIMALS;
    }

    // ── bridge mint / burn ────────────────────────────────────────────────
    /// @notice Called by KoreBTCBridge after it has verified a federation
    ///         attestation + SPV header chain for a confirmed deposit.
    function bridgeMint(address to, uint256 satoshis)
        external
        nonReentrant
        whenNotPaused
        onlyRole(BRIDGE_ROLE)
    {
        require(to != address(0), "wKBTC: to=0");
        require(satoshis > 0, "wKBTC: zero-amount");
        _mint(to, satoshis);
    }

    /// @notice Called by KoreBTCBridge when a user requests a peg-out.  The
    ///         bridge burns the user's wKBTC first, then signals the
    ///         federation to release native sats on KoreBTC.
    function bridgeBurn(address from, uint256 satoshis)
        external
        nonReentrant
        whenNotPaused
        onlyRole(BRIDGE_ROLE)
    {
        require(from != address(0), "wKBTC: from=0");
        require(satoshis > 0, "wKBTC: zero-amount");
        _burn(from, satoshis);
    }

    // ── pausing ───────────────────────────────────────────────────────────
    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function _beforeTokenTransfer(address from, address to, uint256 value) internal override whenNotPaused {
        super._beforeTokenTransfer(from, to, value);
    }
}
