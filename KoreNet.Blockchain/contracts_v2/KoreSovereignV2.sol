// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/Pausable.sol";

/**
 * @title KoreSovereignV2 — M2 sovereign reserve token (USD-6).
 * @notice Mint/burn strictly gated to the MonetaryLayerV2 controller. The
 *         sovereign layer represents locked reserve capacity claimable by
 *         sovereign treasuries and qualified institutions; retail
 *         transferability is disabled by default and can only be enabled
 *         per-holder by the COMPLIANCE_ROLE after KYC (sovereign issuer
 *         holders are allowed to receive freely).
 */
contract KoreSovereignV2 is ERC20, AccessControl, Pausable {
    bytes32 public constant CONTROLLER_ROLE = keccak256("CONTROLLER_ROLE");
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");
    bytes32 public constant COMPLIANCE_ROLE = keccak256("COMPLIANCE_ROLE");
    bytes32 public constant SOVEREIGN_HOLDER_ROLE =
        keccak256("SOVEREIGN_HOLDER_ROLE");

    uint8 private constant _DECIMALS = 6;

    mapping(address => bool) public blacklisted;

    event BlacklistUpdated(address indexed account, bool banned);

    constructor(address admin) ERC20("KoreSovereign v2", "KSOVv2") {
        require(admin != address(0), "KSOVv2: admin=0");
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
        require(account != address(0), "M2: blacklist zero");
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
        require(!blacklisted[to], "KSOVv2: recipient blacklisted");
        require(
            hasRole(SOVEREIGN_HOLDER_ROLE, to),
            "KSOVv2: recipient not sovereign holder"
        );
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
            require(!blacklisted[from], "KSOVv2: sender blacklisted");
            require(!blacklisted[to], "KSOVv2: recipient blacklisted");
        }

        // Mint (from == 0) and burn (to == 0) bypass the sovereign-holder
        // gate; transfers still require the recipient to hold the role.
        if (from != address(0) && to != address(0)) {
            require(
                hasRole(SOVEREIGN_HOLDER_ROLE, to),
                "KSOVv2: recipient not sovereign holder"
            );
        }
        super._beforeTokenTransfer(from, to, value);
    }
}
