// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/security/Pausable.sol";

/**
 * @title DCCoin — Digital Coin, reserve-backed KoreNet asset (USD-6).
 * @notice Mint/burn gated to the controller (MINTER_ROLE) so reserve
 *         invariants hold. RESERVE_CAP enforces the owner directive:
 *         total backing reserves must remain strictly under 99Q USD
 *         (99,000,000,000,000,000 units at 6 decimals). Minting past the
 *         cap reverts — the invariant lives on-chain, not in policy docs.
 *         A portion of the reserve tranche is deployed to a Uniswap pool
 *         (see deploy-dc-coin.js); pool seeding does not relax the cap —
 *         circulating supply plus pool-side inventory still counts.
 */
contract DCCoin is ERC20, AccessControl, Pausable {
    bytes32 public constant CONTROLLER_ROLE = keccak256("CONTROLLER_ROLE");
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");
    bytes32 public constant COMPLIANCE_ROLE = keccak256("COMPLIANCE_ROLE");

    uint8 private constant _DECIMALS = 6;

    /// @dev 99 quadrillion USD at 6 decimals — hard ceiling on total supply.
    uint256 public constant RESERVE_CAP = 99_000_000_000_000_000 * 1e6;

    mapping(address => bool) public blacklisted;

    event BlacklistUpdated(address indexed account, bool banned);

    constructor(address admin) ERC20("Digital Coin", "DC") {
        require(admin != address(0), "DC: admin=0");
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
        _grantRole(COMPLIANCE_ROLE, admin);
    }

    function decimals() public pure override returns (uint8) {
        return _DECIMALS;
    }

    function mint(address to, uint256 amount)
        external
        onlyRole(CONTROLLER_ROLE)
        whenNotPaused
    {
        require(
            totalSupply() + amount <= RESERVE_CAP,
            "DC: exceeds 99Q reserve cap"
        );
        _mint(to, amount);
    }

    function burn(address from, uint256 amount)
        external
        onlyRole(CONTROLLER_ROLE)
    {
        _burn(from, amount);
    }

    function setBlacklisted(address account, bool banned)
        external
        onlyRole(COMPLIANCE_ROLE)
    {
        require(account != address(0), "DC: blacklist zero");
        blacklisted[account] = banned;
        emit BlacklistUpdated(account, banned);
    }

    function pause() external onlyRole(PAUSER_ROLE) {
        _pause();
    }

    function unpause() external onlyRole(PAUSER_ROLE) {
        _unpause();
    }

    function _beforeTokenTransfer(address from, address to, uint256 amount)
        internal
        override
        whenNotPaused
    {
        require(!blacklisted[from] && !blacklisted[to], "DC: blacklisted");
        super._beforeTokenTransfer(from, to, amount);
    }
}
