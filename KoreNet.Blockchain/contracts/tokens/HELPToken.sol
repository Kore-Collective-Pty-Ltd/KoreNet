// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Permit.sol";
import "@openzeppelin/contracts/security/Pausable.sol";
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";

/**
 * @title HELPToken — Humanitarian Aid & Emergency Response
 * @notice Rapid-disbursement ERC20 for emergency relief campaigns. Each campaign
 *         is an on-chain escrow; authorized responders can pull disbursements
 *         up to the raised amount; impact (beneficiaries reached) is recorded
 *         on chain for transparency.
 */
contract HELPToken is ERC20, ERC20Burnable, ERC20Permit, Pausable, ReentrancyGuard, AccessControl {
    bytes32 public constant PAUSER_ROLE       = keccak256("PAUSER_ROLE");
    bytes32 public constant MINTER_ROLE       = keccak256("MINTER_ROLE");
    bytes32 public constant CAMPAIGN_ADMIN    = keccak256("CAMPAIGN_ADMIN");
    bytes32 public constant RESPONDER_ROLE    = keccak256("RESPONDER_ROLE");
    bytes32 public constant IMPACT_ORACLE     = keccak256("IMPACT_ORACLE");
    bytes32 public constant COMPLIANCE_ROLE   = keccak256("COMPLIANCE_ROLE");

    uint256 public constant INITIAL_SUPPLY = 500_000_000 * 1e18;

    struct Campaign {
        string   location;
        string   emergencyType; // disaster | famine | medical | displacement | ...
        uint256  targetAmount;
        uint256  raisedAmount;
        uint256  disbursedAmount;
        uint256  beneficiariesHelped;
        address  responder;     // principal authorized to draw funds
        bool     active;
        uint256  createdAt;
        uint256  closedAt;
    }

    Campaign[] private _campaigns;
    mapping(address => bool) public blacklisted;

    event CampaignCreated(uint256 indexed id, string location, string emergencyType, uint256 target, address responder);
    event EmergencyDonation(uint256 indexed id, address indexed donor, uint256 amount);
    event Disbursed(uint256 indexed id, address indexed to, uint256 amount);
    event BeneficiariesRecorded(uint256 indexed id, uint256 countDelta, uint256 total);
    event CampaignClosed(uint256 indexed id);
    event BlacklistUpdated(address indexed account, bool banned);

    error InvalidCampaign(uint256 id);
    error CampaignInactive(uint256 id);
    error ExceedsRaised(uint256 requested, uint256 available);
    error ZeroAddress();
    error Blacklisted(address account);
    error NotAssignedResponder(address caller, address responder);

    constructor(address admin) ERC20("HELP Token", "HELP") ERC20Permit("HELP Token") {
        if (admin == address(0)) revert ZeroAddress();
        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE,     admin);
        _grantRole(MINTER_ROLE,     admin);
        _grantRole(CAMPAIGN_ADMIN,  admin);
        _grantRole(IMPACT_ORACLE,   admin);
        _grantRole(COMPLIANCE_ROLE, admin);
        _mint(admin, INITIAL_SUPPLY);
    }

    // -------------------------- admin
    function pause()   external onlyRole(PAUSER_ROLE) { _pause(); }
    function unpause() external onlyRole(PAUSER_ROLE) { _unpause(); }
    function mint(address to, uint256 amount) external onlyRole(MINTER_ROLE) { _mint(to, amount); }

    function setBlacklisted(address account, bool banned) external onlyRole(COMPLIANCE_ROLE) {
        blacklisted[account] = banned;
        emit BlacklistUpdated(account, banned);
    }

    // -------------------------- campaigns
    function createCampaign(
        string calldata location,
        string calldata emergencyType,
        uint256 targetAmount,
        address responder
    ) external onlyRole(CAMPAIGN_ADMIN) returns (uint256 id) {
        if (responder == address(0)) revert ZeroAddress();
        require(targetAmount > 0, "HELP: target=0");
        id = _campaigns.length;
        _campaigns.push(Campaign({
            location: location,
            emergencyType: emergencyType,
            targetAmount: targetAmount,
            raisedAmount: 0,
            disbursedAmount: 0,
            beneficiariesHelped: 0,
            responder: responder,
            active: true,
            createdAt: block.timestamp,
            closedAt: 0
        }));
        _grantRole(RESPONDER_ROLE, responder);
        emit CampaignCreated(id, location, emergencyType, targetAmount, responder);
    }

    function emergencyDonate(uint256 id, uint256 amount) external whenNotPaused nonReentrant {
        if (id >= _campaigns.length) revert InvalidCampaign(id);
        Campaign storage c = _campaigns[id];
        if (!c.active) revert CampaignInactive(id);
        require(amount > 0, "HELP: amount=0");
        if (blacklisted[msg.sender]) revert Blacklisted(msg.sender);

        _transfer(msg.sender, address(this), amount);
        c.raisedAmount += amount;
        emit EmergencyDonation(id, msg.sender, amount);
    }

    function disburse(uint256 id, address to, uint256 amount) external nonReentrant {
        if (id >= _campaigns.length) revert InvalidCampaign(id);
        Campaign storage c = _campaigns[id];
        if (!c.active) revert CampaignInactive(id);
        if (msg.sender != c.responder && !hasRole(CAMPAIGN_ADMIN, msg.sender))
            revert NotAssignedResponder(msg.sender, c.responder);
        if (to == address(0)) revert ZeroAddress();

        uint256 available = c.raisedAmount - c.disbursedAmount;
        if (amount > available) revert ExceedsRaised(amount, available);

        c.disbursedAmount += amount;
        _transfer(address(this), to, amount);
        emit Disbursed(id, to, amount);
    }

    function recordBeneficiaries(uint256 id, uint256 countDelta) external onlyRole(IMPACT_ORACLE) {
        if (id >= _campaigns.length) revert InvalidCampaign(id);
        Campaign storage c = _campaigns[id];
        c.beneficiariesHelped += countDelta;
        emit BeneficiariesRecorded(id, countDelta, c.beneficiariesHelped);
    }

    function closeCampaign(uint256 id) external onlyRole(CAMPAIGN_ADMIN) {
        if (id >= _campaigns.length) revert InvalidCampaign(id);
        Campaign storage c = _campaigns[id];
        if (!c.active) revert CampaignInactive(id);
        c.active = false;
        c.closedAt = block.timestamp;
        emit CampaignClosed(id);
    }

    function campaignCount() external view returns (uint256) { return _campaigns.length; }
    function getCampaign(uint256 id) external view returns (Campaign memory) { return _campaigns[id]; }

    // -------------------------- hooks
    function _beforeTokenTransfer(address from, address to, uint256 value) internal override whenNotPaused {
        if (from != address(0) && blacklisted[from]) revert Blacklisted(from);
        if (to   != address(0) && blacklisted[to])   revert Blacklisted(to);
        super._beforeTokenTransfer(from, to, value);
    }
}
