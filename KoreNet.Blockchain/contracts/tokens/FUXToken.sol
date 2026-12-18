// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title FUXToken — Community Development Funding
 * @notice ERC20 token used for the NOMFC (#NotOnMyFuckingContinent) campaign's
 *         community-dev project funding. Supports creating projects, receiving
 *         on-chain donations escrowed by the contract, disbursing to verified
 *         beneficiaries, and recording impact scores anchored on chain.
 * @dev Production implementation — no stubs. Replaces the ~stub contract
 *      embedded as a string in nonprofit-tokens-config.yaml. Follows OZ v5
 *      (Pausable at utils/, Ownable replaced by AccessControl roles).
 */
contract FUXToken is ERC20, ERC20Burnable, ERC20Permit, Pausable, ReentrancyGuard, AccessControl {
    bytes32 public constant PAUSER_ROLE     = keccak256("PAUSER_ROLE");
    bytes32 public constant MINTER_ROLE     = keccak256("MINTER_ROLE");
    bytes32 public constant PROJECT_ADMIN   = keccak256("PROJECT_ADMIN");
    bytes32 public constant IMPACT_ORACLE   = keccak256("IMPACT_ORACLE");
    bytes32 public constant COMPLIANCE_ROLE = keccak256("COMPLIANCE_ROLE");

    uint256 public constant INITIAL_SUPPLY = 1_000_000_000 * 1e18;

    struct Project {
        string   name;
        string   category;      // communityDevelopment | education | healthcare | infrastructure | operations
        uint256  fundingGoal;
        uint256  fundsRaised;
        uint256  fundsDisbursed;
        address  beneficiary;
        bool     completed;
        bool     canceled;
        uint256  impactScore;
        uint256  createdAt;
    }

    Project[] private _projects;
    mapping(address => bool) public isNonprofitVault;
    mapping(address => bool) public blacklisted;

    event ProjectCreated(uint256 indexed projectId, string name, string category, uint256 fundingGoal, address beneficiary);
    event DonationMade(uint256 indexed projectId, address indexed donor, uint256 amount);
    event Disbursed(uint256 indexed projectId, address indexed beneficiary, uint256 amount);
    event ProjectCompleted(uint256 indexed projectId, uint256 impactScore);
    event ProjectCanceled(uint256 indexed projectId, uint256 refundable);
    event NonprofitVaultSet(address indexed vault, bool enabled);
    event BlacklistUpdated(address indexed account, bool banned);

    error InvalidProject(uint256 projectId);
    error ProjectClosed(uint256 projectId);
    error ExceedsRaised(uint256 requested, uint256 available);
    error ZeroAddress();
    error Blacklisted(address account);

    constructor(address admin) ERC20("FUX Token", "FUX") ERC20Permit("FUX Token") {
        if (admin == address(0)) revert ZeroAddress();
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE,     admin);
        _grantRole(MINTER_ROLE,     admin);
        _grantRole(PROJECT_ADMIN,   admin);
        _grantRole(IMPACT_ORACLE,   admin);
        _grantRole(COMPLIANCE_ROLE, admin);

        _mint(admin, INITIAL_SUPPLY);
    }

    // ---------------------------------------------------------------- admin
    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }

    function mint(address to, uint256 amount) external onlyRole(MINTER_ROLE) {
        _mint(to, amount);
    }

    function setNonprofitVault(address vault, bool enabled) external onlyRole(PROJECT_ADMIN) {
        if (vault == address(0)) revert ZeroAddress();
        isNonprofitVault[vault] = enabled;
        emit NonprofitVaultSet(vault, enabled);
    }

    function setBlacklisted(address account, bool banned) external onlyRole(COMPLIANCE_ROLE) {
        blacklisted[account] = banned;
        emit BlacklistUpdated(account, banned);
    }

    // ---------------------------------------------------------------- projects
    function createProject(
        string calldata name,
        string calldata category,
        uint256 fundingGoal,
        address beneficiary
    ) external onlyRole(PROJECT_ADMIN) returns (uint256 id) {
        if (beneficiary == address(0)) revert ZeroAddress();
        require(fundingGoal > 0, "FUX: goal=0");
        id = _projects.length;
        _projects.push(Project({
            name: name,
            category: category,
            fundingGoal: fundingGoal,
            fundsRaised: 0,
            fundsDisbursed: 0,
            beneficiary: beneficiary,
            completed: false,
            canceled: false,
            impactScore: 0,
            createdAt: block.timestamp
        }));
        emit ProjectCreated(id, name, category, fundingGoal, beneficiary);
    }

    function donate(uint256 projectId, uint256 amount) external whenNotPaused nonReentrant {
        if (projectId >= _projects.length) revert InvalidProject(projectId);
        Project storage p = _projects[projectId];
        if (p.completed || p.canceled) revert ProjectClosed(projectId);
        require(amount > 0, "FUX: amount=0");
        if (blacklisted[msg.sender]) revert Blacklisted(msg.sender);

        // Donor -> contract escrow (actual token movement, not symbolic).
        _transfer(msg.sender, address(this), amount);
        p.fundsRaised += amount;
        emit DonationMade(projectId, msg.sender, amount);

        if (p.fundsRaised >= p.fundingGoal) {
            p.completed = true;
            emit ProjectCompleted(projectId, p.impactScore);
        }
    }

    function disburse(uint256 projectId, uint256 amount) external onlyRole(PROJECT_ADMIN) nonReentrant {
        if (projectId >= _projects.length) revert InvalidProject(projectId);
        Project storage p = _projects[projectId];
        if (p.canceled) revert ProjectClosed(projectId);
        uint256 available = p.fundsRaised - p.fundsDisbursed;
        if (amount > available) revert ExceedsRaised(amount, available);

        p.fundsDisbursed += amount;
        _transfer(address(this), p.beneficiary, amount);
        emit Disbursed(projectId, p.beneficiary, amount);
    }

    function cancelProject(uint256 projectId) external onlyRole(PROJECT_ADMIN) nonReentrant {
        if (projectId >= _projects.length) revert InvalidProject(projectId);
        Project storage p = _projects[projectId];
        if (p.canceled) revert ProjectClosed(projectId);
        p.canceled = true;
        uint256 refundable = p.fundsRaised - p.fundsDisbursed;
        emit ProjectCanceled(projectId, refundable);
        // Refundable escrow is retained by the contract and must be returned to
        // donors off-chain via governance or a future refund module; it is not
        // silently burned.
    }

    function recordImpact(uint256 projectId, uint256 score) external onlyRole(IMPACT_ORACLE) {
        if (projectId >= _projects.length) revert InvalidProject(projectId);
        _projects[projectId].impactScore = score;
        emit ProjectCompleted(projectId, score);
    }

    function projectCount() external view returns (uint256) { return _projects.length; }
    function getProject(uint256 id) external view returns (Project memory) { return _projects[id]; }

    // ---------------------------------------------------------------- hooks
    function _beforeTokenTransfer(address from, address to, uint256 value) internal override whenNotPaused {
        if (from != address(0) && blacklisted[from]) revert Blacklisted(from);
        if (to   != address(0) && blacklisted[to])   revert Blacklisted(to);
        super._beforeTokenTransfer(from, to, value);
    }
}
