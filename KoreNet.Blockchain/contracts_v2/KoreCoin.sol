// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Votes.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title KoreCoin — Ecosystem governance & utility token
 * @notice ERC20Votes token used to govern the KoreNet ecosystem (KoreDAO).
 *         Separate from KoreStable (which is the 1:1 stablecoin); KoreCoin is
 *         a hard-capped utility/governance token with on-chain voting power.
 */
contract KoreCoin is ERC20, ERC20Burnable, ERC20Permit, ERC20Votes, Pausable, AccessControl {
    bytes32 public constant PAUSER_ROLE     = keccak256("PAUSER_ROLE");
    bytes32 public constant MINTER_ROLE     = keccak256("MINTER_ROLE");
    bytes32 public constant COMPLIANCE_ROLE = keccak256("COMPLIANCE_ROLE");

    uint256 public immutable MAX_SUPPLY;

    mapping(address => bool) public blacklisted;

    event BlacklistUpdated(address indexed account, bool banned);

    error Blacklisted(address account);
    error MaxSupplyExceeded(uint256 requested, uint256 maxSupply);

    constructor(
        address admin,
        uint256 initialSupply,
        uint256 maxSupply_
    ) ERC20("KoreCoin", "KORECOIN") ERC20Permit("KoreCoin") {
        require(admin != address(0), "KoreCoin: admin=0");
        require(maxSupply_ >= initialSupply, "KoreCoin: cap<init");
        MAX_SUPPLY = maxSupply_;

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE,     admin);
        _grantRole(MINTER_ROLE,     admin);
        _grantRole(COMPLIANCE_ROLE, admin);

        if (initialSupply > 0) _mint(admin, initialSupply);
    }

    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function mint(address to, uint256 amount) external onlyRole(MINTER_ROLE) {
        if (totalSupply() + amount > MAX_SUPPLY) revert MaxSupplyExceeded(totalSupply() + amount, MAX_SUPPLY);
        _mint(to, amount);
    }

    function setBlacklisted(address account, bool banned) external onlyRole(COMPLIANCE_ROLE) {
        blacklisted[account] = banned;
        emit BlacklistUpdated(account, banned);
    }

    function _beforeTokenTransfer(address from, address to, uint256 amount)
        internal
        override(ERC20)
        whenNotPaused
    {
        if (from != address(0) && blacklisted[from]) revert Blacklisted(from);
        if (to   != address(0) && blacklisted[to])   revert Blacklisted(to);
        super._beforeTokenTransfer(from, to, amount);
    }

    function _afterTokenTransfer(address from, address to, uint256 amount)
        internal
        override(ERC20, ERC20Votes)
    {
        super._afterTokenTransfer(from, to, amount);
    }

    function _mint(address to, uint256 amount) internal override(ERC20, ERC20Votes) {
        super._mint(to, amount);
    }

    function _burn(address account, uint256 amount) internal override(ERC20, ERC20Votes) {
        super._burn(account, amount);
    }

    function clock() public view override returns (uint48) { return uint48(block.timestamp); }
    // solhint-disable-next-line func-name-mixedcase
    function CLOCK_MODE() public pure override returns (string memory) { return "mode=timestamp"; }
}
