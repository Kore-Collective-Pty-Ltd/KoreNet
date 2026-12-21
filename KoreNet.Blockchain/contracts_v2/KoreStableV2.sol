// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/Pausable.sol";

/**
 * @title KoreStableV2 — M1 transactional stablecoin (USD-6).
 * @notice Mint and burn are gated to the MonetaryLayerV2 controller only,
 *         so reserve-backing invariants are enforced at the controller
 *         rather than ad-hoc per holder. No public burn path (distinct
 *         from legacy KoreStable v1) — this prevents the PMIR-class
 *         invariant drift where ERC20Burnable lets any holder mutate
 *         total supply outside of controller accounting.
 */
contract KoreStableV2 is ERC20, AccessControl, Pausable {
    bytes32 public constant CONTROLLER_ROLE = keccak256("CONTROLLER_ROLE");
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");
    bytes32 public constant COMPLIANCE_ROLE = keccak256("COMPLIANCE_ROLE");

    uint8 private constant _DECIMALS = 6;

    mapping(address => bool) public blacklisted;

    event BlacklistUpdated(address indexed account, bool banned);

    constructor(address admin) ERC20("KoreStable v2", "KUSDv2") {
        require(admin != address(0), "KUSDv2: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
        _grantRole(COMPLIANCE_ROLE, admin);
    }

    function decimals() public pure override returns (uint8) {
        return _DECIMALS;
    }

    // ------------------------------------------------------------------

    function setBlacklisted(address account, bool banned)
        external
        onlyRole(COMPLIANCE_ROLE)
    {
        // address(0) is used by OZ ERC20 as the from/to sentinel for
        // mint/burn; blacklisting it would brick the whole token.
        require(account != address(0), "M1: blacklist zero");
        blacklisted[account] = banned;
        emit BlacklistUpdated(account, banned);
    }

    function pause() external onlyRole(PAUSER_ROLE) {
        _pause();
    }

    function unpause() external onlyRole(PAUSER_ROLE) {
        _unpause();
    }

    // ------------------------------------------------------------------
    // Mint / burn — controller-only
    // ------------------------------------------------------------------

    function mint(
        address to,
        uint256 amount,
        string calldata /*reason*/
    ) external whenNotPaused onlyRole(CONTROLLER_ROLE) {
        require(!blacklisted[to], "KUSDv2: recipient blacklisted");
        _mint(to, amount);
    }

    function burn(
        address from,
        uint256 amount,
        string calldata /*reason*/
    ) external whenNotPaused onlyRole(CONTROLLER_ROLE) {
        _burn(from, amount);
    }

    // ------------------------------------------------------------------

    function _beforeTokenTransfer(
        address from,
        address to,
        uint256 value
    ) internal override whenNotPaused {
        // Allow controller-initiated burns to clear stranded balances —
        // otherwise blacklisting an address would permanently consume its
        // share of the reserve capacity with no recovery path. The burn()
        // path is already gated by CONTROLLER_ROLE so only the monetary
        // controller can trigger this bypass. Mints (from == 0) and
        // transfers still enforce both sides of the blacklist.
        bool isBurn = to == address(0);
        if (!isBurn) {
            require(!blacklisted[from], "KUSDv2: sender blacklisted");
            require(!blacklisted[to], "KUSDv2: recipient blacklisted");
        }
        super._beforeTokenTransfer(from, to, value);
    }
}
